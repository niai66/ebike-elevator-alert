from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.system_setting import SystemSetting
from app.models.user import User
from app.schemas.settings import (
    SystemSettingsData,
    SystemSettingsUpdate,
)


SETTING_DESCRIPTIONS = {
    "yolo_confidence": "YOLO 候选框置信度阈值，需低于跟踪高分阈值",
    "yolo_iou": "YOLO 默认 IoU 阈值",
    "frame_interval": "默认检测抽帧间隔",
    "violation_entry_frames": "违规进入确认帧数",
    "violation_effective_frames": "告警生效观察帧数",
    "violation_exit_frames": "违规离开确认帧数",
    "violation_lost_grace_frames": "跟踪丢失宽限帧数",
    "alarm_confidence_threshold": "生成告警所需最低置信度",
    "alarm_cooldown_seconds": "语音播报冷却时间预留值，不抑制事件和告警记录",
    "websocket_result_interval_ms": "检测结果 WebSocket 推送间隔",
}


def get_system_settings(db: Session) -> SystemSettingsData:
    defaults = _default_values()
    existing = {
        item.config_key: item
        for item in db.scalars(select(SystemSetting))
    }
    created = False
    for key, value in defaults.items():
        if key not in existing:
            setting = SystemSetting(
                config_key=key,
                config_value=value,
                description=SETTING_DESCRIPTIONS.get(key),
            )
            db.add(setting)
            created = True
    if created:
        db.commit()

    values = {
        key: existing[key].config_value if key in existing else value
        for key, value in defaults.items()
    }
    return SystemSettingsData(**values)


def update_system_settings(
    db: Session,
    payload: SystemSettingsUpdate,
    *,
    user: User,
) -> SystemSettingsData:
    get_system_settings(db)
    changes = {
        key: value
        for key, value in payload.model_dump(
            exclude_unset=True,
            mode="json",
        ).items()
        if value is not None
    }
    if changes:
        settings_by_key = {
            item.config_key: item
            for item in db.scalars(
                select(SystemSetting).where(
                    SystemSetting.config_key.in_(changes)
                )
            )
        }
        for key, value in changes.items():
            setting = settings_by_key[key]
            setting.config_value = value
            setting.updated_by = user.id
        db.commit()
    return get_system_settings(db)


def _default_values() -> dict[str, Any]:
    settings = get_settings()
    return {
        "yolo_confidence": settings.yolo_confidence,
        "yolo_iou": settings.yolo_iou,
        "frame_interval": 1,
        "violation_entry_frames": settings.violation_entry_frames,
        "violation_effective_frames": settings.violation_effective_frames,
        "violation_exit_frames": settings.violation_exit_frames,
        "violation_lost_grace_frames": settings.violation_lost_grace_frames,
        "alarm_confidence_threshold": settings.alarm_confidence_threshold,
        "alarm_cooldown_seconds": settings.alarm_cooldown_seconds,
        "websocket_result_interval_ms": settings.websocket_result_interval_ms,
    }

