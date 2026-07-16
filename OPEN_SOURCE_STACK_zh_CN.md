# 外部视觉 Dota 2 AI 子系统拆分与开源栈选择

目标：不重复造轮子。每个子功能先选成熟开源库或工具，只有在 Dota 2 特有语义无法由现成库覆盖时才写薄适配层。

边界保持不变：只做本地技术测试；只处理屏幕/窗口图像和本机输入；不读取游戏进程内存，不注入，不绕过反作弊，不获取非屏幕可见实时游戏数据。

## 总体架构

```text
Dota 2 Window
  -> Capture
  -> Frame Bus
  -> HUD Perception
  -> World Perception
  -> Tracking
  -> State Fusion
  -> Policy
  -> Action Planner
  -> Input Backend

Observation Recorder
  -> Dataset Export
  -> Annotation Tool
  -> Model Training/Evaluation
  -> Model Registry
```

当前代码只覆盖了 `Capture`、低保真 `HUD Perception`、`Observation Recorder`、极简 `Policy` 和 `Input Backend`。后续必须按上图分层，不再在 `perception.py` 里继续堆所有逻辑。

## 子系统拆分

| 子系统 | 职责 | 当前状态 | 首选开源栈 | 本项目只写什么 |
|---|---|---|---|---|
| 窗口/截图 | 找 Dota 2 窗口、多显示器捕获、帧率控制 | `mss` + Win32 窗口查找 | 短期 `mss`，性能阶段 `DXcam`/`windows-capture` | Dota 2 窗口选择、ROI 裁剪、帧时间戳 |
| HUD 布局 | 识别血蓝条、技能栏、物品栏、小地图位置 | 颜色条启发式 | OpenCV + 模板匹配，后续轻量检测器 | 固定 Dota HUD 先验、置信度输出 |
| HUD OCR | 读等级、血量/蓝量数字、冷却数字、物品数量 | OCR 协议 + PaddleOCR/RapidOCR/Tesseract adapter stubs | `PaddleOCR` 或 `RapidOCR` | ROI 预处理、数字后处理、置信度 |
| 主视野检测 | 英雄、小兵、防御塔、血条、鼠标目标 | `Detector` 抽象 + mock + adapter stubs | `RF-DETR`/`MMDetection`/`YOLOX` | Dota 类别体系、训练数据导出、推理适配 |
| 分割/标注辅助 | 单位 mask、UI 区域、复杂血条 | 未实现 | `SAM 2` 辅助标注 | 把截图样本转成 SAM/CVAT 可用格式 |
| 多目标跟踪 | 跨帧 ID、速度、遮挡恢复 | `Tracker` 抽象 + simple tracker | `ByteTrack`/`Norfair`/Roboflow Trackers | 跟踪状态到 Dota 语义状态的转换 |
| 小地图理解 | 可见点、兵线方向、危险区域 | 未实现 | OpenCV + 检测器；先不做全局推理 | 小地图坐标映射和低置信度事件 |
| 状态融合 | 合并 HUD、主视野、小地图、计时 | `GameState` 初版 | Pydantic/dataclass 模型 | Dota-aware 状态 schema 和置信度门槛 |
| 策略决策 | 将观测转为意图，不假设游戏 API | `policy_rules.py` 规则层 + `Strategy` 编排 | `py_trees` 行为树，规则函数；RL 仅离线研究 | Lua bot desire 降级迁移、动作原因 |
| 动作规划 | 把意图转成键鼠/HID 序列 | 占位 | 自写薄层 + 可审计动作队列 | 冷却、节流、取消、失败反馈 |
| 输入后端 | dry-run、SendInput、硬件 HID | 已有占位 | Win32 `SendInput`、串口 HID/Arduino | 后端接口、安全门、速率限制 |
| 数据闭环 | 录制、标注、训练、评估、回归测试 | 观测录制、CVAT 图片导出、detection manifest | `CVAT` + `supervision` + `pytest` | 导出格式、样本索引、离线评估脚本 |
| 配置/实验 | 配置组合、运行记录、日志 | JSON 文件 | Pydantic Settings，后续 Hydra | 类型校验、默认配置、实验目录 |
| 事件总线 | 分离采集、感知、状态、策略、记录 | 未实现 | 进程内 `asyncio`，扩展阶段 `NATS JetStream`/`Redis Streams` | topic schema、消息版本、回放 |
| 离线评估 | 回放 observations，统计识别/策略质量 | 未实现 | `Polars`/`DuckDB` + `Rerun` + `MLflow` | 指标定义、固定样本回归 |

## 开源库候选与取舍

### 1. 窗口/截图

首选顺序：

1. `mss`：跨平台、依赖少，适合当前原型。
2. `DXcam`：Windows Desktop Duplication API，高 FPS、低延迟，适合实时推理阶段。
3. `windows-capture`：Windows Graphics Capture 路线，适合后续验证窗口捕获稳定性。

取舍：当前保留 `mss`，因为它简单、已跑通。等 HUD 和数据闭环稳定后，再把 `ScreenCapture` 抽象成 `MssCapture`/`DxcamCapture` 两个后端。

### 2. 检测/分割

首选顺序：

1. `MMDetection`：Apache-2.0，模型和训练评估体系完整，适合长期基线。
2. `RF-DETR`：现代检测器，适合小目标和复杂画面候选验证，但生态较新。
3. `YOLOX`：Apache-2.0，轻量实时 demo 友好。
4. `Ultralytics YOLO`：上手快，但 AGPL-3.0/商业许可需要单独评估，不作为默认依赖。

分割/标注辅助优先 `SAM 2`，用途限定为离线/半自动标注，不直接替代 Dota 类别检测器。

### 3. 跟踪

首选顺序：

1. `ByteTrack`：检测框级多目标跟踪，适合英雄/小兵/血条候选跨帧。
2. `Norfair`：轻量、可自定义距离函数，适合先接入原型。
3. Roboflow Trackers / `supervision`：适合可视化、数据格式转换和 pipeline 胶水。

### 4. OCR

首选顺序：

1. `PaddleOCR`：中文/英文/UI 文本能力强，适合等级、数字、冷却。
2. `RapidOCR`：更轻量，ONNXRuntime 友好，适合实时阶段。
3. `Tesseract`：只作为固定高对比数字的备用方案。

注意：OCR 必须按固定 ROI 先裁剪再识别，不能对整屏 OCR。

### 5. 标注与数据管理

首选组合：

1. `CVAT`：主标注平台，适合视频/图片检测框、mask、插值。
2. `Label Studio`：多模态和自定义审核任务备用。
3. `Roboflow supervision`：数据集转换、可视化、检测/跟踪结果评估。

本项目需要提供 `observations.jsonl -> CVAT import` 和 `CVAT export -> training dataset` 的转换脚本。

### 6. 策略/决策

首选顺序：

1. `py_trees`：行为树适合 Dota 的“条件检查 -> 动作”的可解释策略，能替代当前散落 if/else。
2. 纯 Python 规则函数：迁移 Lua bot desire 时先保留可测试纯函数。
3. `rule-engine` 或轻量规则表达式：只用于阈值/条件配置，不负责动作序列。
4. `Gymnasium`：作为未来离线/仿真环境接口，先不直接控制游戏。
5. `Stable-Baselines3`：仅用于离线策略实验，不作为早期在线控制核心。
6. `Ray RLlib`：只有当需要多进程大规模训练时再考虑。

策略层原则：所有决策必须输出 `reason`，并标记使用了哪些观测及置信度。

Lua bot 迁移只迁移“意图”，不迁移 API：

- `GetNearbyHeroes(1600)` -> 主视野/小地图可见敌方候选，带置信度和连续帧稳定性。
- `bot:GetHealth()/GetMaxHealth()` -> HUD 血条比例，HUD 低置信度时禁止高风险动作。
- `DotaTime()`、营地刷新、全局兵线 -> 本地时钟和屏幕观测，不推断不可见信息。
- `GetNearbyLaneCreeps`/补刀估伤 -> 可见低血单位候选 + 攻击冷却估计。
- `team_desires.lua` 推塔/团战 -> 等小地图语义稳定后再做局部版本。
- `ability_item_usage_*.lua` -> 技能/物品必须等冷却、热键、目标、反馈都可观测后再启用。

### 7. 配置、日志和测试

首选组合：

1. Pydantic Settings：替代裸 JSON，做类型校验和默认值。
2. `structlog`：JSONL 结构化日志，便于回放分析。
3. `pytest`：对 ROI、状态融合、策略规则做样本回归测试。
4. Hydra：等模型训练/实验组合变多后再引入，不要过早复杂化运行入口。

### 8. 事件总线和服务化

短期不要把原型过早拆成多个常驻服务。先保持单进程，但用明确接口模拟服务边界：

```text
Capture -> Perception -> State Fusion -> Policy -> Action Queue -> Input Backend
                         -> Observation Recorder
```

当实时推理、录制、评估需要解耦时：

1. `asyncio`：实时帧采集、推理、状态聚合、输入节流。
2. `NATS JetStream`：需要低延迟 pub/sub、消息持久化和重放时引入。
3. `Redis Streams`：如果只想最少部署成本，可作为本地 append-only 事件流。
4. `Prefect`：离线数据处理、标注转换、批量评估、模型评测流水线。

大图不进消息队列；消息里只放帧 URI、hash、时间戳、模型版本、配置 hash。

### 9. 离线评估和实验追踪

首选组合：

1. `Polars`：快速处理 `observations.jsonl`、动作日志、置信度、延迟统计。
2. `DuckDB`：本地 SQL 查询 JSON/Parquet，适合快速聚合和排错。
3. `Rerun`：同步查看截图、检测框、HUD 比例、动作、时间序列。
4. `MLflow`：记录模型、配置、指标和产物版本。

第一版指标：

- HUD 检出率：进入游戏后 `hero.confidence >= 0.8` 的帧比例。
- HUD 抖动：连续帧 `health_ratio/mana_ratio` 方差。
- 策略安全率：HUD 不确定时高风险动作输出次数应为 0。
- 延迟：采集到动作建议的 P50/P95。
- 误触发：菜单/商店/加载界面被判为 in-game 的次数。

### 10. 输入安全

首选组合：

1. dry-run backend：默认只记录动作，不发送输入。
2. Windows `SendInput`：只作为显式开启的本机输入后端。
3. 串口 HID/Arduino：只用于隔离硬件测试，不接入网络对局自动化。

输入层只消费 `Action`，不直接读取策略内部状态。它负责速率限制、高风险动作过滤、低置信度拒绝和审计日志。

禁止项：

- 内核驱动。
- 反作弊绕过。
- 网络对局自动化。
- 无 dry-run 的默认运行模式。

### 11. 状态融合

首选组合：

1. Python dataclasses：当前足够表达 `GameState`、`HeroStatus`、`FusionMetadata`。
2. typed JSON schemas：用于离线事件、回放和多 agent 交接。
3. Pydantic：当 schema 变复杂、需要运行时边界校验时再引入。

状态融合层只合并屏幕可见观测：HUD OCR、检测框、track、时间戳和置信度。它不能补全不可见敌人、读取隐藏实体或假设游戏 API 状态。

### 12. 研究治理

首选来源：

1. 项目官方文档和官方仓库。
2. 许可证文件、release notes、维护状态和 issue 质量。
3. ADR：把依赖选择、替代方案、集成边界和禁止自研项固化下来。

A7 不直接改运行时逻辑。它负责在引入依赖前给出证据：许可证风险、维护风险、集成边界、替代方案和是否违反本项目安全边界。

## 推荐首版集成栈

短期两周内：

```text
mss + OpenCV + PaddleOCR/RapidOCR + Norfair + CVAT + supervision + py_trees + Polars/DuckDB + pytest
```

中期模型化：

```text
DXcam + MMDetection/RF-DETR + ByteTrack + PaddleOCR + SAM 2 + CVAT + supervision
```

工程化分层：

```text
Python 控制面 + asyncio + Pydantic Settings + structlog JSONL
性能热点可替换为 DXcam / Windows.Graphics.Capture / C++ / Rust 后端
离线流水线使用 Prefect + Parquet + MLflow
```

避免作为默认项：

- Ultralytics YOLO：AGPL-3.0 默认许可会影响分发和闭源集成，除非明确接受许可证。
- 复杂 RL：没有可靠观测和离线评估前，RL 会放大噪声，不是当前瓶颈。
- 自研标注平台/自研跟踪器/自研 OCR：全部禁止，除非已有库无法满足 Dota 特有约束。

## 参考来源

- Ultralytics 文档说明 YOLO 代码/模型默认 AGPL-3.0 或企业许可：https://docs.ultralytics.com/
- MMDetection 是 OpenMMLab 的 PyTorch 检测工具箱，Apache-2.0：https://github.com/open-mmlab/mmdetection
- Roboflow Supervision 提供检测、跟踪、数据集处理工具：https://supervision.roboflow.com/
- PaddleOCR 是支持多语言的 OCR 工具箱：https://github.com/PaddlePaddle/PaddleOCR
- CVAT 是图像/视频/3D 标注平台：https://github.com/cvat-ai/cvat
- Label Studio 是多类型数据标注工具：https://github.com/HumanSignal/label-studio
- Norfair 是轻量 Python 多目标跟踪库：https://github.com/tryolabs/norfair
- DXcam 是 Windows Desktop Duplication API 截图库：https://github.com/ra1nty/DXcam
- py_trees 是 Python 行为树库：https://py-trees.readthedocs.io/
- Gymnasium 是标准 RL 环境接口：https://gymnasium.farama.org/
- Stable-Baselines3 是 PyTorch RL 算法实现：https://github.com/DLR-RM/stable-baselines3
- Ray RLlib 是可扩展 RL 库：https://docs.ray.io/en/latest/rllib/index.html
- Polars 是高性能 DataFrame 库：https://pola.rs/
- DuckDB 支持本地 JSON/Parquet 分析：https://duckdb.org/docs/lts/data/parquet/overview.html
- Rerun 用于视觉/机器人多模态数据回放：https://rerun.io/
- NATS JetStream 支持消息存储和重放：https://docs.nats.io/nats-concepts/jetstream
- Redis Streams 是 append-only 风格数据流结构：https://redis.io/docs/latest/develop/data-types/streams/
- Prefect 用 Python 构建数据流水线：https://docs.prefect.io/v3/get-started
- Hydra 支持复杂应用配置组合：https://hydra.cc/docs/intro/
- Pydantic Settings 支持配置类型校验：https://pydantic.dev/docs/validation/latest/concepts/pydantic_settings/
- structlog 支持结构化日志：https://www.structlog.org/
- pytest 是 Python 测试框架：https://docs.pytest.org/
- Ruff 是 Python linter/formatter：https://docs.astral.sh/ruff/
