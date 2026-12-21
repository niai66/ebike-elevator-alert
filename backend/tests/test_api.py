from datetime import datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.alarm import AlarmHandleRecord, AlarmRecord
from app.models.detection_task import DetectionTask
from app.models.user import User
from app.models.video_source import VideoSource


def create_admin(db: Session) -> User:
    user = User(
        username="admin",
        password_hash=hash_password("Admin123!"),
        role="admin",
        status=1,
        token_version=1,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def login_headers(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "Admin123!"},
    )
    assert response.status_code == 200
    token = response.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_login_me_and_logout_invalidate_token(
    client: TestClient,
    db_session: Session,
) -> None:
    create_admin(db_session)
    headers = login_headers(client)

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["data"]["username"] == "admin"

    logout = client.post("/api/auth/logout", headers=headers)
    assert logout.status_code == 200

    expired = client.get("/api/auth/me", headers=headers)
    assert expired.status_code == 401
    assert expired.json()["code"] == 401


def test_device_crud(
    client: TestClient,
    db_session: Session,
) -> None:
    create_admin(db_session)
    headers = login_headers(client)

    created = client.post(
        "/api/devices",
        headers=headers,
        json={
            "name": "1 号楼电梯摄像头",
            "location": "1 号楼",
            "device_type": "camera",
            "status": "online",
        },
    )
    assert created.status_code == 200
    device = created.json()["data"]

    listed = client.get("/api/devices", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["data"]["total"] == 1

    updated = client.put(
        f"/api/devices/{device['id']}",
        headers=headers,
        json={"status": "offline"},
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["status"] == "offline"

    deleted = client.delete(
        f"/api/devices/{device['id']}",
        headers=headers,
    )
    assert deleted.status_code == 200


def test_video_source_and_roi(
    client: TestClient,
    db_session: Session,
) -> None:
    create_admin(db_session)
    headers = login_headers(client)

    created = client.post(
        "/api/videos",
        headers=headers,
        json={
            "name": "测试视频",
            "source_type": "file",
            "storage_path": "uploads/videos/demo.mp4",
        },
    )
    assert created.status_code == 200
    source_id = created.json()["data"]["id"]

    roi = client.put(
        f"/api/videos/{source_id}/roi",
        headers=headers,
        json={
            "points": [
                [0.2, 0.2],
                [0.8, 0.2],
                [0.8, 0.8],
                [0.2, 0.8],
            ],
            "min_overlap": 0.15,
        },
    )
    assert roi.status_code == 200

    loaded = client.get(f"/api/videos/{source_id}/roi", headers=headers)
    assert loaded.status_code == 200
    assert loaded.json()["data"]["points"][0] == [0.2, 0.2]


def test_settings_and_statistics(
    client: TestClient,
    db_session: Session,
) -> None:
    create_admin(db_session)
    headers = login_headers(client)

    current = client.get("/api/settings", headers=headers)
    assert current.status_code == 200
    assert current.json()["data"]["yolo_confidence"] == 0.5

    updated = client.put(
        "/api/settings",
        headers=headers,
        json={"violation_entry_frames": 8},
    )
    assert updated.status_code == 200
    assert updated.json()["data"]["violation_entry_frames"] == 8

    overview = client.get("/api/statistics/overview", headers=headers)
    assert overview.status_code == 200
    assert overview.json()["data"]["total_alarm_count"] == 0


def test_alarm_status_update_creates_handle_record(
    client: TestClient,
    db_session: Session,
) -> None:
    user = create_admin(db_session)
    headers = login_headers(client)
    source = VideoSource(
        name="告警视频源",
        source_type="file",
        storage_path="uploads/videos/alarm.mp4",
        status="active",
        created_by=user.id,
    )
    db_session.add(source)
    db_session.commit()
    db_session.refresh(source)
    task = DetectionTask(
        source_id=source.id,
        task_name="告警测试任务",
        status="completed",
        created_by=user.id,
    )
    db_session.add(task)
    db_session.commit()
    db_session.refresh(task)
    alarm = AlarmRecord(
        task_id=task.id,
        source_id=source.id,
        event_key="task:1:0",
        track_id=1,
        alarm_type="two_wheeler_enter_elevator",
        class_name="motorcycle",
        confidence=0.9,
        bbox={"x1": 10, "y1": 20, "x2": 80, "y2": 120},
        alarm_time=datetime(2026, 11, 14, 10, 0, 0),
        status="pending",
    )
    db_session.add(alarm)
    db_session.commit()
    db_session.refresh(alarm)

    response = client.put(
        f"/api/alarms/{alarm.id}/status",
        headers=headers,
        json={"status": "processed", "remark": "已现场核查"},
    )
    assert response.status_code == 200
    assert response.json()["data"]["status"] == "processed"

    detail = client.get(f"/api/alarms/{alarm.id}", headers=headers)
    assert detail.status_code == 200
    assert len(detail.json()["data"]["handle_records"]) == 1
    assert db_session.query(AlarmHandleRecord).count() == 1

