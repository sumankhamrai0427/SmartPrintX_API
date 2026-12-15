from datetime import datetime, timezone
from config.extensions import Model, db, PK_TYPE


class PrintJob(Model):
    __tablename__ = 'print_jobs'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    store_id = db.Column(PK_TYPE, db.ForeignKey('stores.id', ondelete='CASCADE'), nullable=False)
    order_id = db.Column(PK_TYPE, db.ForeignKey('print_orders.id', ondelete='CASCADE'), nullable=False)
    order_item_id = db.Column(PK_TYPE, db.ForeignKey('print_order_items.id', ondelete='CASCADE'), nullable=False)
    printer_id = db.Column(PK_TYPE, db.ForeignKey('printers.id', ondelete='SET NULL'), nullable=True)
    assigned_agent_id = db.Column(PK_TYPE, db.ForeignKey('agents.id', ondelete='SET NULL'), nullable=True)
    status = db.Column(
        db.Enum(
            'Pending', 'Paid', 'Queued', 'Assigned', 'Downloading', 'Printing',
            'Completed', 'Failed', 'Cancelled', 'Requires Attention',
            name='print_job_status',
        ),
        nullable=False,
        default='Pending',
    )
    idempotency_key = db.Column(db.String(36), unique=True, nullable=False)
    lease_token = db.Column(db.String(64), nullable=True)
    lease_expires_at = db.Column(db.DateTime, nullable=True)
    attempt_count = db.Column(db.Integer, nullable=False, default=0)
    spooler_job_id = db.Column(db.Integer, nullable=True)
    is_reprint = db.Column(db.Boolean, nullable=False, default=False)
    reprint_authorized_by = db.Column(PK_TYPE, db.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    last_error = db.Column(db.Text, nullable=True)
    started_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    order = db.relationship('PrintOrder')
    order_item = db.relationship('PrintOrderItem')
    printer = db.relationship('Printer')
    agent = db.relationship('Agent')
