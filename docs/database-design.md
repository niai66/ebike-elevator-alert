# 数据库设计

## 1. 数据库与迁移

- 数据库：MySQL 8.0。
- ORM：SQLAlchemy 2.x。
- 驱动：PyMySQL。
- 迁移工具：Alembic。
- 字符集：`utf8mb4`。
- 当前迁移头：`0003_business_entities`。

初始化命令：

```powershell
cd backend
python -m alembic upgrade head
```

回滚命令：

```powershell
cd backend
python -m alembic downgrade base
```

## 2. 数据表

| 表名 | 用途 |
| --- | --- |
| `sys_user` | 用户、密码哈希、角色、状态和 token 版本 |
| `elevator` | 电梯编码、名称、楼栋、位置和运行状态 |
| `device` | 摄像头或 RTSP 物理设备 |
| `video_source` | 文件、摄像头或 RTSP 视频源、视频元数据、校验值和 ROI |
| `detection_task` | 检测任务、状态、进度和配置快照 |
| `detection_record` | 抽样检测结果 |
| `detection_event` | 一次候选或确认进入事件的完整生命周期 |
| `alarm_record` | 一次违规告警事件 |
| `alarm_handle_record` | 告警处理日志 |
| `work_order` | 关联告警的物业处置工单 |
| `system_setting` | 置信度、连续帧阈值等运行参数 |

## 3. 业务实体关系

- 一个电梯可以关联多个设备，`device.elevator_id` 允许为空。
- 一个检测事件关联一个任务和一个视频源。
- 一条告警最多关联一个检测事件，`alarm_record.event_id` 允许为空；旧告警在迁移后保持为空，不伪造对应事件。
- 一个告警可以关联零个或多个物业工单，`work_order.alarm_id` 允许为空，以支持独立创建的工单。
- 电梯、设备、视频源、任务、事件、告警和工单构成从物理对象到处置记录的业务链。

```mermaid
erDiagram
    ELEVATOR ||--o{ DEVICE : contains
    DEVICE ||--o{ VIDEO_SOURCE : supplies
    VIDEO_SOURCE ||--o{ DETECTION_TASK : processed_by
    DETECTION_TASK ||--o{ DETECTION_EVENT : produces
    VIDEO_SOURCE ||--o{ DETECTION_EVENT : records
    DETECTION_EVENT ||--o| ALARM_RECORD : triggers
    ALARM_RECORD ||--o{ ALARM_HANDLE_RECORD : handled_by
    ALARM_RECORD ||--o{ WORK_ORDER : creates
    SYS_USER ||--o{ WORK_ORDER : assigned_to
```

## 4. 关键约束

- `sys_user.username` 唯一。
- `elevator.elevator_code` 唯一。
- `alarm_record.event_key` 唯一，防止同一违规事件重复告警。
- `detection_event.event_key` 唯一，防止同一事件重复落库。
- `alarm_record.event_id` 唯一且允许为空，防止同一事件重复生成告警。
- `work_order.work_order_no` 唯一。
- 检测事件状态使用 `pending`、`confirmed`、`cancelled`、`closed` 表示候选、确认、取消和关闭。
- 跨线方向预留 `inbound`、`outbound`、`unknown`，默认 `unknown`；后续门线和跨线方向算法确认后再写入真实方向。
- 视频源关联的设备必须存在；有关联视频源时设备不能删除。
- 电梯存在关联设备时不能删除。
- 检测事件存在关联告警时不能删除。
- 告警存在关联工单时不能删除。
- 有检测任务的视频源不能删除。
- 有历史记录的任务不能物理删除。
- 告警状态变化必须同时写入 `alarm_handle_record`。
- 用户退出时递增 `token_version`，旧 JWT 立即失效。

## 5. 查询索引

- 电梯编码、状态和楼栋。
- 设备状态和设备类型。
- 设备所属电梯。
- 视频源类型、状态和设备 ID。
- 任务视频源、状态和创建时间。
- 检测记录的任务与帧序号、任务与 track_id。
- 事件的任务、视频源、状态、首次出现时间、任务与 track_id。
- 告警任务、视频源、告警时间和状态。
- 告警关联事件 ID。
- 告警处理记录告警 ID 和处理时间。
- 工单编号、告警、状态、优先级、指派人员、创建人和创建时间。

## 6. 时间规则

- 数据库存储 UTC 时间。
- 前端和统计展示时转换为 `Asia/Shanghai`。
- 中国时区固定为 UTC+8，不涉及夏令时。

## 7. 文件与数据库边界

数据库只保存视频、截图和模型的路径或元数据，不保存视频帧大对象。

当前 `video_source.source_uri` 可保存 RTSP 地址。API 输出会对用户名和密码做掩码，但数据库字段目前仍是普通字符串。第七阶段正式接入 RTSP 前，应决定使用独立密钥引用或字段加密，避免长期保存明文凭据。

## 8. 初始化管理员

系统不提供默认账号和默认密码：

```powershell
cd backend
python scripts/create_admin.py --username admin
```

脚本交互式读取密码，不把密码放入命令行历史。已有用户需要重置密码时必须显式添加：

```powershell
python scripts/create_admin.py --username admin --update-password
```

