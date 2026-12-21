# 数据库设计

## 1. 数据库与迁移

- 数据库：MySQL 8.0。
- ORM：SQLAlchemy 2.x。
- 驱动：PyMySQL。
- 迁移工具：Alembic。
- 字符集：`utf8mb4`。
- 当前迁移头：`0002_video_checksum`。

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
| `device` | 摄像头或 RTSP 物理设备 |
| `video_source` | 文件、摄像头或 RTSP 视频源、视频元数据、校验值和 ROI |
| `detection_task` | 检测任务、状态、进度和配置快照 |
| `detection_record` | 抽样检测结果 |
| `alarm_record` | 一次违规告警事件 |
| `alarm_handle_record` | 告警处理日志 |
| `system_setting` | 置信度、连续帧阈值等运行参数 |

## 3. 关键约束

- `sys_user.username` 唯一。
- `alarm_record.event_key` 唯一，防止同一违规事件重复告警。
- 视频源关联的设备必须存在；有关联视频源时设备不能删除。
- 有检测任务的视频源不能删除。
- 有历史记录的任务不能物理删除。
- 告警状态变化必须同时写入 `alarm_handle_record`。
- 用户退出时递增 `token_version`，旧 JWT 立即失效。

## 4. 查询索引

- 设备状态和设备类型。
- 视频源类型、状态和设备 ID。
- 任务视频源、状态和创建时间。
- 检测记录的任务与帧序号、任务与 track_id。
- 告警任务、视频源、告警时间和状态。
- 告警处理记录告警 ID 和处理时间。

## 5. 时间规则

- 数据库存储 UTC 时间。
- 前端和统计展示时转换为 `Asia/Shanghai`。
- 中国时区固定为 UTC+8，不涉及夏令时。

## 6. 文件与数据库边界

数据库只保存视频、截图和模型的路径或元数据，不保存视频帧大对象。

当前 `video_source.source_uri` 可保存 RTSP 地址。API 输出会对用户名和密码做掩码，但数据库字段目前仍是普通字符串。第七阶段正式接入 RTSP 前，应决定使用独立密钥引用或字段加密，避免长期保存明文凭据。

## 7. 初始化管理员

系统不提供默认账号和默认密码：

```powershell
cd backend
python scripts/create_admin.py --username admin
```

脚本交互式读取密码，不把密码放入命令行历史。已有用户需要重置密码时必须显式添加：

```powershell
python scripts/create_admin.py --username admin --update-password
```

