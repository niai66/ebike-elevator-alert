# ByteTrack、门线与进入事件判定

## 1. 处理链路

```text
VideoSource.read()
  -> YOLO 检测
  -> 类别过滤
  -> ByteTrack 更新 track_id
  -> ROI 与门线几何判断
  -> 门外 / 进入中 / 厢内 / 告警 / 离开状态机
  -> 事件生命周期转换
  -> detection_event
  -> confirmed 时生成 alarm_record
```

检测流水线只输出事件状态转换，不直接写数据库或发送告警。业务持久化由 Worker 和服务层完成。

## 2. ByteTrack 集成

实现位于 `backend/app/ai/tracking.py`。

- 每个检测任务创建独立 ByteTrack 实例。
- 不同任务之间不共享 `track_id` 或 Kalman 状态。
- `track_id` 只在一个任务内有意义。
- `person` 可以用于画面显示和遮挡参考，但不触发两轮车事件。

默认跟踪参数需要在真实视频上调整，不能把默认值当作最优值。

## 3. ROI 与门线标定

ROI 和门线均使用归一化坐标：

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

配置规则：

1. `points` 是轿厢 ROI 多边形。
2. `door_line.start` 和 `door_line.end` 是门口边界线。
3. 轿厢内侧由门线相对 ROI 质心的方向自动确定，标定时门线不能穿过 ROI 质心。
4. 目标位置使用检测框底部中心，而不是包含骑行者上半身的大框中心。
5. 底部中心到门线的垂直距离按画面短边归一化，`margin` 是边界迟滞带。
6. 只有参考点位于门线轿厢侧，并且同时落入 ROI 多边形内部，才记为厢内命中。

没有 `door_line` 的旧视频源继续使用原有“检测框中心 + ROI 重叠率”兼容模式；正式事件评测应配置门线。

ROI 掩码按 `(width, height)` 缓存，几何判断不会产生逐帧数据库写入。

## 4. 进入事件状态机

状态定义：

| 状态 | 含义 |
| --- | --- |
| `OUTSIDE` | 目标在门外，或尚未形成活动事件 |
| `ENTERING` | 已观测到门外侧，目标正在门线迟滞带内移动 |
| `INSIDE` | 参考点已到轿厢侧和 ROI 内，正在累计确认帧 |
| `ALARM` | 连续命中达到 `entry_frames`，进入事件已确认 |
| `LEAVING` | 已确认事件连续出现未命中或门外观测 |
| `CLOSED` | 已确认事件结束，或视频正常结束时关闭 |
| `CANCELLED` | 候选事件在确认前退回门外、持续未命中或丢失 |

```mermaid
stateDiagram-v2
    [*] --> OUTSIDE
    OUTSIDE --> ENTERING: 门外目标进入迟滞带
    OUTSIDE --> INSIDE: 跳过迟滞带的快速进入
    ENTERING --> INSIDE: 到达轿厢侧并命中 ROI
    ENTERING --> OUTSIDE: 退回门外
    INSIDE --> ALARM: 连续命中达到 entry_frames
    INSIDE --> CANCELLED: 确认前退回门外/超时/丢失
    ALARM --> LEAVING: 连续未命中或门外观测
    LEAVING --> ALARM: exit_frames 内重新命中
    LEAVING --> CLOSED: 连续离开达到 exit_frames
    ALARM --> CLOSED: 目标丢失达到 lost_grace_frames
    CANCELLED --> OUTSIDE: 下一帧清理
    CLOSED --> OUTSIDE: 下一帧清理
```

默认帧参数：

| 参数 | 默认值 | 说明 |
| --- | ---: | --- |
| `entry_frames` | 5 | 进入后连续命中多少个处理帧才确认 |
| `exit_frames` | 10 | 确认后连续未命中或门外多少帧才关闭 |
| `lost_grace_frames` | 5 | 活动事件在跟踪丢失后保留多少帧 |
| `detect_initial_inside` | 本地视频任务为 `true`，默认规则为 `false` | 文件分析允许首个有效画面已经在轿厢内；持续监控仍要求先观察到门外 |

这里的帧数是经过抽帧后的实际处理帧。

## 5. 事件生命周期与数据库

状态机输出四类转换：

| 转换 | 数据库状态 | 业务含义 |
| --- | --- | --- |
| `started` | `pending` | 首次从门外侧进入轿厢侧；本地视频允许从厢内初始观测开始，写入 `detection_event` |
| `confirmed` | `confirmed` | 达到连续确认帧，更新确认帧和时间，并生成 `alarm_record` |
| `cancelled` | `cancelled` | 确认前退出、持续未命中或丢失，不生成告警 |
| `closed` | `closed` | 已确认事件离开、丢失或视频结束，保留历史不删除 |

事件键格式：

```text
event_namespace:track_id:event_seq
```

- `detection_event.event_key` 唯一，保证同一次事件不重复落库。
- `alarm_record.event_id` 唯一且允许为空，保证一个确认事件最多生成一条告警。
- 告警生成后再退出只追加关闭状态，不删除事件和告警证据。
- 只有事件开始、确认、取消、关闭时写数据库，不逐帧写事件表。

## 6. 去重与冷却

- 同类别的不同 `track_id` 不再互相抑制。
- 两辆两轮车几乎同时进入时，各自形成独立事件和告警。
- `alarm_cooldown_seconds` 仅保留给后续语音播报调度，不参与事件或告警记录去重。
- 同一轨迹的同一 `event_seq` 由状态机和数据库唯一键双重去重。
- 同一轨迹确认并关闭后再次从门外进入，`event_seq` 增加，允许生成新事件。
- ByteTrack 的 `LOST` 显示轨迹不直接创建新事件。
- 同一任务中某类别已经确认过告警后，如果跟踪丢失并分配了新 `track_id`，而新轨迹第一次被看到时已经在轿厢内，则视为同一目标的重新识别，不再新增告警。新轨迹必须先被观察到门外，之后再次进入才生成下一次告警。
- 事件命名空间包含任务 ID。每次点击启动检测都是独立分析任务，同一视频重新分析会记录新的任务、事件和告警。

## 7. 运行与测试

离线运行：

```powershell
cd backend
python scripts/run_pipeline.py `
  --video "..\uploads\videos\elevator-demo.mp4" `
  --model weights/elevator_yolov8n-best.pt `
  --roi configs/roi.example.json `
  --device 0
```

当前单元测试覆盖：

- 门线内外侧、边界迟滞带和底部中心参考点。
- 门外到厢内、确认、离开、再次进入。
- 确认前返回门外取消事件。
- 低置信度目标不创建事件。
- 跟踪丢失后取消或关闭事件。
- 不同 `track_id` 不因类别冷却互相抑制。
- 事件生命周期落库和告警 `event_id` 关联。

真实电梯视频上的事件召回率、误报率和延迟仍需在正式事件级测试集上测量，不能由单元测试代替。
