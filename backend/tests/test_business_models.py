from decimal import Decimal

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app.models import (
    AlarmRecord,
    DetectionEvent,
    DetectionTask,
    Device,
    Elevator,
    User,
    VideoSource,
    WorkOrder,
)


def create_business_graph(db_session):
    user = User(
        username="business-test-admin",
        password_hash="not-used-in-this-test",
        role="admin",
    )
    elevator = Elevator(
        elevator_code="ELEVATOR-001",
        name="一号电梯",
        building_name="一号楼",
        location="一层东侧",
    )
    db_session.add_all([user, elevator])
    db_session.flush()

    device = Device(
        elevator_id=elevator.id,
        name="轿厢摄像头",
        device_type="camera",
    )
    db_session.add(device)
    db_session.flush()

    source = VideoSource(
        device_id=device.id,
        name="测试视频",
        source_type="file",
        created_by=user.id,
    )
    db_session.add(source)
    db_session.flush()

    task = DetectionTask(
        source_id=source.id,
        task_name="业务表迁移测试",
        created_by=user.id,
    )
    db_session.add(task)
    db_session.flush()

    event = DetectionEvent(
        task_id=task.id,
        source_id=source.id,
        event_key=f"task-{task.id}:track-7:0",
        track_id=7,
        class_name="motorcycle",
        confidence=Decimal("0.8800"),
        bbox={"x1": 10, "y1": 20, "x2": 300, "y2": 400},
        first_frame_index=100,
        first_video_time_ms=Decimal("3333.333"),
    )
    db_session.add(event)
    db_session.flush()

    alarm = AlarmRecord(
        task_id=task.id,
        source_id=source.id,
        event_id=event.id,
        event_key=event.event_key,
        track_id=event.track_id,
        class_name=event.class_name,
        confidence=event.confidence,
        alarm_type="two_wheeler_enter_elevator",
    )
    db_session.add(alarm)
    db_session.flush()

    work_order = WorkOrder(
        work_order_no="WO-20261221-0001",
        alarm_id=alarm.id,
        title="核查电瓶车进入电梯事件",
        description="请物业现场核实并处理。",
        assigned_user_id=user.id,
        created_by=user.id,
    )
    db_session.add(work_order)
    db_session.flush()
    return user, elevator, device, source, task, event, alarm, work_order


def test_business_entities_are_created_and_linked(db_session) -> None:
    table_names = set(inspect(db_session.bind).get_table_names())
    assert {
        "elevator",
        "detection_event",
        "work_order",
        "device",
        "alarm_record",
    }.issubset(table_names)

    _, elevator, device, source, task, event, alarm, work_order = (
        create_business_graph(db_session)
    )

    assert device.elevator_id == elevator.id
    assert event.source_id == source.id
    assert event.task_id == task.id
    assert event.status == "pending"
    assert event.direction == "unknown"
    assert alarm.event_id == event.id
    assert work_order.alarm_id == alarm.id
    assert work_order.status == "pending"
    assert work_order.priority == "normal"


def test_detection_event_key_must_be_unique(db_session) -> None:
    _, _, _, source, task, event, _, _ = create_business_graph(db_session)
    duplicate = DetectionEvent(
        task_id=task.id,
        source_id=source.id,
        event_key=event.event_key,
        track_id=8,
        class_name="motorcycle",
        confidence=Decimal("0.9000"),
        first_frame_index=120,
        first_video_time_ms=Decimal("4000.000"),
    )
    db_session.add(duplicate)

    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()
