import asyncio
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.exceptions import AppError
from app.db.session import get_session_factory
from app.models.detection_task import DetectionTask
from app.models.monitoring_point import MonitoringPoint
from app.realtime.events import WebSocketEventBus
from app.realtime.notifications import NotificationEventBus
from app.services.auth_service import get_user_from_token
from app.services.delivery_outbox_service import list_pending, mark_sent
from app.services import notification_service
from app.worker.task_manager import DetectionTaskManager


router = APIRouter(tags=["WebSocket"])
logger = logging.getLogger(__name__)
TERMINAL_STATUSES = {"completed", "failed", "stopped"}


@router.websocket("/ws/notifications")
async def notification_websocket(websocket: WebSocket) -> None:
    await websocket.accept()
    settings = websocket.app.state.settings
    notification_bus: NotificationEventBus = websocket.app.state.notification_bus
    subscriber_id: str | None = None
    user_id: int | None = None
    try:
        auth_message = await asyncio.wait_for(
            websocket.receive_json(),
            timeout=settings.websocket_auth_timeout_seconds,
        )
        if auth_message.get("type") != "auth" or not auth_message.get("token"):
            await websocket.close(code=1008, reason="首条消息必须认证")
            return
        session = get_session_factory()()
        try:
            user = get_user_from_token(
                session,
                str(auth_message["token"]),
                settings,
            )
            user_id = user.id
            _, _, unread_count = notification_service.list_notifications(
                session,
                user_id=user.id,
                unread_only=False,
                page=1,
                page_size=1,
            )
        finally:
            session.close()
        subscriber_id, queue = notification_bus.subscribe(user.id)
        await websocket.send_json(
            {
                "type": "notification_channel_ready",
                "version": 1,
                "data": {"user_id": user.id, "unread_count": unread_count},
            }
        )
        while True:
            message = await queue.get()
            await websocket.send_json(message)
    except TimeoutError:
        await websocket.close(code=1008, reason="认证超时")
    except WebSocketDisconnect:
        pass
    except AppError as exc:
        await websocket.close(code=1008, reason=exc.message)
    except Exception:
        logger.exception("通知 WebSocket 处理失败")
        try:
            await websocket.close(code=1011, reason="服务器内部错误")
        except RuntimeError:
            pass
    finally:
        if user_id is not None and subscriber_id is not None:
            notification_bus.unsubscribe(user_id, subscriber_id)


@router.websocket("/ws/detection/{task_id}")
async def detection_websocket(websocket: WebSocket, task_id: int) -> None:
    await websocket.accept()
    settings = websocket.app.state.settings
    event_bus: WebSocketEventBus = websocket.app.state.event_bus
    manager: DetectionTaskManager = websocket.app.state.task_manager
    subscriber_id: str | None = None

    try:
        auth_message = await asyncio.wait_for(
            websocket.receive_json(),
            timeout=settings.websocket_auth_timeout_seconds,
        )
        if auth_message.get("type") != "auth" or not auth_message.get("token"):
            await websocket.close(code=1008, reason="首条消息必须认证")
            return

        session = get_session_factory()()
        try:
            user = get_user_from_token(
                session,
                str(auth_message["token"]),
                settings,
            )
            task = session.get(DetectionTask, task_id)
            source = (
                session.get(MonitoringPoint, task.source_id)
                if task is not None
                else None
            )
            if (
                task is None
                or source is None
                or (
                    user.role != "admin"
                    and source.created_by != user.id
                )
            ):
                await websocket.close(code=1008, reason="检测任务不存在")
                return
            status_payload = {
                "type": "task_status",
                "version": 1,
                "task_id": task_id,
                "data": {
                    "status": task.status,
                    "progress": task.progress,
                    "error_message": task.error_message,
                },
            }
        finally:
            session.close()

        subscriber_id, queue = event_bus.subscribe(task_id)
        await websocket.send_json(
            {
                "type": "auth_ok",
                "version": 1,
                "task_id": task_id,
                "data": {"user_id": user.id},
            }
        )
        await websocket.send_json(status_payload)

        delivery_session = get_session_factory()()
        try:
            for outbox in list_pending(delivery_session, task_id=task_id):
                await websocket.send_json(
                    {
                        "type": "alarm",
                        "version": 1,
                        "task_id": task_id,
                        "data": outbox.payload,
                    }
                )
                mark_sent(delivery_session, outbox)
        finally:
            delivery_session.close()

        if not manager.is_active(task_id):
            await websocket.close(code=1000, reason="检测任务已结束")
            return

        while True:
            message = await queue.get()
            await websocket.send_json(message)
            if (
                message.get("type") == "task_status"
                and message.get("data", {}).get("status")
                in TERMINAL_STATUSES
            ):
                await websocket.close(code=1000, reason="检测任务已结束")
                return
    except TimeoutError:
        await websocket.close(code=1008, reason="认证超时")
    except WebSocketDisconnect:
        pass
    except AppError as exc:
        try:
            await websocket.send_json(
                {
                    "type": "error",
                    "version": 1,
                    "task_id": task_id,
                    "data": {"message": exc.message},
                }
            )
            await websocket.close(code=1008, reason=exc.message)
        except RuntimeError:
            pass
    except Exception:
        logger.exception("WebSocket 处理失败: task_id=%s", task_id)
        try:
            await websocket.close(code=1011, reason="服务器内部错误")
        except RuntimeError:
            pass
    finally:
        if subscriber_id is not None:
            event_bus.unsubscribe(task_id, subscriber_id)

