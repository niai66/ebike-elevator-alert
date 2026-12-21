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

## 3. 设备

| 方法 | 路径 | 功能 | 权限 |
| --- | --- | --- | --- |
| POST | `/api/devices` | 新增设备 | 管理员 |
| GET | `/api/devices` | 分页查询设备 | 登录用户 |
| GET | `/api/devices/{id}` | 设备详情 | 登录用户 |
| PUT | `/api/devices/{id}` | 修改设备 | 管理员 |
| DELETE | `/api/devices/{id}` | 删除无关联设备 | 管理员 |

设备列表支持 `status` 和 `device_type` 筛选。

## 4. 视频源与 ROI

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
  "min_overlap": 0.15
}
```

## 5. 检测历史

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

## 6. 告警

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

## 7. 系统设置

| 方法 | 路径 | 功能 | 权限 |
| --- | --- | --- | --- |
| GET | `/api/settings` | 读取运行参数 | 登录用户 |
| PUT | `/api/settings` | 修改运行参数 | 管理员 |

## 8. 统计

| 方法 | 路径 | 功能 |
| --- | --- | --- |
| GET | `/api/statistics/overview` | 今日、本周、本月和总告警等概览 |
| GET | `/api/statistics/alarm-trend` | 告警趋势 |
| GET | `/api/statistics/device-ranking` | 设备告警排行 |
| GET | `/api/statistics/alarm-status` | 告警处理状态分布 |

## 9. 尚未实现

- 电脑摄像头接入。
- RTSP 连接测试和后台读取。
- 用户管理 CRUD。
- 前端业务页面。

以上接口不会用占位数据或虚假成功响应代替。

## 10. 实时接口

| 类型 | 路径 | 功能 |
| --- | --- | --- |
| MJPEG | `/api/video/stream/{task_id}?ticket=...` | 检测后实时画面 |
| WebSocket | `/ws/detection/{task_id}` | 任务状态、检测结果和告警 |

MJPEG 使用短期 ticket，WebSocket 使用首条 JSON 消息认证。详见 `docs/realtime-protocol.md`。


