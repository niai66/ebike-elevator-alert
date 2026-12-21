# ByteTrack、ROI 与违规状态机说明

## 1. 处理链路

每一帧按以下顺序处理：

```text
VideoSource.read()
  -> YOLO 检测
  -> 类别过滤
  -> ByteTrack 更新 track_id
  -> ROI 中心点与重叠率判断
  -> 违规状态机
  -> ViolationEvent
```

DetectionPipeline 只返回结构化结果，不直接写数据库或发送告警。

## 2. ByteTrack 集成

实现位于：

```text
backend/app/ai/tracking.py
```

设计约束：

- 每个检测任务创建独立 ByteTrack 实例。
- 不同任务之间不共享 track_id 或 Kalman 状态。
- YOLO 检测结果转换为项目自己的 `DetectionBatch`，再交给 Ultralytics ByteTrack。
- 跟踪结果转换为项目自己的 `TrackedDetection`，上层不直接依赖 Ultralytics 数据结构。
- `track_id` 只在一个任务内有意义，不能作为全局目标 ID。

默认参数：

| 参数 | 默认值 |
| --- | ---: |
| track_high_thresh | 0.25 |
| track_low_thresh | 0.10 |
| new_track_thresh | 0.25 |
| track_buffer | 30 |
| match_thresh | 0.80 |

这些参数需要在真实视频上调整，不能把默认值当作最优值。

## 3. ROI 判断

ROI 使用归一化多边形坐标，保存格式：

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

判断规则：

1. 将归一化坐标乘以当前帧宽高，得到像素多边形。
2. 计算检测框中心点是否位于多边形内部。
3. 计算检测框面积中落在 ROI 内的比例。
4. 只有中心点在 ROI 内，并且检测框与 ROI 的重叠比例达到 `min_overlap`，当前帧才记为 ROI 命中。

仅靠检测框边缘与 ROI 重叠不会触发告警，避免目标在电梯门口经过或正在离开时被误判为再次进入。

ROI 掩码按 `(width, height)` 缓存，避免每帧重复填充多边形。

示例配置：

```text
backend/configs/roi.example.json
```

## 4. 状态机

状态定义：

| 状态 | 含义 |
| --- | --- |
| NORMAL | 目标尚未进入候选状态 |
| DETECTED | 已检测到目标，但未达到 ROI 命中条件 |
| PENDING | 连续命中 ROI，正在累计帧数 |
| ALARM | 连续帧达到阈值，已产生一次违规事件 |
| RESET | 本次进入事件结束，等待下次进入 |

```mermaid
stateDiagram-v2
    [*] --> NORMAL
    NORMAL --> DETECTED: 检测到两轮车
    DETECTED --> PENDING: ROI 命中
    PENDING --> DETECTED: ROI 命中中断
    PENDING --> ALARM: 连续命中达到 entry_frames
    ALARM --> ALARM: 目标仍在 ROI
    ALARM --> RESET: 连续离开达到 exit_frames
    ALARM --> RESET: 目标丢失达到 lost_grace_frames
    DETECTED --> RESET: 目标丢失达到 lost_grace_frames
    PENDING --> RESET: 目标丢失达到 lost_grace_frames
    RESET --> NORMAL: 下一帧清理
```

默认规则：

| 参数 | 默认值 | 说明 |
| --- | ---: | --- |
| entry_frames | 5 | 连续命中多少个处理帧后告警 |
| exit_frames | 10 | 连续离开多少个处理帧后结束事件 |
| lost_grace_frames | 5 | 跟踪目标连续丢失多少帧后结束事件 |

这里的帧数是经过抽帧后的实际处理帧，不是原始视频总帧数。

## 5. 告警去重

事件键格式：

```text
event_namespace:track_id:event_seq
```

规则：

- 目标进入 `ALARM` 后持续停留，不再产生第二个事件。
- 目标离开或连续丢失后，状态进入 `RESET`。
- 如果该目标曾经产生过告警，`event_seq` 增加 1。
- 同一目标再次进入时，使用新的 `event_seq`，允许生成新事件。
- 后续数据库层必须对事件键建立唯一约束，提供第二层去重保障。
- 同类目标短时间出现新 track ID 时，使用 15 秒事件冷却窗口抑制重复告警。
- ByteTrack 短暂丢失的轨迹仍用于显示，标记为 `LOST`，但不会用于产生新的违规事件。

`person` 会显示跟踪框，但状态机只处理 `bicycle` 和 `motorcycle`，人员不会触发违规告警。

## 6. 运行命令

训练权重准备好后执行：

```powershell
cd backend
python scripts/run_pipeline.py `
  --video "..\uploads\videos\elevator-demo.mp4" `
  --model weights/elevator_yolov8n-best.pt `
  --roi configs/roi.example.json `
  --device 0 `
  --entry-frames 5 `
  --exit-frames 10 `
  --lost-grace-frames 5
```

输出：

```text
uploads/videos/pipeline_elevator-demo.mp4
```

可通过 `--summary-json` 保存处理帧数、FPS、事件列表和 ROI 配置。

## 7. 当前验证边界

已通过单元测试验证：

- ROI 坐标校验、中心点判断和重叠率。
- ByteTrack 输出与项目结构的转换。
- 连续帧告警、持续停留不重复、离开重置和再次进入。
- 检测、跟踪和违规状态机的组合调用。

由于暂未训练模型，尚未执行真实视频端到端验证，也没有违规判断准确率、误报率和漏报率数据。

