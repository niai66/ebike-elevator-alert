# 电瓶车候选目标模型与数据集说明

## 1. 数据集基本情况

数据集目录：

```text
docs/data
```

数据来源为 Roboflow 导出的电梯场景 YOLO 数据集，许可证为 CC BY 4.0。

| 数据集分区 | 图片数 | 标签数 | 标注框数 | 占图片总量 |
| --- | ---: | ---: | ---: | ---: |
| train | 5,291 | 5,291 | 10,806 | 74.4% |
| valid | 1,168 | 1,168 | 2,460 | 16.4% |
| test | 652 | 652 | 1,328 | 9.2% |
| 合计 | 7,111 | 7,111 | 14,594 | 100% |

类别分布：

| 类别编号 | 类别名 | 标注框数 | 说明 |
| ---: | --- | ---: | --- |
| 0 | bicycle | 489 | 自行车类标注 |
| 1 | motorcycle | 5,881 | 摩托车/两轮车类标注 |
| 2 | person | 8,224 | 电梯内人员 |

数据集图片和标签一一对应，标注行均为合法的 5 列 YOLO 格式，未发现类别编号、宽高或中心点越界。

## 2. 重要类别限制

数据集的真实类别中没有 `electric_bike`。仅根据当前标签无法区分：

- 普通自行车和电瓶车。
- 摩托车和符合项目场景的电瓶车。
- 推行电瓶车的人和普通乘客。

因此不能把模型输出直接宣称为“已经准确识别电瓶车”。本项目采用以下表述边界：

1. 模型输出保留真实类别 `bicycle`、`motorcycle`、`person`。
2. 后续业务规则可以把 `bicycle` 和 `motorcycle` 作为“电瓶车候选两轮车”，但不能据此声称完成了普通自行车与电瓶车的细分类。
3. 论文和答辩需要说明数据集来源、类别定义、场景限制和误报风险。
4. 如果学校或导师要求严格识别电瓶车，需要补充“普通自行车、电瓶车、摩托车”细分数据集并重新训练。

## 3. 训练配置

推荐环境：

- Python 3.12。
- PyTorch `2.14.1+cu126`。
- Torchvision `0.29.1+cu126`。
- Ultralytics `8.4.212`。
- OpenCV `5.0.0.93`。
- NumPy `2.5.4`。
- NVIDIA RTX 4050 Laptop GPU 或更高显存。

安装顺序：

```powershell
conda activate bysj_xct
cd backend
python -m pip install -r requirements-dev.txt
python -m pip install -r requirements-cuda.txt
python -m pip install -r requirements-ml.txt
```

必须先安装 CUDA 版 PyTorch，再安装 Ultralytics，避免 Ultralytics 自动安装 CPU 版 PyTorch。

验证 GPU：

```powershell
python -c "import torch; print(torch.__version__); print(torch.cuda.is_available()); print(torch.cuda.get_device_name(0))"
```

如果 `torch.cuda.is_available()` 为 `False`，不要开始长时间训练。先检查 torch 是否为 `+cu126` wheel、NVIDIA 驱动和 CUDA 兼容性。

## 4. 数据集校验

数据配置文件：

```text
backend/configs/elevator_dataset.yaml
```

执行：

```powershell
cd backend
python scripts/check_dataset.py
```

校验内容包括：

- 图片与标签一一配对。
- 标注行是否为 5 列。
- 类别编号是否在 `names` 范围内。
- 中心点、宽高是否在 0 到 1 范围内。
- 每个分区的图片数、标签数、标注框数和类别分布。

校验成功后会输出 JSON 摘要，不修改原始数据集。

## 5. 训练命令

```powershell
cd backend
python scripts/train.py `
  --model yolov8n.pt `
  --epochs 50 `
  --image-size 640 `
  --batch 8 `
  --device 0 `
  --workers 2 `
  --patience 15
```

第一次训练允许 Ultralytics 下载 `yolov8n.pt`。如果目标机器不能联网，需要提前把 `yolov8n.pt` 放到项目根目录，并改用：

```powershell
python scripts/train.py --model weights/yolov8n.pt
```

训练输出：

```text
backend/runs/detect/elevator_yolov8n/
backend/runtime/training-elevator_yolov8n.json
weights/elevator_yolov8n-best.pt
```

其中 `backend/runs`、`backend/runtime` 和 `weights/*.pt` 已被 Git 忽略。

## 6. 测试集评估

训练完成后执行：

```powershell
cd backend
python scripts/evaluate_model.py `
  --weights weights/elevator_yolov8n-best.pt `
  --split test `
  --device 0
```

评估结果写入：

```text
backend/runtime/evaluation-elevator_yolov8n_eval-test.json
```

报告应记录：

- 模型权重和训练轮数。
- 数据集版本和测试集数量。
- Precision、Recall、mAP50、mAP50-95。
- 每类指标和混淆矩阵。
- 运行硬件、CUDA 和 PyTorch 版本。

这些指标只有在实际评估后才能填写，不能预设。

## 7. 本地视频检测

默认模型路径：

```text
weights/elevator_yolov8n-best.pt
```

检测命令：

```powershell
cd backend
python scripts/detect_video.py `
  --video "..\uploads\videos\elevator-demo.mp4" `
  --model weights/elevator_yolov8n-best.pt `
  --device 0 `
  --classes bicycle motorcycle `
  --summary-json "..\backend\runtime\video-detection-summary.json"
```

输出视频默认写入：

```text
uploads/videos/detected_elevator-demo.mp4
```

如果当前没有电梯监控视频，可以用测试集图片生成流程验证视频：

```powershell
python scripts/make_image_sequence_video.py `
  --input "..\docs\data\test\images" `
  --output "..\uploads\videos\dataset-sequence.mp4" `
  --limit 100 `
  --fps 2
```

这种方式只用于验证“视频读取 -> YOLO 推理 -> 标注输出”管线，不代表真实视频时序，也不能作为模型性能测试。

## 8. 当前边界

本阶段只实现 YOLO 检测和本地视频读取。

尚未实现：

- ByteTrack。
- ROI 多边形判断。
- 连续帧违规状态机。
- 告警生成、截图和数据库写入。
- MJPEG、WebSocket 和前端业务页面。

完成真实训练、测试集评估和视频检测后，才能进入第三阶段。

