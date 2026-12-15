import math
from decimal import Decimal, ROUND_HALF_UP
from config.extensions import db
from models.audit_log import AuditLog
from models.paper_type import PaperType
from models.pricing_profile import PricingProfile
from models.pricing_rule import PricingRule
from models.uploaded_file import UploadedFile


DEFAULT_PAPER_TYPES = [
    ("plain_75gsm", "Plain Paper (75 GSM)"),
    ("bond_100gsm", "Bond Paper (100 GSM)"),
    ("glossy_photo", "Glossy Photo Paper"),
]

DEFAULT_RULES = [
    ("A4", "bw", "single", "normal", Decimal("2.00"), Decimal("0.00")),
    ("A4", "bw", "double", "normal", Decimal("1.50"), Decimal("0.00")),  # ₹3 per 2-sided sheet
    ("A4", "color", "single", "normal", Decimal("10.00"), Decimal("0.00")),
    ("A4", "color", "double", "normal", Decimal("9.00"), Decimal("0.00")),  # ₹18 per 2-sided sheet
    ("A3", "bw", "single", "normal", Decimal("5.00"), Decimal("0.00")),
    ("A3", "bw", "double", "normal", Decimal("4.50"), Decimal("0.00")),
    ("A3", "color", "single", "normal", Decimal("25.00"), Decimal("0.00")),
    ("A3", "color", "double", "normal", Decimal("22.50"), Decimal("0.00")),
    ("4X6", "color", "single", "high", Decimal("15.00"), Decimal("0.00")),
]


def ensure_default_pricing(store_id: int):
    if not PaperType.query.filter_by(store_id=store_id).first():
        for code, name in DEFAULT_PAPER_TYPES:
            db.session.add(PaperType(store_id=store_id, code=code, name=name, is_active=True))
        db.session.flush()

    profile = PricingProfile.query.filter_by(store_id=store_id, is_default=True).first()
    if not profile:
        profile = PricingProfile(store_id=store_id, name="Standard Store Pricing", is_default=True)
        db.session.add(profile)
        db.session.flush()

        for paper_size, color_mode, duplex_mode, quality, rate, surcharge in DEFAULT_RULES:
            db.session.add(
                PricingRule(
                    store_id=store_id,
                    profile_id=profile.id,
                    paper_size=paper_size,
                    color_mode=color_mode,
                    duplex_mode=duplex_mode,
                    quality=quality,
                    rate_per_page_side=rate,
                    sheet_surcharge=surcharge,
                    is_active=True,
                )
            )
        db.session.commit()


def parse_page_range(page_range: str, total_pages: int) -> int:
    """Parse 'all' or '1-3, 5' and return exact selected page count."""
    cleaned = (page_range or "all").strip().lower()
    if cleaned in ("", "all"):
        return total_pages

    pages: set[int] = set()
    for part in cleaned.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            bounds = part.split("-", 1)
            if len(bounds) != 2 or not bounds[0].isdigit() or not bounds[1].isdigit():
                raise ValueError(f"Invalid page range '{part}'")
            start, end = int(bounds[0]), int(bounds[1])
            if start < 1 or end > total_pages or start > end:
                raise ValueError(f"Page range '{part}' is out of bounds (1-{total_pages})")
            pages.update(range(start, end + 1))
        else:
            if not part.isdigit():
                raise ValueError(f"Invalid page number '{part}'")
            p = int(part)
            if p < 1 or p > total_pages:
                raise ValueError(f"Page {p} is out of bounds (1-{total_pages})")
            pages.add(p)

    if not pages:
        raise ValueError("No pages selected")
    return len(pages)


def _find_matching_rule(store_id: int, paper_size: str, color_mode: str, duplex_cat: str, quality: str):
    # Exact match first, then fallback to normal quality, then A4
    candidates = [
        PricingRule.query.filter_by(
            store_id=store_id, paper_size=paper_size, color_mode=color_mode, duplex_mode=duplex_cat, quality=quality, is_active=True
        ).first(),
        PricingRule.query.filter_by(
            store_id=store_id, paper_size=paper_size, color_mode=color_mode, duplex_mode=duplex_cat, is_active=True
        ).first(),
        PricingRule.query.filter_by(
            store_id=store_id, paper_size="A4", color_mode=color_mode, duplex_mode=duplex_cat, is_active=True
        ).first(),
    ]
    return next((c for c in candidates if c is not None), None)


def calculate_item_quote(store_id: int, uploaded_file: UploadedFile, opts: dict):
    ensure_default_pricing(store_id)

    selected_pages = parse_page_range(opts.get("page_range", "all"), uploaded_file.page_count)
    copies = int(opts.get("copies", 1))
    pages_per_sheet = int(opts.get("pages_per_sheet", 1))
    duplex_mode = opts.get("duplex_mode", "single")
    paper_size = opts.get("paper_size", "A4").upper()
    color_mode = opts.get("color_mode", "bw")
    quality = opts.get("quality", "normal")

    effective_sides = math.ceil(selected_pages / pages_per_sheet)
    if duplex_mode in ("long_edge", "short_edge"):
        sheets_per_copy = math.ceil(effective_sides / 2)
        duplex_cat = "double"
    else:
        sheets_per_copy = effective_sides
        duplex_cat = "single"

    physical_sheets = sheets_per_copy * copies

    rule = _find_matching_rule(store_id, paper_size, color_mode, duplex_cat, quality)
    if not rule:
        rate = Decimal("2.00") if color_mode == "bw" else Decimal("10.00")
        surcharge = Decimal("0.00")
    else:
        rate = Decimal(str(rule.rate_per_page_side))
        surcharge = Decimal(str(rule.sheet_surcharge))

    total_sides = Decimal(effective_sides * copies)
    line_total = (total_sides * rate + Decimal(physical_sheets) * surcharge).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    unit_price = (line_total / Decimal(copies)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    return {
        "selected_pages_count": selected_pages,
        "physical_sheets_count": physical_sheets,
        "unit_price": unit_price,
        "line_total": line_total,
    }


def list_store_pricing(store_id: int):
    ensure_default_pricing(store_id)
    rules = PricingRule.query.filter_by(store_id=store_id).order_by(PricingRule.paper_size, PricingRule.color_mode).all()
    papers = PaperType.query.filter_by(store_id=store_id).order_by(PaperType.id.asc()).all()
    return {
        "paper_types": [{"id": p.id, "code": p.code, "name": p.name, "is_active": p.is_active} for p in papers],
        "rules": [
            {
                "id": r.id,
                "paper_size": r.paper_size,
                "color_mode": r.color_mode,
                "duplex_mode": r.duplex_mode,
                "quality": r.quality,
                "rate_per_page_side": str(r.rate_per_page_side),
                "sheet_surcharge": str(r.sheet_surcharge),
                "is_active": r.is_active,
            }
            for r in rules
        ],
    }


def upsert_pricing_rule(store_id: int, actor_id: int, data: dict, rule_id: int | None = None):
    ensure_default_pricing(store_id)
    profile = PricingProfile.query.filter_by(store_id=store_id, is_default=True).first()
    if not profile:
        return None, "Pricing profile missing", 500

    if rule_id:
        rule = PricingRule.query.filter_by(id=rule_id, store_id=store_id).first()
        if not rule:
            return None, "Pricing rule not found in this store", 404
    else:
        rule = PricingRule(store_id=store_id, profile_id=profile.id)
        db.session.add(rule)

    rule.paper_size = data["paper_size"].upper()
    rule.color_mode = data["color_mode"]
    rule.duplex_mode = data["duplex_mode"]
    rule.quality = data.get("quality", "normal")
    rule.rate_per_page_side = Decimal(str(data["rate_per_page_side"]))
    rule.sheet_surcharge = Decimal(str(data.get("sheet_surcharge", "0.00")))
    rule.is_active = data.get("is_active", True)

    db.session.add(
        AuditLog(
            store_id=store_id,
            actor_user_id=actor_id,
            action="pricing.rule_saved",
            entity_type="pricing_rule",
            entity_id=str(rule.id or "new"),
        )
    )
    db.session.commit()
    return {
        "id": rule.id,
        "paper_size": rule.paper_size,
        "color_mode": rule.color_mode,
        "duplex_mode": rule.duplex_mode,
        "quality": rule.quality,
        "rate_per_page_side": str(rule.rate_per_page_side),
        "sheet_surcharge": str(rule.sheet_surcharge),
        "is_active": rule.is_active,
    }, None, 200 if rule_id else 201


def delete_pricing_rule(store_id: int, rule_id: int, actor_id: int):
    rule = PricingRule.query.filter_by(id=rule_id, store_id=store_id).first()
    if not rule:
        return None, "Pricing rule not found in this store", 404
    db.session.delete(rule)
    db.session.add(
        AuditLog(
            store_id=store_id,
            actor_user_id=actor_id,
            action="pricing.rule_deleted",
            entity_type="pricing_rule",
            entity_id=str(rule_id),
        )
    )
    db.session.commit()
    return {"deleted": True}, None, 200
