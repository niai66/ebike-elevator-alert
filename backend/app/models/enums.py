from enum import StrEnum


class UserRole(StrEnum):
    ADMIN = "admin"
    OPERATOR = "operator"


class DeviceStatus(StrEnum):
    ONLINE = "online"
    OFFLINE = "offline"
    DISABLED = "disabled"


class DeviceType(StrEnum):
    CAMERA = "camera"
    RTSP_CAMERA = "rtsp_camera"


class VideoSourceType(StrEnum):
    FILE = "file"
    CAMERA = "camera"
    RTSP = "rtsp"


class VideoSourceStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    ERROR = "error"


class DetectionTaskStatus(StrEnum):
    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    STOPPING = "stopping"
    COMPLETED = "completed"
    FAILED = "failed"
    STOPPED = "stopped"


class AlarmStatus(StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    PROCESSED = "processed"
    IGNORED = "ignored"


class ElevatorStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    MAINTENANCE = "maintenance"


class DetectionEventStatus(StrEnum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    EFFECTIVE = "effective"
    REVOKED = "revoked"
    CANCELLED = "cancelled"
    CLOSED = "closed"


class DetectionEventDirection(StrEnum):
    INBOUND = "inbound"
    OUTBOUND = "outbound"
    UNKNOWN = "unknown"


class WorkOrderPriority(StrEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class WorkOrderStatus(StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"

