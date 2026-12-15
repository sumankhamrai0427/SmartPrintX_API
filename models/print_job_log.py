from datetime import datetime, timezone
from config.extensions import Model, db, PK_TYPE


class PrintJobAttempt(Model):
    __tablename__ = 'print_job_attempts'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    job_id = db.Column(PK_TYPE, db.ForeignKey('print_jobs.id', ondelete='CASCADE'), nullable=False)
    agent_id = db.Column(PK_TYPE, db.ForeignKey('agents.id', ondelete='CASCADE'), nullable=False)
    attempt_number = db.Column(db.Integer, nullable=False)
    spooler_job_id = db.Column(db.Integer, nullable=True)
    status = db.Column(db.String(40), nullable=False)
    error_message = db.Column(db.Text, nullable=True)
    started_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    ended_at = db.Column(db.DateTime, nullable=True)


class PrintJobLog(Model):
    __tablename__ = 'print_job_logs'

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    job_id = db.Column(PK_TYPE, db.ForeignKey('print_jobs.id', ondelete='CASCADE'), nullable=False)
    actor_type = db.Column(db.Enum('system', 'agent', 'admin', 'customer', name='job_log_actor'), nullable=False)
    actor_id = db.Column(PK_TYPE, nullable=True)
    from_status = db.Column(db.String(40), nullable=True)
    to_status = db.Column(db.String(40), nullable=False)
    message = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
