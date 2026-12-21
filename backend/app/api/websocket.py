import asyncio
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.exceptions import AppError
from app.db.session import get_session_factory
from app.models.detection_task import DetectionTask
from app.realtime.events import WebSocketEventBus
from app.services.auth_service import get_user_from_token
from app.worker.task_manager import DetectionTaskManager


router = APIRouter(tags=["WebSocket"])
logger = logging.getLogger(__name__)
TERMINAL_STATUSES = {"completed", "failed", "stopped"}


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
            if task is None:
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

