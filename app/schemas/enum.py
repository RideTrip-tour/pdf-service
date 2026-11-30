from enum import StrEnum


class TaskStatus(StrEnum):
    READY = "ready"
    TIMEOUT = "timeout"
    FAILED = "failed"
    PROCESSING = "processing"
    PENDING = "pending"
