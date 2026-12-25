# 后端 API 设计

## 1. 基础约定

基础路径：

```text
/api
```

普通 JSON API 使用统一响应：

```json
{
  "code": 200,
  "message": "success",
  "data": {}
}
```

分页数据格式：

```json
{
  "items": [],
  "total": 0,
  "page": 1,
  "page_size": 20
}
```

受保护接口使用：

```text
Authorization: Bearer <access_token>
```

除登录外，所有业务接口都要求有效 JWT。管理员专属写接口会在角色不匹配时返回 403。

## 2. 认证

| 方法 | 路径 | 功能 | 权限 |
| --- | --- | --- | --- |
| POST | `/api/auth/login` | JSON 登录并返回 JWT | 公开 |
| GET | `/api/auth/me` | 当前用户 | 登录用户 |
| POST | `/api/auth/logout` | 递增 token 版本并退出 | 登录用户 |

登录请求：

```json
{
  "username": "admin",
  "password": "your-password"
}
```

## 3. 用户管理

所有用户管理接口都要求管理员权限。普通用户调用时返回 403。

| 方法 | 路径 | 功能 | 权限 |
| --- | --- | --- | --- |
| GET | `/api/users` | 分页查询用户，支持用户名关键字、角色和状态筛选 | 管理员 |
| POST | `/api/users` | 新增管理员或普通用户 | 管理员 |
| PUT | `/api/users/{id}` | 修改用户名、角色或启用状态 | 管理员 |
| POST | `/api/users/{id}/reset-password` | 重置密码 | 管理员 |
| DELETE | `/api/users/{id}` | 删除没有历史引用的账号 | 管理员 |

角色取值为 `admin`（管理员）或 `operator`（普通用户），状态取值为 `1`（启用）或 `0`（禁用）。密码只保存 PBKDF2 哈希，不通过查询接口返回。

账号保护规则：

- 管理员不能禁用、降级或删除当前登录账号。
- 系统至少保留一名启用状态的管理员。
- 禁用账号、修改角色或重置密码会递增 `token_version`，使该账号已有登录令牌立即失效。
- 已被任务、工单或操作日志引用的账号不能硬删除，应改为禁用。
- 用户新增、修改、重置密码和删除都会写入操作审计日志，日志中不保存密码。

## 4. 设备

| 方法 | 路径 | 功能 | 权限 |
| --- | --- | --- | --- |
| POST | `/api/devices` | 新增设备 | 管理员 |
| GET | `/api/devices` | 分页查询设备 | 登录用户 |
| GET | `/api/devices/{id}` | 设备详情 | 登录用户 |
| PUT | `/api/devices/{id}` | 修改设备 | 管理员 |
| DELETE | `/api/devices/{id}` | 删除无关联设备 | 管理员 |

设备列表支持 `status`、`device_type` 和 `elevator_id` 筛选。创建和修改设备时可以设置所属电梯。

### 4.1 电梯管理

| 方法 | 路径 | 功能 | 权限 |
| --- | --- | --- | --- |
| POST | `/api/elevators` | 新增电梯 | 管理员 |
| GET | `/api/elevators` | 分页查询电梯 | 登录用户 |
| GET | `/api/elevators/{id}` | 电梯详情 | 登录用户 |
| PUT | `/api/elevators/{id}` | 修改电梯 | 管理员 |
| DELETE | `/api/elevators/{id}` | 删除无关联设备的电梯 | 管理员 |

电梯列表支持 `status` 和 `keyword` 筛选。`elevator_code` 唯一，存在关联摄像头设备时禁止删除。

## 5. 视频源与 ROI

| 方法 | 路径 | 功能 | 权限 |
| --- | --- | --- | --- |
| POST | `/api/videos` | 创建视频源元数据 | 管理员 |
| GET | `/api/videos` | 分页查询视频源 | 登录用户 |
| GET | `/api/videos/{id}` | 视频源详情 | 登录用户 |
| PUT | `/api/videos/{id}` | 修改视频源 | 管理员 |
| DELETE | `/api/videos/{id}` | 删除无任务视频源 | 管理员 |
| POST | `/api/videos/upload` | 上传本地视频 | 管理员 |
| GET | `/api/videos/{id}/preview` | 获取本地视频预览帧 | 登录用户 |
| GET | `/api/videos/{id}/roi` | 获取 ROI | 登录用户 |
| PUT | `/api/videos/{id}/roi` | 保存 ROI | 管理员 |

上传接口使用 `multipart/form-data`，字段为：

- `file`：MP4、AVI、MOV、MKV 或 WebM 视频。
- `name`：可选视频源名称。

ROI 保存归一化坐标：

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

`door_line` 为可选门线配置，不提供时仍按旧 ROI 兼容规则处理；正式事件评测应同时标定 ROI 与门线。

## 6. 检测历史

| 方法 | 路径 | 功能 | 权限 |
| --- | --- | --- | --- |
| GET | `/api/detection/tasks` | 分页查询检测任务 | 登录用户 |
| GET | `/api/detection/tasks/{id}` | 检测任务详情 | 登录用户 |
| GET | `/api/detection/tasks/{id}/records` | 分页查询抽样检测记录 | 登录用户 |
| POST | `/api/detection/start` | 创建并启动本地视频任务 | 管理员 |
| POST | `/api/detection/{id}/stop` | 请求停止任务 | 管理员 |
| GET | `/api/detection/{id}/status` | 查询任务运行状态 | 登录用户 |
| POST | `/api/detection/{id}/stream-ticket` | 获取短期 MJPEG ticket | 登录用户 |

启动任务要求视频源已配置 ROI，并且模型权重文件真实存在。

事件列表支持 `task_id`、`source_id`、`status`、`direction` 和 `class_name` 筛选。事件状态为 `pending`、`confirmed`、`cancelled`、`closed`。

## 7. 告警

| 方法 | 路径 | 功能 | 权限 |
| --- | --- | --- | --- |
| GET | `/api/alarms` | 分页查询告警 | 登录用户 |
| GET | `/api/alarms/{id}` | 告警详情和处理日志 | 登录用户 |
| PUT | `/api/alarms/{id}/status` | 修改告警状态 | 登录用户 |
| GET | `/api/alarms/{id}/image` | 获取告警截图 | 登录用户 |

告警列表支持 `status`、`source_id`、`start_time` 和 `end_time`。

状态修改请求：

```json
{
  "status": "processed",
  "remark": "已现场核查"
}
```

告警截图只能通过认证接口读取，数据库不暴露静态文件目录。

## 8. 物业工单

| 方法 | 路径 | 功能 | 权限 |
| --- | --- | --- | --- |
| POST | `/api/work-orders` | 新建工单，可关联告警 | 登录用户 |
| GET | `/api/work-orders` | 分页查询工单 | 登录用户 |
| GET | `/api/work-orders/{id}` | 工单详情 | 登录用户 |
| PUT | `/api/work-orders/{id}` | 更新状态、优先级、期限或说明 | 登录用户 |
| DELETE | `/api/work-orders/{id}` | 删除待处理或已取消工单 | 管理员 |

未提供工单编号时由后端自动生成。列表支持 `status`、`priority`、`alarm_id` 和 `assigned_user_id` 筛选。状态进入 `completed` 时自动记录完成时间，重新打开或取消时清空完成时间。

## 9. 系统设置

| 方法 | 路径 | 功能 | 权限 |
| --- | --- | --- | --- |
| GET | `/api/settings` | 读取运行参数 | 登录用户 |
| PUT | `/api/settings` | 修改运行参数 | 管理员 |

## 10. 统计

| 方法 | 路径 | 功能 |
| --- | --- | --- |
| GET | `/api/statistics/overview` | 今日、本周、本月和总告警等概览 |
| GET | `/api/statistics/alarm-trend` | 告警趋势 |
| GET | `/api/statistics/device-ranking` | 设备告警排行 |
| GET | `/api/statistics/alarm-status` | 告警处理状态分布 |

## 11. 尚未实现

- 电脑摄像头接入。
- RTSP 连接测试和后台读取。
- 人脸打码和原始视频保留期限策略。
- 本地电梯语音设备接入。

以上接口不会用占位数据或虚假成功响应代替。

## 12. 实时接口

| 类型 | 路径 | 功能 |
| --- | --- | --- |
| MJPEG | `/api/video/stream/{task_id}?ticket=...` | 检测后实时画面 |
| WebSocket | `/ws/detection/{task_id}` | 任务状态、检测结果和告警 |

MJPEG 使用短期 ticket，WebSocket 使用首条 JSON 消息认证。详见 `docs/realtime-protocol.md`。


