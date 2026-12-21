from dataclasses import asdict
import logging

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai.violation import ViolationEvent
from app.models.alarm import AlarmRecord
from app.services.file_storage import FileStorageService
from app.utils.time import utc_now


logger = logging.getLogger(__name__)


class AlarmEventService:
    def __init__(self, storage: FileStorageService) -> None:
        self.storage = storage

    def persist(
        self,
        db: Session,
        *,
        task_id: int,
        source_id: int,
        event: ViolationEvent,
        annotated_frame,
    ) -> AlarmRecord | None:
        image_path = self.storage.save_alarm_frame(
            task_id=task_id,
            event_key=event.event_key,
            frame=annotated_frame,
        )
        alarm = AlarmRecord(
            task_id=task_id,
            source_id=source_id,
            event_key=event.event_key,
            track_id=event.track_id,
            alarm_type="two_wheeler_enter_elevator",
            class_name=event.class_name,
            confidence=event.confidence,
            bbox=asdict(event.bbox),
            image_path=image_path,
            alarm_time=utc_now(),
            status="pending",
        )
        db.add(alarm)
        try:
            db.commit()
            db.refresh(alarm)
            return alarm
        except IntegrityError:
            db.rollback()
            self.storage.delete_relative_file(image_path)
            existing = db.scalar(
                select(AlarmRecord).where(
                    AlarmRecord.event_key == event.event_key
                )
            )
            if existing is not None:
                logger.warning("重复违规事件已忽略: %s", event.event_key)
                return None
            raise
        except Exception:
            db.rollback()
            self.storage.delete_relative_file(image_path)
            raise

