# 基于目标检测的电瓶车进入电梯识别与告警系统项目实施计划

## 1. 编制说明

### 1.1 编制依据

本计划依据以下文件编制：

- 根目录 `AGENTS.md` 中的项目定位、技术栈、架构原则和八阶段开发流程。
- `docs/system-design.docx` 中的需求、总体架构、功能模块、业务流程、数据库、接口、前端、测试和实施计划。
- 当前仓库状态。仓库目前尚无业务代码，规划以“本地视频核心闭环优先，再扩展摄像头和 RTSP”为主线。

### 1.2 计划结论

设计文档的总体方向可行，前后端分离、FastAPI 后台 Worker、YOLO 检测、ByteTrack 跟踪、ROI 判断、告警与实时推送的整体架构不需要更换。

进入编码前，需要先确认若干设计修正：

1. 设备管理 API 已出现，但数据库没有设备表。
2. 设计文档采用“浏览器采集电脑摄像头画面”的方案，不能把它简单实现成后端直接打开的本地摄像头。
3. 文档要求“同一次违规事件不能重复告警”，但告警表缺少可落库的事件唯一键。
4. 检测任务缺少算法配置和 ROI 快照，任务结果难以复现。
5. 前端规划了系统设置和历史检测记录，但数据库和 API 没有完整支撑。
6. MJPEG、WebSocket 和告警截图的认证方式没有定义。

这些修正都在现有技术栈和总体架构内完成，不引入 Redis、消息队列、微服务或前后端框架替换。

### 1.3 实施边界

本项目最终定位是完整的 AI 视觉监控应用，而不是单文件 YOLO 演示。实施范围包括：

- 用户登录与基础角色控制。
- 设备、视频源和 ROI 管理。
- 本地视频、浏览器电脑摄像头和 RTSP 视频接入。
- YOLO 目标检测、ByteTrack 目标跟踪、ROI 判断和连续帧违规确认。
- 检测任务后台运行、状态查询、MJPEG 实时画面和 WebSocket 消息。
- 告警生成、截图保存、告警处理和统计查询。
- 检测记录抽样保存和历史追溯。
- Vue 3 管理平台。
- 功能测试、模型评估、违规判断评估和性能测试。

首版不包含微服务、分布式调度、Redis、RocketMQ、复杂多租户、云端推理和模型训练平台。

## 2. 功能模块清单

| 编号 | 功能模块 | 必须实现的能力 | 优先级 |
| --- | --- | --- | --- |
| M01 | 用户认证 | 登录、退出、当前用户、JWT 校验、密码哈希、基础角色控制 | 核心 |
| M02 | 设备管理 | 摄像头/RTSP 设备信息、位置、在线状态、增删改查 | 核心 |
| M03 | 视频源管理 | 本地视频上传、摄像头会话、RTSP 地址、视频元数据、启停和连接测试 | 核心 |
| M04 | ROI 管理 | 在画面上绘制多边形、归一化坐标保存、读取和校验 | 核心 |
| M05 | 检测任务管理 | 创建、排队、启动、停止、状态、进度、异常信息和历史任务 | 核心 |
| M06 | YOLO 目标检测 | 模型单例加载、单帧推理、类别/置信度/检测框输出、模型与类别校验 | 核心 |
| M07 | ByteTrack 目标跟踪 | 每个任务独立跟踪状态、track_id 关联、丢帧容错 | 核心 |
| M08 | 违规判断 | 中心点 ROI 判断、检测框与 ROI 重叠、连续帧确认、离开重置 | 核心 |
| M09 | 违规事件去重 | 同一任务、同一跟踪目标的一次进入行为只生成一条告警 | 核心 |
| M10 | 告警管理 | 告警入库、截图保存、列表、详情、状态修改、处理记录 | 核心 |
| M11 | 检测记录与历史查询 | 抽样保存检测结果、按任务/时间/状态查询、避免每帧写库 | 核心 |
| M12 | 实时监控 | MJPEG 标注画面、WebSocket 任务状态/检测结果/告警消息 | 核心 |
| M13 | 数据统计 | 今日/本周/本月告警、设备排行、状态分布、趋势图 | 建议 |
| M14 | 系统设置 | 置信度、IoU、检测间隔、连续帧阈值、实时推送频率等默认配置 | 建议 |
| M15 | 文件存储与清理 | 视频和告警截图存放、路径隔离、格式/大小校验、删除保留策略 | 核心 |
| M16 | 日志与异常处理 | 任务异常、视频异常、数据库异常、WebSocket 断开和重连记录 | 核心 |

## 3. 系统模块关系

### 3.1 各层职责

| 层 | 主要职责 | 不应承担的职责 |
| --- | --- | --- |
| Vue 3 前端 | 登录、任务操作、ROI 绘制、MJPEG 展示、WebSocket 消息展示、表格和图表 | 不直接访问 MySQL，不自行判断违规，不拼接本地文件系统路径 |
| FastAPI 后端 | 认证、业务校验、API、任务编排、文件元数据、数据库事务和权限 | 不在普通 HTTP 请求中执行完整视频循环 |
| 视频处理层 | 统一打开文件/浏览器帧/RTSP，输出带序号和时间戳的视频帧 | 不处理告警业务，不直接写业务表 |
| AI 识别层 | YOLO 推理、ByteTrack 跟踪、ROI 几何判断、状态机输出违规事件 | 不直接依赖 FastAPI、MySQL 或前端 |
| 后台 Worker | 串联视频源、检测、跟踪、违规判断、截图、入库和消息发布 | 不把每个视频帧都写入数据库 |
| 数据存储层 | MySQL 保存业务数据，文件系统保存视频和截图 | 数据库不保存大体积视频二进制 |

### 3.2 组件关系

```mermaid
flowchart LR
    UI[Vue 3 管理平台]
    API[FastAPI REST API]
    WS[WebSocket 消息]
    MJPEG[MJPEG 视频流]
    TM[DetectionTaskManager]
    W[DetectionWorker]
    VS[VideoSource]
    D[YOLO Detector]
    T[ByteTrack Tracker]
    R[ROI 与违规状态机]
    E[告警事件服务]
    DB[(MySQL 8.0)]
    FS[(本地文件系统)]

    UI -->|Axios REST| API
    UI <-->|任务状态/检测结果/告警| WS
    UI -->|标注后画面| MJPEG
    API -->|创建/停止任务| TM
    TM --> W
    W --> VS
    VS --> D
    D --> T
    T --> R
    R --> E
    E --> DB
    E --> FS
    E --> WS
    API --> DB
    API --> FS
```

### 3.3 核心数据流

1. 前端通过 REST 上传视频或创建摄像头/RTSP 检测任务。
2. FastAPI 校验用户、视频源、ROI 和任务参数，写入任务记录并交给任务管理器。
3. 后台 Worker 打开统一视频源，逐帧读取 `FramePacket`。
4. YOLO 输出标准化检测结果，ByteTrack 为目标分配 `track_id`。
5. ROI 与违规状态机维护每个 `track_id` 的状态和连续帧计数。
6. 违规事件先生成截图和唯一事件键，再将告警写入 MySQL。
7. 告警落库成功后，通过 WebSocket 推送；MJPEG 持续输出最新标注画面。
8. 前端通过 REST 查询历史任务、检测记录、告警和统计数据。

### 3.4 关键约束

- YOLO 模型实例尽量全局复用，推理并发必须有上限。
- ByteTrack 状态必须按任务隔离，不同视频任务不能共享 `track_id` 状态。
- AI 模块只返回结构化结果，不直接执行数据库操作。
- 告警先可靠落库，再做 WebSocket 推送。
- WebSocket 推送失败不回滚已经生成的告警。
- MySQL 只保存抽样检测记录和关键状态变化，不按原始视频帧逐帧写入。

## 4. 三种视频输入方案

### 4.1 统一视频帧契约

无论输入来源是什么，检测管线只接收统一帧对象。建议 `FramePacket` 至少包含：

| 字段 | 含义 |
| --- | --- |
| `frame` | OpenCV BGR 图像 |
| `frame_index` | 当前来源的帧序号 |
| `video_time_ms` | 文件视频时间或实时流相对时间，单位毫秒 |
| `capture_time` | 实际采集时间 |
| `width` / `height` | 原始帧尺寸 |
| `source_type` | `file`、`camera`、`rtsp` |
| `sequence` | 实时场景用于丢弃过期帧的序号 |

`VideoSource` 统一接口建议保留 `open()`、`read()`、`release()`，并增加只读元数据和关闭状态。浏览器摄像头由后端 `CameraVideoSource` 消费前端推送的帧队列，因此需要内部的 `push_frame()`，但检测 Worker 仍只调用统一 `read()`。

### 4.2 本地视频

| 项目 | 方案 |
| --- | --- |
| 输入 | 前端上传 MP4、AVI 等受限格式 |
| 保存 | `uploads/videos/`，使用服务端生成文件名，不信任原始文件名 |
| 读取 | `FileVideoSource` 使用 `cv2.VideoCapture` |
| 顺序 | 文件按顺序处理，允许按 `frame_interval` 抽帧 |
| 播放 | MJPEG 展示标注帧；本地视频需要控制播放节奏，避免处理速度过快导致画面异常加速 |
| 异常 | 文件损坏、无法解码、空视频、分辨率或时长不合法时更新任务为 `failed` 并释放句柄 |
| 元数据 | 保存原始文件名、MIME、大小、时长、宽高、FPS、存储路径和校验值 |

### 4.3 电脑摄像头

设计文档明确采用浏览器授权摄像头，因此不能假设 FastAPI 所在电脑可以直接访问用户浏览器摄像头。

| 项目 | 方案 |
| --- | --- |
| 前端采集 | `navigator.mediaDevices.getUserMedia()`，要求 HTTPS 或 localhost |
| 发送方式 | 通过任务专用 WebSocket 发送 JPEG 或 WebP 二进制帧，附带序号和采集时间 |
| 后端接收 | FastAPI 将帧写入该任务的线程安全有界队列 |
| 统一来源 | 后端 `CameraVideoSource.read()` 从队列取帧 |
| 背压 | 队列满时丢弃最旧帧，实时监控优先处理最新帧，不无限积压内存 |
| 控制 | 前端停止摄像头时停止轨道并关闭 WebSocket；后端停止任务并释放队列 |
| 异常 | 用户拒绝授权、浏览器不支持、断线、帧格式错误和超时都要有明确错误 |

建议首版限制同一任务只允许一个摄像头帧发送连接，避免多个浏览器同时向同一任务写入。

### 4.4 RTSP 网络摄像头

| 项目 | 方案 |
| --- | --- |
| 输入 | 管理员填写 RTSP 地址，连接测试和检测任务都设置超时 |
| 读取 | `RTSPVideoSource` 使用 OpenCV 的 FFmpeg 后端 |
| 传输 | 优先设置 TCP 传输，减少丢包导致的解码不稳定 |
| 重连 | 读取失败后释放旧句柄，按指数退避尝试有限次数重连 |
| 资源 | 停止任务、任务失败和重连前都释放 `VideoCapture` |
| 安全 | RTSP 地址中的用户名和密码必须脱敏，不在 API 响应和日志中明文显示 |
| 测试 | 连接测试只打开流并读取少量帧，不启动完整检测管线 |

RTSP 实际可用性受 FFmpeg、网络、编码格式和摄像头配置影响，必须在目标电脑上用实际设备验证，不能仅用 mock 测试宣告完成。

## 5. YOLO、ByteTrack、ROI 与状态机调用关系

### 5.1 单帧处理顺序

1. `VideoSource.read()` 返回 `FramePacket`。
2. `YoloDetector.detect(frame)` 输出类别、置信度、检测框和可选分割信息。
3. 类别过滤只保留电瓶车等违规目标。
4. `ByteTrackAdapter.update(detections, frame)` 为检测目标分配或更新 `track_id`。
5. `RoiChecker` 计算检测框中心点是否在 ROI 内，以及检测框与 ROI 的交并/覆盖比例。
6. `ViolationStateMachine.update(track_result)` 更新每个 `track_id` 的状态、连续命中次数和丢失次数。
7. 状态机产生 `ViolationEvent` 时，事件服务保存截图和告警记录。
8. `Visualizer` 在画面上绘制检测框、类别、置信度、`track_id` 和 ROI。
9. 标注帧写入 MJPEG 最新帧缓冲，结构化结果按配置频率推送 WebSocket。

### 5.2 模型与跟踪器对象生命周期

- YOLO 模型按进程加载一次，避免每次任务重复加载权重。
- 共享模型推理必须通过锁、信号量或专用推理线程限制并发。
- ByteTrack 跟踪器按检测任务创建，任务停止时释放。
- 跟踪状态不能跨任务混用；同一个数字 `track_id` 在不同任务中不代表同一目标。
- 首版建议默认只允许一个 AI 推理 Worker 运行，其他任务进入 `pending` 或排队状态；后续根据实测硬件再增加并发数。

ByteTrack 集成优先使用 Ultralytics 自带的 ByteTrack 能力，并通过 `ByteTrackAdapter` 隔离具体 API。若底层 API 无法安全地实现“共享 YOLO、每任务独立跟踪器”，可在同一适配器内改用成熟的 ByteTrack 实现库，但不改变上层 AI 接口和技术路线。

### 5.3 违规状态机

```mermaid
stateDiagram-v2
    [*] --> NORMAL
    NORMAL --> DETECTED: 检测到违规目标
    DETECTED --> PENDING: 中心点进入 ROI 或覆盖率达到阈值
    PENDING --> DETECTED: 条件中断但目标仍存在
    PENDING --> ALARM: 连续命中达到阈值
    ALARM --> ALARM: 目标仍在区域内
    ALARM --> RESET: 连续丢失或离开 ROI
    DETECTED --> RESET: 目标连续丢失
    RESET --> NORMAL: 清理本次事件状态
```

状态机规则建议：

- `NORMAL`：没有有效目标。
- `DETECTED`：目标已被检测和跟踪，但还没有满足进入区域条件。
- `PENDING`：中心点位于 ROI，或检测框与 ROI 覆盖比例达到阈值。
- `ALARM`：连续命中次数达到配置值，事件已落库。
- `RESET`：目标离开、连续丢失或跟踪结束；清理后进入下一次可告警状态。
- 连续帧阈值按“实际推理帧”计数，不能按原始视频帧数误算。
- 进入和离开阈值可以不同，以减少边界抖动。
- 目标短暂丢失时应允许少量宽限帧，避免 `track_id` 抖动造成重复告警。
- 每次重置后为该 `track_id` 增加事件序号，告警唯一键使用任务、跟踪 ID 和事件序号组合。

### 5.4 告警去重

去重不能只依赖前端或内存状态，建议同时使用两层保护：

1. 状态机在当前目标处于 `ALARM` 时不再发出事件。
2. 数据库对 `alarm_record.event_key` 建立唯一约束，避免并发或重试产生重复记录。

建议 `event_key` 由 `task_id + track_id + event_seq` 稳定生成，例如保存为字符串并建立唯一索引。文件截图可以先写临时文件，事务成功后再移动到最终路径；如果数据库写入失败，不能静默丢失，应记录错误并进入可控重试或任务异常流程。

## 6. 数据库设计审查

### 6.1 总体评价

现有 6 张核心表覆盖了用户、视频源、任务、检测、告警和处理记录，方向正确。主要问题不是表数量不足，而是少数关键关系、约束和历史快照缺失。

### 6.2 主要问题与建议

| 优先级 | 位置 | 问题 | 建议 |
| --- | --- | --- | --- |
| P1 | 5.1-5.7 与 6.6 | 文档有设备管理 API，但没有 `device` 表 | 新增 `device` 表；`video_source.device_id` 可为空，兼容本地文件和浏览器摄像头 |
| P1 | 5.3 | `source_url` 同时表示文件路径、摄像头标识和 RTSP 地址，含义混杂 | 拆分 `storage_path`、`source_uri`、`connection_config` 或明确的连接字段；RTSP 凭据脱敏 |
| P1 | 5.4 | 任务未保存置信度、IoU、抽帧间隔、连续帧阈值和 ROI 快照 | 增加 `config_snapshot JSON`，任务启动时固定配置，保证结果可复现 |
| P1 | 5.5 | 只有 `frame_time`，缺少帧序号、视频时间、ROI 状态和状态机状态 | 增加 `frame_index`、`video_time_ms`、`in_roi`、`violation_state` |
| P1 | 5.6 与 5.8 | 文档要求事件唯一标识，但告警表没有事件唯一键 | 增加 `event_key` 和唯一约束，例如 `UNIQUE(task_id, event_key)` |
| P1 | 6.8 与 7.2 | 前端有系统设置页面，但没有设置表、设置接口或配置来源 | 增加 `system_setting` 表或单行配置表，并提供 `/api/settings` |
| P1 | 6.3 与 7.2 | 历史记录页面需要检测记录，但 API 只有任务详情 | 增加任务检测记录查询接口和分页参数 |
| P1 | 5.2 | 用户表缺少用户名唯一约束、最后登录时间、令牌失效版本等字段 | 增加唯一索引和必要认证字段；退出策略需明确 |
| P2 | 5.3-5.7 | 缺少显式外键、索引、非空和删除策略 | 对任务、视频源、告警、处理人建立外键和索引；历史数据采用保留或软删除 |
| P2 | 5.6 / 5.7 | `alarm_record.status` 与处理记录状态可能不一致 | 告警状态更新和处理日志写入放在同一事务；处理记录只追加不覆盖 |
| P2 | 5.4 | 任务状态没有排队和停止中状态，无法表达 Worker 容量受限 | 使用 `pending/queued/running/stopping/completed/failed/stopped` 等明确状态 |
| P2 | 5.5 | “抽样记录”的抽样规则没有定义 | 明确按时间、帧间隔、状态变化或置信度阈值记录，并保持可配置 |

### 6.3 建议的最终核心表

| 数据表 | 用途 | 关键补充 |
| --- | --- | --- |
| `sys_user` | 系统用户 | 唯一用户名、密码哈希、角色、状态、`token_version`、最后登录时间 |
| `device` | 物理摄像头或 RTSP 设备 | 名称、位置、设备类型、在线状态、最后心跳时间 |
| `video_source` | 可检测的视频输入 | 设备关联、来源类型、存储路径/连接配置、视频元数据、状态、ROI |
| `detection_task` | 一次检测运行 | 任务状态、配置快照、ROI 快照、进度、起止时间、错误信息、创建人 |
| `detection_record` | 抽样检测结果 | 任务、帧序号、视频时间、track_id、类别、置信度、bbox、ROI 状态 |
| `alarm_record` | 一次违规事件 | 事件唯一键、任务、视频源、track_id、类别、置信度、截图、状态、告警时间 |
| `alarm_handle_record` | 告警处理日志 | 告警、处理人、状态变化、备注、处理时间 |
| `system_setting` | 运行参数 | 配置键、JSON 值、说明、更新人、更新时间 |

建议所有业务时间统一以 UTC 存储，前端按 `Asia/Shanghai` 展示；如果决定直接存本地时间，必须在项目内统一并写清楚。

建议对以下字段建立索引：

- `sys_user.username` 唯一索引。
- `video_source.device_id`、`video_source.source_type`、`video_source.status`。
- `detection_task.source_id`、`detection_task.status`、`detection_task.create_time`。
- `detection_record.task_id`、`detection_record.track_id`、`detection_record.frame_index`。
- `alarm_record.task_id`、`alarm_record.source_id`、`alarm_record.alarm_time`、`alarm_record.status`。
- `alarm_record.event_key` 唯一索引。
- `alarm_handle_record.alarm_id`、`alarm_handle_record.handle_time`。

删除策略需要明确：

- 有历史任务或告警的视频源默认不允许物理删除，改为停用或软删除。
- 告警记录和检测记录默认保留。
- 删除源文件前必须由业务层确认是否仍有历史引用。
- 文件路径只能由后端生成和解析，禁止直接用用户输入拼接本地路径。

## 7. API 设计审查

### 7.1 总体评价

现有 API 能覆盖主要页面，但浏览器摄像头、系统设置、检测历史、媒体认证和 WebSocket 消息契约存在明显缺口。建议保留已有路径以减少前端改动，同时补齐必要接口。

### 7.2 需要补充或明确的接口

| 优先级 | 问题 | 建议 |
| --- | --- | --- |
| P1 | 浏览器摄像头没有帧上传入口 | 增加任务专用摄像头 WebSocket，例如 `/ws/camera/{task_id}`，并限制单任务单连接 |
| P1 | 检测结果没有历史查询 API | 增加 `GET /api/detection/tasks/{id}/records`，支持分页和筛选 |
| P1 | 系统设置没有 API | 增加 `GET /api/settings` 和 `PUT /api/settings` |
| P1 | MJPEG 和告警截图没有认证方案 | MJPEG 使用短期一次性 stream ticket；告警图片用带 Bearer Token 的 Blob 请求或短期签名 URL |
| P1 | WebSocket 没有认证、消息版本和统一错误结构 | 连接后先发送认证消息；定义 `type/version/task_id/timestamp/data`；明确心跳和重连 |
| P2 | 退出接口无法撤销无状态 JWT | 采用短有效期 JWT，并通过 `token_version` 或黑名单式失效实现服务端退出；若不实现撤销，接口命名和文档必须说明只清理客户端令牌 |
| P2 | 任务只有启动、停止和查询，没有归档或删除 | 增加任务归档/删除受限接口；运行中的任务必须先停止 |
| P2 | 视频上传没有限制和错误码定义 | 限制扩展名、MIME、文件大小和时长；返回明确的 4xx 错误 |
| P2 | RTSP 连接测试没有超时和脱敏规范 | 测试接口必须有连接/读取超时，响应中不得出现明文密码 |
| P2 | 任务状态可能按任务查询，但没有列表统一分页 | 所有列表接口统一 `page/page_size`、筛选和排序参数 |
| P2 | 设备 API 与视频源 API 边界不清 | 设备描述物理硬件，视频源描述可消费的流或文件；二者通过 `device_id` 关联 |

### 7.3 建议的最小 API 分组

| 分组 | 必要接口 |
| --- | --- |
| 认证 | 登录、当前用户、退出 |
| 设备 | 设备增删改查、在线上状态查询 |
| 视频源 | 上传、列表、详情、修改、删除/停用、连接测试 |
| ROI | 查询、保存、重置 |
| 检测任务 | 创建/启动、停止、状态、任务列表、任务详情、检测记录、归档 |
| 实时画面 | MJPEG 流、短期 stream ticket |
| 摄像头 | 摄像头任务帧 WebSocket、停止会话 |
| 告警 | 列表、详情、状态修改、截图、处理记录 |
| 统计 | 概览、趋势、设备排行、状态分布 |
| 设置 | 读取和更新默认检测参数 |
| WebSocket | 任务状态、检测结果、告警、错误消息 |

所有普通 JSON API 继续使用设计文档中的统一响应结构：

```json
{
  "code": 200,
  "message": "success",
  "data": {}
}
```

分页数据建议在 `data` 中统一放入 `items`、`total`、`page`、`page_size`，错误响应应包含稳定的业务错误码，不能只返回自然语言消息。

### 7.4 WebSocket 消息建议

建议至少定义以下消息类型：

- `task_status`：任务排队、运行、停止、完成或失败。
- `detection_result`：抽帧后的检测结果，包含帧序号、bbox、类别、置信度和 track_id。
- `alarm`：已落库的告警事件，包含告警 ID、事件键和截图访问方式。
- `error`：任务输入、模型、视频源或后端异常。
- `heartbeat`：可选，用于保持连接和判断超时。

检测结果推送频率应与 AI 推理频率或单独配置的推送频率一致，不能默认把每一帧结果都作为高频 WebSocket 消息发送。

## 8. 前端、后端、AI 与数据库的协作边界

| 场景 | 前端动作 | 后端动作 | AI 动作 | 数据库/文件动作 |
| --- | --- | --- | --- | --- |
| 上传视频 | Multipart 上传并展示进度 | 校验、保存、创建视频源 | 无 | 文件写入视频目录，保存元数据 |
| 启动本地检测 | 调用启动任务 API | 校验 ROI/参数，创建任务和 Worker | Worker 加载源并逐帧处理 | 任务写库，告警和抽样记录写库 |
| 浏览器摄像头 | 采集帧并通过 WebSocket 发送 | 接收帧写入任务队列 | 从队列读取并执行同一 AI 管线 | 默认不保存原始视频，只在告警时保存截图 |
| RTSP 检测 | 保存地址并启动任务 | 连接 RTSP、启动 Worker | 执行检测、跟踪和违规判断 | 保存任务、告警和抽样记录 |
| 实时监控 | 展示 MJPEG 和告警消息 | 提供流、推送状态和告警 | 持续输出标注帧 | 不以视频帧为粒度写数据库 |
| 告警处理 | 修改状态、填写备注 | 事务更新告警并追加处理日志 | 无 | 告警状态和处理记录写库 |
| 历史查询 | 按条件查询分页列表 | 权限、过滤、分页和详情 | 无 | 查询 MySQL，受保护地读取文件 |

## 9. 分阶段开发计划

### 9.1 阶段映射

根目录 `AGENTS.md` 要求按八阶段推进，设计文档采用六阶段表达。本计划以八阶段为准，映射如下：

| `AGENTS.md` 阶段 | 设计文档对应内容 | 阶段产物 |
| --- | --- | --- |
| 第一阶段：项目初始化与环境搭建 | 技术选型、目录设计、基础配置 | 可启动的前后端骨架和环境检查 |
| 第二阶段：YOLO 视频检测 | 目标检测基础 | 本地视频检测程序和真实模型报告 |
| 第三阶段：ByteTrack 与 ROI 违规判断 | 跟踪与违规判断 | 可判断进入行为并生成事件的 AI 管线 |
| 第四阶段：FastAPI 与 MySQL | 数据库、认证和管理 API | 可运行的业务后端和数据库 |
| 第五阶段：上传、任务、MJPEG、WebSocket | 本地视频完整流程和后台任务 | 本地视频检测闭环 |
| 第六阶段：Vue 管理平台 | 前端页面规划 | 可操作的管理界面 |
| 第七阶段：电脑摄像头与 RTSP | 多视频源扩展 | 三种视频输入 |
| 第八阶段：测试、性能与问题修复 | 测试方案和最终方案 | 可演示、可测试、可答辩的版本 |

每个阶段结束后必须提交阶段报告，包含修改文件、运行命令、测试结果、未完成项和风险；收到确认前不进入下一阶段。

### 9.2 第一阶段：项目初始化与环境搭建

#### 目标

建立前后端基础工程、配置、日志、测试和健康检查，确认 Python、Node、MySQL、OpenCV 和模型运行环境可用，不实现检测业务。

#### 需要创建的文件

```text
README.md
.gitignore
.env.example
backend/
  requirements.txt
  pytest.ini
  app/
    __init__.py
    main.py
    api/
      __init__.py
      router.py
      health.py
    core/
      __init__.py
      config.py
      logging.py
      exceptions.py
  tests/
    conftest.py
    test_health.py
frontend/
  package.json
  vite.config.js
  index.html
  src/
    main.js
    App.vue
    router/
      index.js
    api/
      client.js
    assets/
uploads/
  videos/.gitkeep
  alarms/.gitkeep
weights/.gitkeep
```

#### 实现内容

- 固定 Python 3.11、FastAPI、Vue 3、Vite 和 Element Plus 的基础工程。
- 环境变量只保存配置引用，真实密码、JWT 密钥和 RTSP 凭据不提交仓库。
- 增加 `/api/health` 健康检查。
- 建立统一日志格式、异常基类和 CORS 配置。
- 增加后端启动命令、前端启动命令和 MySQL 连接检查脚本。
- 建立测试目录和基础测试。
- 在 README 记录目标运行环境、依赖安装和启动方式。

#### 验收标准

- 后端可在干净环境启动，健康检查返回统一结构。
- 前端开发服务器可启动并显示基础应用壳。
- 后端基础测试通过。
- `.env.example` 不含真实密钥。
- 能验证 Python 3.11、MySQL 8.0、OpenCV 和 YOLO 运行依赖是否满足。
- README 中所有启动命令均实际执行过一次。
- 未实现的功能不放入页面并标记为已完成。

### 9.3 第二阶段：YOLO 视频检测

#### 目标

完成“本地视频读取 -> YOLO 推理 -> 标注结果输出”的最小闭环，并验证模型是否真的包含或能够识别电瓶车类别。

#### 需要创建的文件

```text
backend/app/ai/
  __init__.py
  types.py
  detector.py
  visualizer.py
backend/app/video/
  __init__.py
  types.py
  base.py
  file_source.py
backend/scripts/detect_video.py
backend/tests/unit/
  test_detector_adapter.py
  test_file_source.py
  test_visualizer.py
docs/model-and-dataset.md
```

#### 实现内容

- 定义统一的检测结果和帧对象。
- 实现 YOLO 模型适配器，加载一次模型并返回标准化结果。
- 实现本地视频源读取、帧序号、FPS 和基础元数据。
- 实现检测框、类别和置信度绘制。
- 实现命令行检测脚本，输出标注视频或每帧结果。
- 在文档中记录模型来源、类别列表、输入尺寸、置信度、IoU 和真实权重路径。
- 检查通用模型是否真的有电瓶车类别；如果没有，记录数据集准备、标注和训练/微调计划。

#### 验收标准

- 使用真实视频和真实模型权重可完成检测并输出结果。
- 输出结果中的类别来自实际模型类别表，不能把 `bicycle` 自动冒充成 `electric_bike`。
- 模型只加载一次，脚本退出时释放视频资源。
- 视频损坏或路径不存在时返回明确错误。
- 记录实际 FPS、单帧推理时间、设备信息和模型版本。
- 没有可用电瓶车权重或数据集时，本阶段不能宣称“电瓶车检测已完成”，只能报告阻塞项。

### 9.4 第三阶段：ByteTrack 目标跟踪与 ROI 违规判断

#### 目标

在本地视频检测管线上加入 ByteTrack、ROI、连续帧确认和违规状态机，输出可验证的违规事件，不接入数据库。

#### 需要创建的文件

```text
backend/app/ai/
  tracker.py
  roi.py
  violation.py
  events.py
backend/scripts/run_pipeline.py
backend/tests/unit/
  test_roi_geometry.py
  test_violation_state_machine.py
  test_event_deduplication.py
backend/tests/fixtures/
docs/violation-rule.md
```

#### 实现内容

- 实现 ByteTrack 适配器和每任务独立跟踪状态。
- 实现归一化多边形 ROI 的加载、校验和坐标转换。
- 实现中心点判断和检测框/ROI 覆盖率计算。
- 实现 `NORMAL -> DETECTED -> PENDING -> ALARM -> RESET` 状态机。
- 实现连续命中、短暂丢失宽限、离开重置和事件序号。
- 生成可测试的违规事件结构，包含任务、track_id、事件键、bbox、置信度和时间。
- 记录阈值和状态转换，便于后续写入检测记录。

#### 验收标准

- ROI 坐标非法、点数不足或越界时被拒绝。
- 电瓶车从电梯外经过不产生违规事件。
- 电瓶车连续进入 ROI 达到阈值后只产生一个事件。
- 同一目标持续停留不会重复产生事件。
- 离开区域或跟踪丢失后状态可重置，再次进入可产生新事件。
- 不同任务的跟踪状态互不污染。
- 状态机单元测试覆盖边界、短暂丢失、重置和重复进入场景。
- 使用至少一段真实包含电梯场景的视频核对事件时间点；没有该素材时明确列为遗留问题。

### 9.5 第四阶段：FastAPI 后端与 MySQL 数据库

#### 目标

建立数据库模型、迁移、认证、视频源/设备/ROI/告警/设置/统计等 REST 接口，完成业务层与 AI 层的接口边界。

#### 需要创建或修改的文件

```text
backend/app/
  db/
    __init__.py
    base.py
    session.py
    init_db.py
  models/
    __init__.py
    user.py
    device.py
    video_source.py
    detection_task.py
    detection_record.py
    alarm.py
    alarm_handle.py
    system_setting.py
  schemas/
    __init__.py
    common.py
    auth.py
    device.py
    video_source.py
    detection.py
    alarm.py
    statistics.py
    settings.py
  services/
    auth_service.py
    device_service.py
    video_source_service.py
    alarm_service.py
    statistics_service.py
    settings_service.py
  api/
    deps.py
    auth.py
    devices.py
    videos.py
    alarms.py
    detection.py
    statistics.py
    settings.py
  migrations/
backend/scripts/
  create_admin.py
backend/tests/
  unit/
  integration/
docs/database-design.md
docs/api-design.md
```

#### 实现内容

- 实现 SQLAlchemy 模型和安全数据库会话管理。
- 使用迁移管理表结构，建立唯一约束、外键和索引。
- 实现密码哈希、JWT 登录、当前用户和退出策略。
- 实现设备、视频源、ROI、告警、统计和设置 API。
- 对列表接口增加分页、筛选和排序。
- 建立统一异常、错误码和响应结构。
- 在数据库设计中落实设备表、事件唯一键、任务配置快照和检测记录字段。
- 生成管理员账号的显式脚本，不在代码中硬编码默认密码。

#### 验收标准

- 数据库迁移可以在空 MySQL 8.0 数据库上完整执行和回滚。
- 正确密码可登录，错误密码被拒绝，密码数据库字段不是明文。
- 未认证访问受保护 API 返回 401，权限不足返回 403。
- 设备、视频源、ROI、告警和设置 CRUD 通过集成测试。
- 告警事件唯一键能够阻止重复事件写入。
- 列表分页、筛选和统一错误结构通过测试。
- 本阶段不把视频检测启动接口伪装成已完成；任务启动功能留到第五阶段实现。
- API 文档与实际路由一致。

### 9.6 第五阶段：视频上传、后台任务、MJPEG 和 WebSocket

#### 目标

把第二、三阶段的 AI 管线和第四阶段的后端业务连接起来，完成本地视频从上传到告警展示的完整闭环。

#### 需要创建或修改的文件

```text
backend/app/
  services/file_storage.py
  worker/
    __init__.py
    task_manager.py
    detection_worker.py
    event_bus.py
    stream_buffer.py
  api/
    websocket.py
    video_stream.py
  services/alarm_event_service.py
backend/app/api/videos.py
backend/app/api/detection.py
backend/app/main.py
backend/tests/integration/
  test_video_upload.py
  test_task_lifecycle.py
  test_mjpeg_stream.py
  test_websocket_alarm.py
```

#### 实现内容

- 实现受限视频上传、文件校验、服务端命名和元数据提取。
- 实现任务管理器、有界队列、启动、停止、状态和异常处理。
- 实现后台 Worker 串联视频源、YOLO、ByteTrack、ROI、状态机、截图和告警。
- 实现 MJPEG 最新帧缓冲，避免每次请求重新执行推理。
- 实现任务 WebSocket 状态和告警推送。
- 告警先保存截图和数据库，再推送 WebSocket。
- 实现抽样检测记录写入策略。
- 增加任务结束、失败、停止和资源释放处理。

#### 验收标准

- 上传合法视频后创建视频源，非法扩展名或超限文件被拒绝。
- HTTP 启动/停止接口不会阻塞完整视频处理循环。
- 任务状态能够从排队/运行变为完成、失败或停止。
- 一个任务异常不会导致其他任务或 API 进程崩溃。
- MJPEG 能持续显示标注画面；停止任务后连接可关闭。
- WebSocket 能收到任务状态和已落库告警。
- 同一目标的一次进入行为只产生一条告警。
- 检测记录按抽样策略写入，数据库中没有按每帧写入的检测记录。
- 模型加载次数可通过日志或统计确认，不是每个任务重复加载。
- 使用真实本地视频完成一次从上传到告警查询的端到端演示。

### 9.7 第六阶段：Vue 3 前端管理平台

#### 目标

基于已经稳定的后端 API，完成登录、仪表盘、实时监控、视频源、设备、告警、历史记录、ROI 配置和系统设置页面。

#### 需要创建或修改的文件

```text
frontend/src/
  layouts/
    AdminLayout.vue
  views/
    LoginView.vue
    DashboardView.vue
    MonitoringView.vue
    VideoSourcesView.vue
    DevicesView.vue
    AlarmsView.vue
    HistoryView.vue
    RoiConfigView.vue
    SettingsView.vue
  components/
    StatCard.vue
    AlarmTrendChart.vue
    DeviceRankingChart.vue
    MjpegPlayer.vue
    AlarmDrawer.vue
    RoiCanvas.vue
    StatusTag.vue
  api/
    auth.js
    devices.js
    videos.js
    detection.js
    alarms.js
    statistics.js
    settings.js
    websocket.js
  stores/
    auth.js
    monitoring.js
  router/index.js
  utils/
    format.js
    download.js
  styles/
    index.css
```

#### 实现内容

- 实现后台管理布局、登录页和路由守卫。
- 封装 Axios，统一 token、错误处理和分页参数。
- 实现视频源上传、设备管理、ROI Canvas 多边形绘制和设置表单。
- 实现实时监控页：视频源选择、任务启停、MJPEG 展示、目标信息、告警侧栏。
- 实现告警列表、详情、截图、处理状态和备注。
- 实现历史任务和检测记录查询。
- 实现 ECharts 仪表盘和状态统计。
- 做好断线提示、无数据、加载中、错误和权限不足状态。
- 页面不展示未实现能力，不把静态图或假数据当作实时结果。

#### 验收标准

- 未登录访问受保护页面会跳转登录页。
- 登录、退出、token 失效和重新登录流程可用。
- 视频上传、视频源 CRUD、设备 CRUD、ROI 保存和设置修改可用。
- 实时监控能够启动任务并显示 MJPEG 画面，告警消息出现后列表能刷新。
- 告警状态修改后列表、详情和处理记录一致。
- 历史记录可以按任务、时间和状态筛选并分页。
- 仪表盘数字来自后端真实查询，不硬编码。
- `npm run build` 通过，浏览器控制台没有未处理异常。
- 在常见桌面分辨率和窄屏下不出现文字遮挡、按钮溢出或表格不可操作。

### 9.8 第七阶段：电脑摄像头与 RTSP 接入

#### 目标

在不改动本地视频检测主流程的前提下，增加浏览器电脑摄像头和 RTSP 两种视频源，并验证统一 `VideoSource` 抽象。

#### 需要创建或修改的文件

```text
backend/app/video/
  camera_source.py
  rtsp_source.py
  factory.py
backend/app/api/
  camera_session.py
  camera_ws.py
backend/app/schemas/
  camera.py
backend/tests/unit/
  test_camera_frame_queue.py
  test_rtsp_source.py
frontend/src/components/
  CameraCapture.vue
frontend/src/api/
  camera.js
docs/video-source-guide.md
```

#### 实现内容

- 实现浏览器摄像头 WebSocket 帧接收、序号校验和有界队列。
- 实现 `CameraVideoSource` 作为前端帧队列的统一读取端。
- 实现在前端停止摄像头、关闭轨道和终止任务。
- 实现 RTSP 连接、超时、读取、释放、断线重连和状态回写。
- 实现视频源工厂，根据 `source_type` 创建对应实现。
- 对 RTSP 凭据和日志做脱敏。
- 在 README 记录 HTTPS、摄像头权限、RTSP 编码和浏览器兼容要求。

#### 验收标准

- 在 `localhost` 或 HTTPS 下能授权浏览器摄像头并启动任务。
- 用户拒绝授权、摄像头被占用、断线和停止时都有可见错误或状态。
- 后端帧队列有上限，帧积压时不会无限占用内存。
- 同一摄像头任务不允许被多个浏览器发送连接污染。
- 使用实际 RTSP 设备或可用的本地 RTSP 测试源完成连接、读取和停止验证。
- RTSP 断开后按策略重连，停止任务后视频句柄释放。
- 连接测试响应和日志不包含明文密码。
- 本地视频、电脑摄像头、RTSP 三种来源使用同一 AI 管线和同一告警模型。

### 9.9 第八阶段：系统测试、性能测试和问题修复

#### 目标

完成完整功能验证、模型效果验证、违规判断验证、性能测量、稳定性修复和答辩交付文档。

#### 需要创建或修改的文件

```text
backend/tests/
  integration/
  e2e/
frontend/tests/
docs/
  test-report.md
  model-evaluation.md
  performance-report.md
  user-manual.md
backend/scripts/
  benchmark_pipeline.py
README.md
```

#### 实现内容

- 执行功能测试、接口测试、数据库测试和前端构建测试。
- 在独立测试集上记录 Precision、Recall、mAP50、mAP50-95。
- 使用实际视频记录违规判断的准确率、误报率、漏报率和告警延迟。
- 测量单路本地视频、单路摄像头、单路 RTSP 和多任务场景的 FPS、推理耗时、CPU、内存和视频延迟。
- 对关键缺陷做最小范围修复，并保留回归测试。
- 完成用户操作说明、部署说明和答辩演示脚本。
- 清理临时调试脚本、假数据、临时截图和不可复现配置。

#### 验收标准

- 核心功能测试全部通过，未通过项有明确原因和影响范围。
- 模型评估使用真实权重和真实测试集，报告记录数据集版本和评估命令。
- 违规判断测试覆盖室外经过、进入、边界移动、持续停留、离开和再次进入。
- 性能报告记录测试硬件、输入规格、模型版本、并发数和测量方法。
- 不编造 FPS、准确率或测试结果；未测项目标记为未测。
- 前端生产构建通过，后端测试通过。
- README 能指导新环境启动和演示。
- 最终演示可从登录开始完成上传、检测、告警、处理和统计查询闭环。

## 10. 测试与验收策略

### 10.1 分层测试

| 测试层 | 重点 | 是否依赖真实模型 |
| --- | --- | --- |
| 单元测试 | ROI 几何、状态机、事件去重、配置解析、文件校验 | 否，可使用固定结果替身 |
| 组件测试 | YOLO 适配器输出、ByteTrack 适配器输出、帧源接口 | 视测试内容而定 |
| 集成测试 | MySQL、API、认证、任务生命周期、告警事务 | 检测器可用替身 |
| 端到端测试 | 真实模型、真实视频、MJPEG、WebSocket、前端流程 | 是 |
| 性能测试 | FPS、推理耗时、延迟、资源占用 | 是 |

### 10.2 阶段验收的统一定义

每个阶段只有同时满足以下条件才算完成：

1. 计划内文件已创建，职责边界清楚。
2. 计划内功能可运行，未完成功能没有被页面或 API 伪装成已完成。
3. 对应单元或集成测试通过。
4. 至少执行一次真实场景验证；无法执行的场景明确列为遗留问题。
5. 阶段报告列出修改文件、运行命令、测试结果、遗留问题和下一阶段前置条件。
6. 用户确认后才进入下一阶段。

## 11. 关键风险与建议默认决策

| 风险或决策 | 影响 | 建议 |
| --- | --- | --- |
| 通用 YOLO 权重未必包含电瓶车类别 | 第二阶段无法真实完成目标检测 | 先核对模型类别；缺失时准备电瓶车数据集并训练/微调，不能伪造类别映射 |
| 浏览器摄像头不支持安全上下文 | 摄像头无法授权 | 开发使用 localhost，部署使用 HTTPS 或受信任证书 |
| OpenCV/FFmpeg 对 RTSP 支持不一致 | RTSP 连接失败或延迟高 | 固定依赖版本，记录编码和传输方式，提供连接测试和重连日志 |
| 多任务共享 YOLO 的线程安全 | 推理结果错乱或崩溃 | 首版单推理 Worker/全局推理锁，多任务串行或排队，按实测再提高并发 |
| 前端收到高频检测结果 | 消息积压和页面卡顿 | WebSocket 检测结果按独立频率节流，MJPEG 只保留最新帧 |
| 告警截图和 DB 写入不一致 | 出现无截图告警或孤立文件 | 临时文件 + 事务 + 清理任务；失败进入可观测重试 |
| MJPEG 和 WebSocket 的认证 | 媒体地址泄露或未授权访问 | 使用短期 stream ticket 和 WebSocket 首消息认证，所有媒体访问受权限控制 |
| 设备与视频源概念混淆 | 前端表单和统计口径不一致 | 设备表示物理硬件，视频源表示可被任务消费的文件/流；允许 `device_id` 为空 |
| 是否新增设备表和系统设置表 | 与设计文档原表数量不同 | 这是对已存在 API/页面缺口的补齐，不改变技术栈；在第四阶段前确认 |
| JWT 退出是否要求服务端立即失效 | 影响安全性和实现复杂度 | 首版使用短有效期 JWT + `token_version`，避免引入 Redis |

建议默认采用以下决策，等用户确认后再进入对应编码阶段：

- 保留八阶段开发顺序。
- 采用浏览器摄像头方案，浏览器通过任务 WebSocket 发送帧。
- 数据库增加 `device`、`system_setting`，并补齐事件唯一键、任务配置快照和检测记录字段。
- 首版单 AI Worker，其他任务排队，不宣称无限并发。
- 所有告警先落库再推送，WebSocket 失败不回滚告警。
- 模型和资料以真实权重、真实数据集和真实测试结果为准。

## 12. 项目完成标准

项目达到以下状态才算完整交付：

- 管理员可以登录系统。
- 可以管理设备、视频源和 ROI。
- 可以上传并检测本地视频。
- 可以在浏览器授权后使用电脑摄像头检测。
- 可以连接并检测 RTSP 视频源。
- YOLO 检测、ByteTrack 跟踪、ROI 判断和连续帧确认形成完整链路。
- 电瓶车进入电梯后自动生成一条告警，持续停留不重复告警，离开后再次进入可生成新告警。
- 告警截图、告警记录、处理状态和处理日志可查询。
- MJPEG 实时画面和 WebSocket 消息可用。
- 前端仪表盘、监控、告警、历史、设备和设置页面可用。
- 有真实测试报告、模型评估、违规判断评估和性能测试结果。
- 未完成的扩展功能在 README 和阶段报告中明确列出，不冒充已完成。

