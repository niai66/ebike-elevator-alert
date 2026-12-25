# 基于目标检测的电瓶车进入电梯识别与告警系统

本科毕业设计项目。系统目标是完成电瓶车进入电梯的目标检测、目标跟踪、ROI 违规确认、告警、历史查询和可视化管理闭环，而不是单独的 YOLO 演示程序。

当前完成到第六阶段“Vue 3 前端管理平台”的代码与配置。数据库、认证、用户管理、视频上传、后台检测任务、实时通信和管理平台已实现；电脑摄像头和 RTSP 接入尚未实现。

业务表已围绕老师任务书重构：`monitoring_point` 统一电梯、摄像头、视频源和 ROI；`entry_event` 保存两阶段进入状态机；`alarm_record` 支持暂定、生效和撤销；物业工单、离线发送队列与统一操作日志均已接入。独立检测抽样明细表和独立设备/电梯页面已移除。

## 当前环境

| 项目 | 当前配置 |
| --- | --- |
| Conda 环境 | `bysj_xct` |
| Python | 3.12.16 |
| Node.js | 20.19.0 |
| npm | 10.8.2 |
| MySQL | 8.0.43，Windows 服务 `MySQL80` 正在运行 |
| GPU | NVIDIA GeForce RTX 4050 Laptop GPU，6 GB 显存 |

设计文档指定 Python 3.11，当前项目环境实际为 Python 3.12。本项目依赖版本已按 Python 3.12 选择；如果在目标机器上出现 ABI 或 CUDA 兼容问题，建议重建 Python 3.11 环境，而不是修改整体技术栈。

## 目录

```text
backend/       FastAPI 后端
frontend/      Vue 3 + Vite 前端
docs/          设计文档、实施计划和本地数据集
uploads/       视频和告警截图运行时目录
weights/       YOLO 模型权重目录
```

## 后端启动

在项目根目录打开 PowerShell：

```powershell
conda activate bysj_xct
cd backend
python -m pip install -r requirements-dev.txt
Copy-Item ..\.env.example ..\.env
```

先创建 MySQL 数据库，并按实际账号修改根目录 `.env` 中的 `APP_DATABASE_URL`：

```powershell
mysql -u root -p -e "CREATE DATABASE IF NOT EXISTS electric_bike_detection CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;"
python -m alembic upgrade head
python scripts/create_admin.py
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

后端启动阶段会加载 YOLO 权重并执行一次空帧推理，提前完成 CUDA 初始化。首次看到 `Application startup complete` 前可能需要等待数秒至十几秒，属正常现象；此后第一个检测任务会直接复用已预热的模型。使用 `--reload` 时每次后端重载都会重新预热，正式演示可去掉该参数。

健康检查：

```text
http://127.0.0.1:8000/api/health
http://127.0.0.1:8000/docs
```

执行后端测试：

```powershell
cd backend
python -m pytest
```

第四阶段新增依赖：

| 包 | 用途 |
| --- | --- |
| SQLAlchemy | ORM 和数据库会话 |
| PyMySQL | MySQL 驱动 |
| Alembic | 数据库迁移 |
| PyJWT | JWT 访问令牌 |
| python-multipart | 视频上传表单 |

## 机器学习依赖

依赖需要按顺序安装。先安装 CUDA 版 PyTorch，再安装 Ultralytics 和 OpenCV；否则 Ultralytics 可能自动选择 CPU 版 PyTorch。

```powershell
conda activate bysj_xct
cd backend
python -m pip install -r requirements-cuda.txt
python -m pip install -r requirements-ml.txt
```

主要版本：

| 包 | 版本 |
| --- | --- |
| torch | `2.14.1+cu126` |
| torchvision | `0.29.1+cu126` |
| ultralytics | `8.4.212` |
| opencv-python | `5.0.0.93` |
| numpy | `2.5.4` |

CUDA 版本需要与 NVIDIA 驱动匹配。当前 RTX 4050 和驱动 566.24 使用 CUDA 12.6 wheel。

## 前端启动

```powershell
conda activate bysj_xct
cd frontend
npm install
npm run dev
```

开发地址：

```text
http://127.0.0.1:5173
```

生产构建：

```powershell
cd frontend
npm run build
```

## 配置说明

复制 `.env.example` 为 `.env` 后填写本地数据库密码、JWT 密钥和模型参数。`.env` 已被 Git 忽略，不能提交真实密码、令牌或 RTSP 凭据。部署前必须替换默认 `APP_JWT_SECRET`。

健康检查不主动访问 MySQL；业务 API 通过 SQLAlchemy 访问数据库。数据库迁移使用 Alembic，管理员必须通过脚本创建，不存在默认密码。

## 数据集

本地数据集位于：

```text
docs/data
```

数据集包含 7,193 张图片和 7,193 个 YOLO 标签，类别为 `bicycle`、`e-bike`、`person`。其中补充视频的 411 帧转换结果归档在 `datasets/`，82 帧均衡样本已加入训练集；数据集已加入 `.gitignore`，不提交到 Git。

项目统一使用 `e-bike` 表示电瓶车候选类别；旧权重中的 `motorcycle` 会在推理时自动映射为 `e-bike`。仍应在论文中说明两轮车类别边界和误报风险。

详细说明见 `docs/model-and-dataset.md`。

## 数据校验、训练与视频检测

```powershell
cd backend

# 校验数据集
python scripts/check_dataset.py

# 训练 YOLOv8n；第一次执行时允许 Ultralytics 下载 yolov8n.pt
python scripts/train.py --model yolov8n.pt --epochs 50 --batch 8 --device 0

# 在测试集评估
python scripts/evaluate_model.py

# 没有现成视频时，可以用数据集图片生成仅用于流程测试的视频
python scripts/make_image_sequence_video.py `
  --input "..\docs\data\test\images" `
  --output "..\uploads\videos\dataset-sequence.mp4" `
  --limit 100 --fps 2

# 检测本地视频
python scripts/detect_video.py `
  --video "..\uploads\videos\dataset-sequence.mp4" `
  --model weights/elevator_yolov8n-best.pt `
  --device 0
```

训练脚本默认把最佳权重复制到项目根目录的 `weights/elevator_yolov8n-best.pt`。

## 第一阶段验收范围

- FastAPI 应用可以启动。
- `/api/health` 返回统一响应结构。
- 请求校验、HTTP 异常和未处理异常使用统一错误结构。
- Vue 应用可以启动和生产构建。
- 前端能够读取后端健康状态。
- 后端基础测试通过。
- 视频、告警和模型目录存在。

## 第二阶段代码范围

- YOLO 数据集格式和标注校验。
- YOLO 模型单例适配器和线程安全推理锁。
- 本地视频统一帧读取。
- 检测框、类别和置信度绘制。
- 训练、评估和视频检测命令。
- 不包含 ByteTrack、ROI 违规判断、数据库或业务 API。

尚未提供模型训练指标和视频实测指标，只有实际运行训练和评估后才能写入报告，不能预填或编造。

## 第三阶段代码范围

- 每任务独立 ByteTrack 跟踪器。
- 归一化多边形 ROI 和重叠率判断。
- `NORMAL -> DETECTED -> PENDING -> ALARM -> RESET` 状态机。
- 连续帧进入确认、持续停留去重、离开和丢失重置。
- 事件唯一键 `event_namespace:track_id:event_seq`。
- YOLO + ByteTrack + ROI + 状态机组合管线。
- 视频处理命令行和带 ROI、track_id 的标注视频输出。
- 不包含数据库、告警 API、WebSocket、MJPEG 或前端业务页面。

完整规则见 `docs/violation-rule.md`。

## 第四阶段代码范围

- 8 张业务表的 SQLAlchemy 模型。
- Alembic 初始迁移和回滚。
- PBKDF2 密码哈希和 JWT 登录、退出。
- 用户状态和 token 版本校验。
- 设备、视频源、ROI、告警、检测任务/记录、系统设置和统计 API。
- 统一分页和统一错误响应。
- 管理员创建脚本。
- 不包含视频上传、检测任务启动、后台 Worker、MJPEG、WebSocket、告警截图访问和前端业务页面。

数据库设计见 `docs/database-design.md`，接口清单见 `docs/api-design.md`。

## 第五阶段代码范围

- 本地视频流式上传、大小限制、格式校验、SHA-256 和 OpenCV 元数据检查。
- 每进程共享 YOLO 实例，每任务独立 ByteTrack、ROI 和违规状态机。
- 线程池后台检测任务、队列容量、停止信号和异常状态回写。
- 抽样检测记录和即时告警落库。
- 告警截图保存和受保护图片接口。
- 最新帧缓冲和 MJPEG 视频流。
- 短期 MJPEG ticket，不在媒体 URL 中暴露 JWT。
- WebSocket 首消息认证，推送任务状态、检测结果、告警和错误。

任务启动前必须同时满足：

- 视频已上传且文件可读。
- 视频源已配置 ROI。
- `weights/elevator_yolov8n-best.pt` 或配置中指定的模型权重真实存在。

当前没有训练好的权重时，任务启动接口会明确返回错误，不会生成模拟检测结果。

实时协议见 `docs/realtime-protocol.md`。

## 第六阶段代码范围

- Vue 3 管理端布局、响应式导航和会话状态。
- JWT 登录、路由守卫、401 自动退出和管理员权限提示。
- 管理员用户管理：账号新增、角色分配、启停、密码重置、删除、筛选分页和操作审计；普通用户使用受限菜单和只读监控。
- 仪表盘统计、告警趋势、设备排行和处理状态图表。
- 实时监控：任务启动/停止、MJPEG、WebSocket 认证、状态轮询和实时告警。
- 视频源分页、筛选、上传进度和删除。
- 设备分页和增删改查。
- 告警列表、详情、截图、处理状态和日志。
- 检测任务历史、任务详情、抽样记录和筛选。
- ROI Canvas 绘制、撤销、清空、首帧预览和保存。
- 系统设置读写。
- 受保护视频首帧预览接口。

前端设计说明见 `docs/frontend-architecture.md`。

