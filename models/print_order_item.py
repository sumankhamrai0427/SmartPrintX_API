from config.extensions import Model, db, PK_TYPE


class PrintOrderItem(Model):
    __tablename__ = 'print_order_items'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    store_id = db.Column(PK_TYPE, db.ForeignKey('stores.id', ondelete='CASCADE'), nullable=False)
    order_id = db.Column(PK_TYPE, db.ForeignKey('print_orders.id', ondelete='CASCADE'), nullable=False)
    uploaded_file_id = db.Column(PK_TYPE, db.ForeignKey('uploaded_files.id'), nullable=False)
    paper_size = db.Column(db.String(20), nullable=False)
    color_mode = db.Column(db.Enum('bw', 'color', name='item_color_mode'), nullable=False)
    duplex_mode = db.Column(db.Enum('single', 'long_edge', 'short_edge', name='item_duplex_mode'), nullable=False)
    orientation = db.Column(db.Enum('portrait', 'landscape', name='item_orientation'), nullable=False, default='portrait')
    quality = db.Column(db.Enum('draft', 'normal', 'high', name='item_quality'), nullable=False, default='normal')
    copies = db.Column(db.Integer, nullable=False, default=1)
    page_range = db.Column(db.String(100), nullable=False, default='all')
    selected_pages_count = db.Column(db.Integer, nullable=False)
    physical_sheets_count = db.Column(db.Integer, nullable=False)
    pages_per_sheet = db.Column(db.Integer, nullable=False, default=1)
    scaling_mode = db.Column(db.Enum('fit', 'actual', name='item_scaling'), nullable=False, default='fit')
    collate = db.Column(db.Boolean, nullable=False, default=True)
    options_json = db.Column(db.JSON, nullable=True)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)
    line_total = db.Column(db.Numeric(10, 2), nullable=False)

    order = db.relationship('PrintOrder', back_populates='items')
    uploaded_file = db.relationship('UploadedFile')
