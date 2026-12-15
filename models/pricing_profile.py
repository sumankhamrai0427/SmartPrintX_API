from config.extensions import Model, db, PK_TYPE


class PricingProfile(Model):
    __tablename__ = 'pricing_profiles'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    store_id = db.Column(PK_TYPE, db.ForeignKey('stores.id', ondelete='CASCADE'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    is_default = db.Column(db.Boolean, nullable=False, default=False)

    rules = db.relationship('PricingRule', back_populates='profile', cascade='all, delete-orphan')
