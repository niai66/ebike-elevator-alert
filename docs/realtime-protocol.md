# 视频上传、后台任务与实时协议

## 1. 本地视频流程

```text
上传视频
  -> 保存文件并读取元数据
  -> 创建 video_source
  -> 通过 ROI 接口保存电梯轿厢区域
  -> 启动检测任务
  -> 后台 Worker 检测
  -> MJPEG 展示标注画面
  -> WebSocket 推送状态、结果和告警
  -> 任务完成或停止
```

任务启动前必须存在真实模型权重。当前默认路径：

```text
weights/elevator_yolov8n-best.pt
```

## 2. 上传接口

```http
POST /api/videos/upload
Authorization: Bearer <token>
Content-Type: multipart/form-data
```

表单字段：

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `file` | 是 | MP4、AVI、MOV、MKV 或 WebM |
| `name` | 否 | 视频源名称 |

服务端执行：

- 扩展名和 MIME 校验。
- 分块写入临时文件。
- 最大上传大小限制。
- SHA-256 计算。
- OpenCV 视频打开、分辨率、帧率和时长检查。
- 失败时删除临时文件和最终文件。

## 3. ROI

```http
PUT /api/videos/{source_id}/roi
```

```json
{
  "points": [
    [0.20, 0.15],
    [0.80, 0.15],
    [0.95, 0.90],
    [0.05, 0.90]
  ],
  "min_overlap": 0.15,
  "door_line": {
    "start": [0.10, 0.82],
    "end": [0.90, 0.82],
    "margin": 0.015
  }
}
```

没有 ROI 时任务启动返回 422。`door_line` 可省略以兼容旧视频源；配置门线后启用门外、进入中、厢内、离开的跨线状态机。

## 4. 启动任务

```http
POST /api/detection/start
```

```json
{
  "source_id": 1,
  "task_name": "一号电梯测试",
  "confidence": 0.5,
  "iou": 0.45,
  "image_size": 640,
  "frame_interval": 1,
  "target_classes": ["bicycle", "e-bike"],
  "entry_frames": 5,
  "exit_frames": 10,
  "lost_grace_frames": 5,
  "detection_record_interval": 10
}
```

启动接口只创建任务并提交后台线程，不在 HTTP 请求中执行视频循环。

## 5. 状态和停止

```http
GET /api/detection/{task_id}/status
POST /api/detection/{task_id}/stop
```

主要状态：

- `queued`
- `running`
- `stopping`
- `completed`
- `failed`
- `stopped`

线程池容量由：

```text
APP_MAX_CONCURRENT_DETECTION_TASKS
APP_MAX_PENDING_DETECTION_TASKS
```

控制。

## 6. MJPEG

先获取短期 ticket：

```http
POST /api/detection/{task_id}/stream-ticket
Authorization: Bearer <token>
```

返回：

```json
{
  "ticket": "short-lived-random-ticket",
  "url": "/api/video/stream/1?ticket=short-lived-random-ticket",
  "expires_in": 60
}
```

浏览器可以使用：

```html
<img src="/api/video/stream/1?ticket=one-time-random-ticket" />
```

JWT 不放入媒体 URL。ticket 默认 60 秒内有效，过期后新连接会被拒绝。

## 7. WebSocket

连接：

```text
ws://127.0.0.1:8000/ws/detection/{task_id}
```

连接后必须在超时时间内发送第一条认证消息：

```json
{
  "type": "auth",
  "token": "<access_token>"
}
```

认证成功：

```json
{
  "type": "auth_ok",
  "version": 1,
  "task_id": 1,
  "data": {
    "user_id": 1
  }
}
```

消息格式：

```json
{
  "type": "task_status | detection_result | detection_event | alarm | error",
  "version": 1,
  "task_id": 1,
  "timestamp": "2026-11-14T10:00:00Z",
  "data": {}
}
```

`detection_event` 消息的 `data.action` 为 `started`、`confirmed`、`cancelled` 或 `closed`。只有 `confirmed` 转换会继续生成 `alarm` 消息，并在告警数据中携带 `event_id`。

检测结果推送按 `APP_WEBSOCKET_RESULT_INTERVAL_MS` 节流。告警消息只在数据库提交成功后发送。

## 8. 告警截图

```http
GET /api/alarms/{alarm_id}/image
Authorization: Bearer <token>
```

截图保存在：

```text
uploads/alarms
```

数据库只保存相对路径。接口会验证路径必须位于告警截图目录内。

## 9. 数据库写入策略

- 不按原始视频帧写 MySQL。
- 检测记录按 `detection_record_interval` 抽样。
- 事件只在 `started`、`confirmed`、`cancelled`、`closed` 状态变化时写 `detection_event`。
- 任务进度按 `worker_commit_interval_seconds` 提交。
- 告警确认后立即保存截图并提交告警事务。
- WebSocket 推送失败不回滚已经落库的告警。

## 10. 当前边界

- 只支持已上传的本地视频任务。
- 电脑摄像头和 RTSP 在第七阶段接入。
- 没有训练权重时任务启动明确失败。
- 尚未在真实训练模型和真实电梯视频上执行端到端效果验证。

