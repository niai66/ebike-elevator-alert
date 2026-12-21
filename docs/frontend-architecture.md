# Vue 3 前端管理平台

## 1. 设计方向

界面定位为电梯安全监控控制台，重点是快速扫描、任务控制和告警响应，不使用营销式首页。

视觉规则：

- 深色固定导航作为结构骨架。
- 浅灰工作区承载高密度表格和监控画面。
- 青绿色表示可操作和正常状态，安全橙表示违规告警。
- 数据使用等宽字体，标题使用本机 Bahnschrift 和微软雅黑。
- 实时监控页使用电梯门与竖向进度刻度作为识别特征。
- 卡片圆角不超过 8px。

## 2. 路由

| 路径 | 页面 | 说明 |
| --- | --- | --- |
| `/login` | 登录 | 公开页面 |
| `/dashboard` | 仪表盘 | 统计、趋势、排行和最近告警 |
| `/monitoring` | 实时监控 | MJPEG、WebSocket、任务控制 |
| `/video-sources` | 视频源管理 | 上传、筛选、删除和 ROI 入口 |
| `/devices` | 设备管理 | 设备 CRUD |
| `/alarms` | 告警管理 | 告警筛选、截图和处理 |
| `/history` | 历史记录 | 检测任务与抽样记录 |
| `/roi` | ROI 配置 | 视频首帧和 Canvas 多边形 |
| `/settings` | 系统设置 | 任务默认参数 |

所有管理路由都经过 `beforeEach` 守卫。没有 token 时跳转登录页；token 存在但用户信息未加载时先调用 `/api/auth/me`；401 会清理会话。

## 3. 状态管理

Pinia `auth` store 负责：

- 保存 JWT 到 localStorage。
- 登录、获取当前用户和退出。
- 管理员与普通管理人员角色。
- token 失效后清理会话。

页面业务数据保留在页面自身，不放入全局 store，避免刷新页面后留下过期数据。

## 4. API 封装

所有请求通过 `src/api/client.js`：

- 自动附加 `Authorization: Bearer <token>`。
- 统一解包后端 `{ code, message, data }`。
- 遇到 401 自动清理 token 并返回登录页。
- 文件上传、告警截图、视频预览使用 Blob 或上传进度。

## 5. 实时监控

流程：

1. 调用 `/api/detection/start`。
2. 打开 `/ws/detection/{task_id}`。
3. WebSocket 首条消息发送 JWT。
4. 获取 MJPEG ticket 并设置到 `<img>`。
5. 轮询任务状态作为 WebSocket 的降级通道。
6. 根据 `task_status`、`detection_result`、`alarm` 和 `error` 更新界面。

离开监控页时关闭 WebSocket 和轮询，但不会自动停止后台任务。

声音告警使用浏览器 Web Speech API 进行本地中文语音播报，不依赖外部音频文件或云端语音服务。默认播报“电瓶车静止入内，谢谢配合！”，开关状态保存在 localStorage。

- 浏览器要求页面先发生用户交互，启动检测或开启声音时会启用语音能力。
- 只有后端违规状态机确认告警后才开始播放。
- 按 `event_key` 或 `alarm_id` 去重，WebSocket 重连或重复消息不会重复播放。
- 优先选择系统中文语音。告警目标仍在电梯内时，每段播报结束后间隔 1 秒继续播报。
- `detection_result.tracks[].alarm_active` 由后端违规状态机提供；目标退出 ROI 或状态复位后，当前整句播完再停止后续播报。
- 任务停止、页面关闭或 WebSocket 断开时立即停止语音，避免残留播报。
- 声音仅在实时监控页打开期间生效，离开页面后不会在后台播放。

## 6. ROI Canvas

- 后端通过受保护接口返回视频首帧 JPEG。
- 浏览器使用 Canvas 绘制原图、ROI 多边形和顶点。
- 点击坐标按画面尺寸归一化到 0 到 1。
- 保存时发送点数组和最小重叠率。
- 不保存像素坐标，不硬编码电梯区域。

## 7. 视觉组件

| 组件 | 用途 |
| --- | --- |
| `AdminLayout` | 固定导航、顶栏和内容区域 |
| `SidebarNav` | 路由菜单和后端健康状态 |
| `PageHeader` | 页面标题与操作区 |
| `ChartPanel` | ECharts 初始化、更新和响应式 |
| `StatusPill` | 统一业务状态颜色 |
| `PaginationFooter` | 统一分页 |
| `RoiCanvas` | 视频预览与多边形编辑 |

## 8. 当前验证边界

- `npm run build` 已通过。
- 登录页桌面和窄屏截图检查通过。
- 后端依赖尚未安装，因此未执行登录后的真实 API 联调。
- 没有使用假数据填充仪表盘、告警或检测结果。

