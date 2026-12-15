import secrets
from datetime import datetime, timedelta, timezone
from config.extensions import db
from models.agent import Agent
from models.agent_pairing_token import AgentPairingToken
from models.agent_token import AgentToken
from models.audit_log import AuditLog
from models.printer import Printer
from models.printer_capability import PrinterCapability
from models.printer_configuration import PrinterConfiguration
from utils.security import generate_opaque_token, hash_token


def create_pairing_token(store_id: int, user_id: int):
    raw_code = f"SPX-{secrets.token_hex(3).upper()}-{secrets.token_hex(3).upper()}"
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
    record = AgentPairingToken(
        store_id=store_id,
        code_hash=hash_token(raw_code),
        created_by=user_id,
        expires_at=expires_at,
    )
    db.session.add(record)
    db.session.add(
        AuditLog(
            store_id=store_id,
            actor_user_id=user_id,
            action="agent.pairing_created",
            entity_type="agent_pairing_token",
        )
    )
    db.session.commit()
    return {"pairing_code": raw_code, "expires_at": expires_at.isoformat()}


def register_agent(data: dict):
    code_hash = hash_token(data["pairing_code"].strip().upper())
    pairing = AgentPairingToken.query.filter_by(code_hash=code_hash, used_at=None).first()
    now = datetime.now(timezone.utc)
    if not pairing:
        return None, "Invalid or already used pairing code", 401

    expires_at = pairing.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < now:
        return None, "Pairing code has expired", 401

    pairing.used_at = now
    agent = Agent.query.filter_by(device_uid=data["device_uid"]).first()
    signing_secret = generate_opaque_token(32)

    if agent:
        if agent.store_id != pairing.store_id:
            return None, "Device UID is bound to another store", 409
        agent.hostname = data["hostname"]
        agent.name = data.get("name") or data["hostname"]
        agent.os_version = data.get("os_version", "Windows")
        agent.agent_version = data.get("agent_version", "0.1.0")
        agent.signing_secret = signing_secret
        agent.status = "online"
        agent.last_heartbeat_at = now
    else:
        agent = Agent(
            store_id=pairing.store_id,
            device_uid=data["device_uid"],
            name=data.get("name") or data["hostname"],
            hostname=data["hostname"],
            os_version=data.get("os_version", "Windows"),
            agent_version=data.get("agent_version", "0.1.0"),
            signing_secret=signing_secret,
            status="online",
            last_heartbeat_at=now,
        )
        db.session.add(agent)
        db.session.flush()

    raw_access = generate_opaque_token(40)
    db.session.add(
        AgentToken(
            agent_id=agent.id,
            token_hash=hash_token(raw_access),
            expires_at=now + timedelta(days=90),
        )
    )
    db.session.add(
        AuditLog(
            store_id=agent.store_id,
            action="agent.registered",
            entity_type="agent",
            entity_id=str(agent.id),
            metadata_json={"hostname": agent.hostname},
        )
    )
    db.session.commit()
    return {
        "agent_id": agent.id,
        "store_id": agent.store_id,
        "device_uid": agent.device_uid,
        "access_token": raw_access,
        "signing_secret": signing_secret,
    }, None, 201


def process_heartbeat(agent: Agent, data: dict):
    now = datetime.now(timezone.utc)
    agent.status = "online"
    agent.last_heartbeat_at = now
    if data.get("agent_version"):
        agent.agent_version = data["agent_version"]

    for item in data.get("printers", []):
        printer = Printer.query.filter_by(agent_id=agent.id, physical_name=item["physical_name"]).first()
        if printer:
            printer.connection_status = item["connection_status"]

    db.session.commit()
    return {"status": "online", "server_time": now.isoformat()}


def _serialize_printer(printer: Printer):
    cap = printer.capabilities
    cfg = printer.configuration
    return {
        "id": printer.id,
        "store_id": printer.store_id,
        "agent_id": printer.agent_id,
        "agent_name": printer.agent.name if printer.agent else None,
        "physical_name": printer.physical_name,
        "display_name": printer.display_name,
        "category": printer.category,
        "priority": printer.priority,
        "is_default": printer.is_default,
        "is_enabled": printer.is_enabled,
        "connection_status": printer.connection_status,
        "capabilities": {
            "supports_color": cap.supports_color,
            "supports_duplex": cap.supports_duplex,
            "supports_borderless": cap.supports_borderless,
            "supported_paper_sizes": cap.supported_paper_sizes,
            "supported_resolutions": cap.supported_resolutions,
            "hardware_density_supported": cap.hardware_density_supported,
            "synced_at": cap.synced_at.isoformat() if cap.synced_at else None,
        }
        if cap
        else None,
        "configuration": {
            "default_paper_size": cfg.default_paper_size,
            "default_orientation": cfg.default_orientation,
            "default_color_mode": cfg.default_color_mode,
            "default_duplex_mode": cfg.default_duplex_mode,
            "default_quality": cfg.default_quality,
            "density_mode": cfg.density_mode,
            "toner_save": cfg.toner_save,
            "preprocessing_settings": cfg.preprocessing_settings_json or {},
            "customer_allowed_options": cfg.customer_allowed_options_json or {},
        }
        if cfg
        else None,
    }


def sync_agent_printers(agent: Agent, printers_data: list[dict]):
    now = datetime.now(timezone.utc)
    synced = []
    for item in printers_data:
        printer = Printer.query.filter_by(agent_id=agent.id, physical_name=item["physical_name"]).first()
        if not printer:
            default_cat = "colour_laser" if item["supports_color"] else "bw_laser"
            printer = Printer(
                store_id=agent.store_id,
                agent_id=agent.id,
                physical_name=item["physical_name"],
                display_name=item["physical_name"],
                category=default_cat,
                connection_status=item.get("connection_status", "online"),
            )
            db.session.add(printer)
            db.session.flush()
            db.session.add(
                PrinterConfiguration(
                    printer_id=printer.id,
                    default_color_mode="color" if item["supports_color"] else "bw",
                    default_duplex_mode="long_edge" if item["supports_duplex"] else "single",
                    preprocessing_settings_json={"brightness": 0, "contrast": 0, "saturation": 0},
                    customer_allowed_options_json={
                        "allow_color": item["supports_color"],
                        "allow_duplex": item["supports_duplex"],
                        "allow_page_range": True,
                        "allow_quality": True,
                    },
                )
            )
        else:
            printer.connection_status = item.get("connection_status", "online")

        cap = PrinterCapability.query.filter_by(printer_id=printer.id).first()
        if not cap:
            cap = PrinterCapability(
                printer_id=printer.id,
                supports_color=item["supports_color"],
                supports_duplex=item["supports_duplex"],
                supports_borderless=item.get("supports_borderless", False),
                supported_paper_sizes=item["supported_paper_sizes"],
                supported_resolutions=item["supported_resolutions"],
                hardware_density_supported=item.get("hardware_density_supported", False),
                raw_capabilities_xml=item.get("raw_capabilities_xml"),
                synced_at=now,
            )
            db.session.add(cap)
        else:
            cap.supports_color = item["supports_color"]
            cap.supports_duplex = item["supports_duplex"]
            cap.supports_borderless = item.get("supports_borderless", False)
            cap.supported_paper_sizes = item["supported_paper_sizes"]
            cap.supported_resolutions = item["supported_resolutions"]
            cap.hardware_density_supported = item.get("hardware_density_supported", False)
            cap.raw_capabilities_xml = item.get("raw_capabilities_xml")
            cap.synced_at = now

        db.session.flush()
        synced.append(_serialize_printer(printer))

    db.session.commit()
    return synced


def rotate_agent_token(agent: Agent, current_raw_token: str):
    now = datetime.now(timezone.utc)
    AgentToken.query.filter_by(token_hash=hash_token(current_raw_token), revoked_at=None).update({"revoked_at": now})
    new_raw = generate_opaque_token(40)
    db.session.add(
        AgentToken(
            agent_id=agent.id,
            token_hash=hash_token(new_raw),
            expires_at=now + timedelta(days=90),
        )
    )
    db.session.commit()
    return {"access_token": new_raw}


def list_store_agents(store_id: int):
    agents = Agent.query.filter_by(store_id=store_id).order_by(Agent.id.desc()).all()
    return [
        {
            "id": a.id,
            "device_uid": a.device_uid,
            "name": a.name,
            "hostname": a.hostname,
            "os_version": a.os_version,
            "agent_version": a.agent_version,
            "status": a.status,
            "last_heartbeat_at": a.last_heartbeat_at.isoformat() if a.last_heartbeat_at else None,
            "printer_count": len(a.printers),
        }
        for a in agents
    ]


def revoke_store_agent(store_id: int, agent_id: int, actor_id: int):
    agent = Agent.query.filter_by(id=agent_id, store_id=store_id).first()
    if not agent:
        return None, "Agent not found in this store", 404
    now = datetime.now(timezone.utc)
    agent.status = "revoked"
    AgentToken.query.filter_by(agent_id=agent.id, revoked_at=None).update({"revoked_at": now})
    db.session.add(
        AuditLog(
            store_id=store_id,
            actor_user_id=actor_id,
            action="agent.revoked",
            entity_type="agent",
            entity_id=str(agent.id),
        )
    )
    db.session.commit()
    return {"id": agent.id, "status": agent.status}, None, 200


def list_store_printers(store_id: int):
    printers = Printer.query.filter_by(store_id=store_id).order_by(Printer.priority.asc(), Printer.id.asc()).all()
    return [_serialize_printer(p) for p in printers]


def update_printer_config(store_id: int, printer_id: int, actor_id: int, data: dict):
    printer = Printer.query.filter_by(id=printer_id, store_id=store_id).first()
    if not printer:
        return None, "Printer not found in this store", 404

    if data["is_default"]:
        Printer.query.filter_by(store_id=store_id, is_default=True).update({"is_default": False})

    printer.display_name = data["display_name"]
    printer.category = data["category"]
    printer.priority = data["priority"]
    printer.is_default = data["is_default"]
    printer.is_enabled = data["is_enabled"]

    cfg = printer.configuration
    if not cfg:
        cfg = PrinterConfiguration(printer_id=printer.id)
        db.session.add(cfg)

    # Guard against enabling color/duplex when hardware doesn't support it
    cap = printer.capabilities
    color_mode = data["default_color_mode"]
    if color_mode == "color" and cap and not cap.supports_color:
        color_mode = "bw"

    duplex_mode = data["default_duplex_mode"]
    if duplex_mode != "single" and cap and not cap.supports_duplex:
        duplex_mode = "single"

    cfg.default_paper_size = data["default_paper_size"]
    cfg.default_orientation = data["default_orientation"]
    cfg.default_color_mode = color_mode
    cfg.default_duplex_mode = duplex_mode
    cfg.default_quality = data["default_quality"]
    cfg.density_mode = data["density_mode"]
    cfg.toner_save = data["toner_save"]
    cfg.preprocessing_settings_json = data.get("preprocessing_settings", {})
    cfg.customer_allowed_options_json = data.get("customer_allowed_options", {})

    db.session.add(
        AuditLog(
            store_id=store_id,
            actor_user_id=actor_id,
            action="printer.config_updated",
            entity_type="printer",
            entity_id=str(printer.id),
        )
    )
    db.session.commit()
    return _serialize_printer(printer), None, 200
