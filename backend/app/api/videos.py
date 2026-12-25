from typing import Annotated

from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile
import cv2
from sqlalchemy.orm import Session

from app.api.deps import (
    PageParams,
    get_current_user,
    get_file_storage,
    pagination,
    require_admin,
)
from app.core.exceptions import AppError
from app.db.session import get_db
from app.models.enums import VideoSourceStatus, VideoSourceType
from app.models.user import User
from app.schemas.common import ApiResponse, PageData
from app.schemas.video_source import (
    RoiUpdate,
    VideoSourceCreate,
    VideoSourceRead,
    VideoSourceUpdate,
)
from app.services import video_source_service
from app.services.file_storage import FileStorageError, FileStorageService
from app.video.base import VideoSourceError
from app.video.rtsp_source import RTSPSource


router = APIRouter(prefix="/videos", tags=["Video Sources"])


@router.post("", response_model=ApiResponse[VideoSourceRead])
def create_video_source(
    payload: VideoSourceCreate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse[VideoSourceRead]:
    if user.role != "admin" and payload.source_type != VideoSourceType.RTSP:
        raise AppError("普通用户只能新增 RTSP 监控设备", status_code=403)
    source = video_source_service.create_video_source(
        db,
        payload,
        created_by=user.id,
    )
    return ApiResponse(data=VideoSourceRead.model_validate(source))


@router.post("/upload", response_model=ApiResponse[VideoSourceRead])
async def upload_video(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_admin)],
    storage: Annotated[FileStorageService, Depends(get_file_storage)],
    file: Annotated[UploadFile, File(description="MP4/AVI 等视频文件")],
    name: Annotated[str | None, Form()] = None,
    building_name: Annotated[str | None, Form()] = None,
    elevator_name: Annotated[str | None, Form()] = None,
    location: Annotated[str | None, Form()] = None,
) -> ApiResponse[VideoSourceRead]:
    if name is not None and len(name) > 100:
        raise AppError("视频源名称不能超过 100 个字符", status_code=422)

    try:
        stored = await storage.save_video_upload(file)
    except FileStorageError as exc:
        status_code = 413 if "大小限制" in str(exc) else 422
        raise AppError(str(exc), status_code=status_code) from exc

    try:
        source_name = (
            name.strip()
            if name and name.strip()
            else Path(stored.original_filename).stem[:100]
        )
        source = video_source_service.create_uploaded_video_source(
            db,
            stored,
            name=source_name,
            building_name=building_name.strip() if building_name and building_name.strip() else None,
            elevator_name=elevator_name.strip() if elevator_name and elevator_name.strip() else None,
            location=location.strip() if location and location.strip() else None,
            created_by=user.id,
        )
    except Exception:
        db.rollback()
        storage.delete_relative_file(stored.relative_path)
        raise

    return ApiResponse(data=VideoSourceRead.model_validate(source))


@router.get("", response_model=ApiResponse[PageData[VideoSourceRead]])
def list_video_sources(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    page_params: Annotated[PageParams, Depends(pagination)],
    source_type: VideoSourceType | None = Query(default=None),
    status: VideoSourceStatus | None = Query(default=None),
    creator: str | None = Query(default=None, max_length=50),
) -> ApiResponse[PageData[VideoSourceRead]]:
    items, total = video_source_service.list_video_sources(
        db,
        page=page_params.page,
        page_size=page_params.page_size,
        source_type=source_type,
        status=status,
        creator_keyword=creator if user.role == "admin" else None,
        owner_id=None if user.role == "admin" else user.id,
    )
    return ApiResponse(
        data=PageData[VideoSourceRead](
            items=[VideoSourceRead.model_validate(item) for item in items],
            total=total,
            page=page_params.page,
            page_size=page_params.page_size,
        )
    )


@router.get("/{source_id}", response_model=ApiResponse[VideoSourceRead])
def get_video_source(
    source_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse[VideoSourceRead]:
    source = video_source_service.get_video_source(
        db,
        source_id,
        owner_id=None if user.role == "admin" else user.id,
    )
    return ApiResponse(data=VideoSourceRead.model_validate(source))


@router.get("/{source_id}/preview")
def get_video_preview(
    source_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    storage: Annotated[FileStorageService, Depends(get_file_storage)],
    position_ms: int = Query(default=0, ge=0),
) -> Response:
    source = video_source_service.get_video_source(
        db,
        source_id,
        owner_id=None if user.role == "admin" else user.id,
    )
    if source.source_type == "rtsp":
        try:
            with RTSPSource(
                source.source_uri or "",
                reconnect_attempts=0,
            ) as video:
                packet = video.read()
        except VideoSourceError as exc:
            raise AppError(str(exc), status_code=422) from exc
        if packet is None:
            raise AppError("RTSP 视频流没有返回画面", status_code=422)
        success, image = cv2.imencode(
            ".jpg",
            packet.frame,
            [cv2.IMWRITE_JPEG_QUALITY, 85],
        )
        if not success:
            raise AppError("RTSP 预览帧编码失败", status_code=422)
        return Response(
            content=image.tobytes(),
            media_type="image/jpeg",
            headers={"Cache-Control": "no-store"},
        )
    if source.source_type != "file" or not source.storage_path:
        raise AppError("当前仅支持本地视频或 RTSP 预览", status_code=422)
    try:
        image = storage.read_video_preview(
            source.storage_path,
            position_ms=position_ms,
        )
    except FileStorageError as exc:
        raise AppError(str(exc), status_code=422) from exc
    return Response(
        content=image,
        media_type="image/jpeg",
        headers={"Cache-Control": "private, max-age=60"},
    )


@router.put("/{source_id}", response_model=ApiResponse[VideoSourceRead])
def update_video_source(
    source_id: int,
    payload: VideoSourceUpdate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse[VideoSourceRead]:
    owner_id = None if user.role == "admin" else user.id
    if user.role != "admin":
        if payload.source_type not in {None, VideoSourceType.RTSP}:
            raise AppError("普通用户只能维护 RTSP 监控设备", status_code=403)
        if (
            "storage_path" in payload.model_fields_set
            or "status" in payload.model_fields_set
        ):
            raise AppError(
                "普通用户不能修改文件路径或在线状态",
                status_code=403,
            )
    source = video_source_service.update_video_source(
        db,
        source_id,
        payload,
        updated_by=user.id,
        owner_id=owner_id,
    )
    return ApiResponse(data=VideoSourceRead.model_validate(source))


@router.delete("/{source_id}", response_model=ApiResponse[None])
def delete_video_source(
    source_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    storage: Annotated[FileStorageService, Depends(get_file_storage)],
) -> ApiResponse[None]:
    owner_id = None if user.role == "admin" else user.id
    source = video_source_service.get_video_source(
        db,
        source_id,
        owner_id=owner_id,
    )
    storage_path = source.storage_path
    video_source_service.delete_video_source(
        db,
        source_id,
        deleted_by=user.id,
        owner_id=owner_id,
    )
    if storage_path:
        storage.delete_relative_file(storage_path)
    return ApiResponse(message="视频源已删除")


@router.get("/{source_id}/roi", response_model=ApiResponse[RoiUpdate | None])
def get_roi(
    source_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> ApiResponse[RoiUpdate | None]:
    region = video_source_service.get_roi(
        db,
        source_id,
        owner_id=None if user.role == "admin" else user.id,
    )
    data = (
        RoiUpdate(
            points=list(region.points),
            min_overlap=region.min_overlap,
            door_line=(
                region.door_line.to_dict()
                if region.door_line is not None
                else None
            ),
        )
        if region is not None
        else None
    )
    return ApiResponse(data=data)


@router.put("/{source_id}/roi", response_model=ApiResponse[RoiUpdate])
def update_roi(
    source_id: int,
    payload: RoiUpdate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_admin)],
) -> ApiResponse[RoiUpdate]:
    video_source_service.update_roi(db, source_id, payload, updated_by=user.id)
    return ApiResponse(data=payload)

