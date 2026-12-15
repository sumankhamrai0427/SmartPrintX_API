from config.extensions import Model, db, PK_TYPE


class PricingRule(Model):
    __tablename__ = 'pricing_rules'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    store_id = db.Column(PK_TYPE, db.ForeignKey('stores.id', ondelete='CASCADE'), nullable=False)
    profile_id = db.Column(PK_TYPE, db.ForeignKey('pricing_profiles.id', ondelete='CASCADE'), nullable=False)
    paper_size = db.Column(db.String(20), nullable=False)
    color_mode = db.Column(db.Enum('bw', 'color', name='pricing_color_mode'), nullable=False)
    duplex_mode = db.Column(db.Enum('single', 'double', name='pricing_duplex_mode'), nullable=False)
    paper_type_id = db.Column(PK_TYPE, db.ForeignKey('paper_types.id', ondelete='SET NULL'), nullable=True)
    quality = db.Column(db.Enum('draft', 'normal', 'high', name='pricing_quality'), nullable=False, default='normal')
    rate_per_page_side = db.Column(db.Numeric(10, 2), nullable=False)
    sheet_surcharge = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    is_active = db.Column(db.Boolean, nullable=False, default=True)

    profile = db.relationship('PricingProfile', back_populates='rules')
    paper_type = db.relationship('PaperType')
