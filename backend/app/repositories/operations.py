from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AgentRun, Device, Feedback, Ticket, UsageRecord


class OperationsRepository:
    def __init__(self, db: Session):
        self.db = db

    def latest_usage(self, user_id: str) -> tuple[Device | None, UsageRecord | None]:
        device = self.db.scalar(select(Device).where(Device.user_id == user_id))
        if device is None:
            return None, None
        record = self.db.scalar(
            select(UsageRecord)
            .where(UsageRecord.device_id == device.id)
            .order_by(UsageRecord.record_month.desc())
        )
        return device, record

    def create_ticket(self, user_id: str, query: str) -> Ticket:
        ticket = Ticket(user_id=user_id, title=query[:80], description=query)
        self.db.add(ticket)
        self.db.commit()
        return ticket

    def get_run(self, run_id: str) -> AgentRun | None:
        return self.db.get(AgentRun, run_id)

    def add_feedback(self, feedback: Feedback) -> Feedback:
        self.db.add(feedback)
        self.db.commit()
        return feedback
