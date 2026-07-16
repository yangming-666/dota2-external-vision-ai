# ADR 0001: External Vision AI 架构与开源优先决策

## 状态

已接受。

## 背景

`external_vision_ai` 是 Dota 2 外部视觉 AI 的本地技术测试原型。它只通过屏幕截图、离线样本和可替换输入后端验证视觉感知、策略迁移和动作安全边界。

本项目明确不读取 Dota 2 进程内存，不读取、拦截或解密实时游戏数据，不注入 DLL，不使用 Hook，不绕过反作弊，也不面向网络对局自动化。推荐环境是本地大厅、机器人练习、回放和离线数据评估。

由于外部视觉版本不能调用官方 Bot Scripting API，也不能直接获得单位列表、真实坐标、技能状态或精确游戏时间，所有策略都必须基于“屏幕可见事实”和“置信度”工作。当前项目复杂度已经超过单脚本原型，必须把捕获、感知、检测、跟踪、状态融合、策略、输入和数据闭环拆成稳定模块，避免后续 agent 在同一位置堆叠临时逻辑。

## 决策

采用模块化 pipeline，并把各阶段之间的接口稳定下来：

1. `capture`：负责窗口定位、截图、帧时间戳和 ROI 裁剪。
2. `HUD perception`：负责 HUD ROI、血蓝条、技能栏、物品栏、小地图等屏幕 UI 事实。
3. `world detection`：负责主视野英雄、小兵、防御塔、血条、鼠标目标等检测候选。
4. `tracking`：负责跨帧 ID、遮挡恢复、速度和短期轨迹。
5. `state fusion`：把 HUD、检测、跟踪和置信度合成为策略可消费的 `GameState`。
6. `policy`：只基于 `GameState` 产生意图，不假设存在游戏内 API。
7. `action queue/input`：把策略意图排队、限速、做安全过滤，再交给 dry-run 或真实输入后端。
8. `data recorder/evaluation`：录制截图、观测 JSONL、标注集、离线评估指标和回归样本。
9. `event logging`：用统一 JSONL 事件 schema 记录等待 HUD、观测录制、动作输出和运行完成等证据。

工程原则是开源优先，不在本仓库重造成熟基础设施：

- 截图：当前优先 `mss`，性能阶段可接 `DXcam`。
- 标注：使用 `CVAT`。
- 数据格式：检测训练和交换格式优先 `COCO`。
- 检测：优先适配 `MMDetection`、`RF-DETR`、`YOLOX`，仓库内只保留 adapter 边界和轻量 mock/static detector。
- OCR：需要读等级、冷却、物品数量等数字时，优先 `PaddleOCR` 或 `RapidOCR`。
- 跟踪：优先 `ByteTrack` 或 `Norfair`，仓库内简单 tracker 只作为协议验证和测试夹具。
- 策略：优先 `py_trees` 或纯规则函数，规则必须保留置信度门槛和动作原因。
- 评估：优先 `Polars`、`DuckDB`、`Rerun`、`MLflow`，仓库内只实现必要的 JSONL 统计和导出桥接。

## 当前实现状态

已经存在的 skeleton、工具和测试包括：

- `capture`：`vision_ai/screen_capture.py` 已有截图输入，`mss` 可用时优先使用，否则回退到 `PIL.ImageGrab`；`vision_ai/window_utils.py` 支持 Dota 2 窗口查找。
- `HUD perception`：`vision_ai/hud_layout.py`、`vision_ai/perception.py` 已有默认 HUD ROI、颜色条检测和低保真状态估计；`calibrate.py` 可生成本地配置和 ROI 预览。
- `world detection`：`vision_ai/detection.py` 定义 detector 协议、检测结果和 mock/static 检测器；`vision_ai/detectors/` 已有 `MMDetection`、`RF-DETR`、`YOLOX` adapter stub；`tools/export_detection_predictions.py` 已能把任意 detector 输出导出为 `detection_predictions_v1`，供离线评估复用。
- `HUD OCR`：`vision_ai/ocr.py` 定义 OCR 协议、结果结构和 static/null reader；`vision_ai/ocr_adapters/` 已有 `PaddleOCR`、`RapidOCR`、`Tesseract` adapter 边界，其中 RapidOCR 已按官方 Python 接口懒加载；`tools/seed_ocr_annotations.py` 可从标定 HUD ROI 和截图生成 `ocr_annotations_v1` 草稿；`tools/export_ocr_label_sheet.py` 可导出每个 ROI 的裁剪图、HTML 和 manifest 供人工转写；`tools/apply_ocr_labels.py` 可把 CSV/TSV 标签表回写到 annotations 并执行可见样本标签门禁；`tools/build_ocr_samples.py`、`tools/export_ocr_predictions.py`、`tools/evaluate_ocr_samples.py` 已形成样本、预测和评估闭环。
- `tracking`：`vision_ai/tracking.py` 已有 tracker 协议和 simple tracker，用于验证跨帧 ID 行为。
- `state fusion`：`vision_ai/state_fusion.py` 已有初版融合函数，将 HUD、检测和跟踪结果合成为兼容 `GameState`；`GameState.fusion` 使用显式 `FusionMetadata` 记录 schema version、visible enemy 来源、输入计数、阈值和 enemy label 集合，同时保留 `notes` 兼容旧记录。
- `policy`：`vision_ai/policy_rules.py` 和 `vision_ai/strategy.py` 已有保守规则函数与策略编排，覆盖低血撤退、候选攻击和默认动作。
- `action queue/input`：`vision_ai/actions.py`、`vision_ai/input_controller.py` 已有动作队列、限速、安全过滤和默认 `dry_run` 输入后端。
- `data recorder/evaluation`：`record_observations.py` 已能录制截图、观测 JSONL 和 `events.jsonl`；`tools/export_cvat_frames.py`、`tools/build_detection_dataset.py`、`tools/validate_detection_dataset.py`、`tools/export_coco_detection.py` 已覆盖 CVAT 抽帧、detection manifest、数据质量门禁和 COCO 导出；`tools/evaluate_observations.py` 已覆盖基础离线质量统计；`tools/export_detection_predictions.py`、`tools/evaluate_detection_predictions.py` 和 `tools/export_detection_overlays.py` 已覆盖 detection prediction 导出、IoU、precision、recall、F1、类别级指标和 GT/Prediction overlay 图片；`tools/summarize_quality_gates.py` 已能汇总 dataset validation、observation safety、policy replay、detection eval、OCR eval 的 pass/fail。
- `event logging`：`vision_ai/events.py` 提供 `vision_ai_event_v1` JSONL schema、通用 JSON 序列化和 `JsonlEventLogger`；`run.py --events` 可输出 dry-run 运行证据。
- `project tooling`：`pyproject.toml` 固定项目元数据、可选依赖组、pytest 配置和 ruff 配置；`requirements.txt` 继续保留，方便直接安装和本地测试。
- `environment check`：`tools/check_environment.py` 可检查 Python 版本、基础依赖、可选 OCR/serial/lint 依赖、配置 schema，并可显式检查 Dota 2 窗口识别；`tools/check_recording_readiness.py` 可在录制前只读短采样窗口和 HUD，输出 `recording_readiness_v1`。
- `pipeline planning/execution`：`tools/plan_offline_pipeline.py` 根据当前文件状态输出 observation、dataset、detection、OCR 和 quality gates 的 `done/ready/blocked` 计划，包括录制前 `recording_readiness.json:ready` 门禁、从标定截图 seed OCR annotations、导出 OCR label sheet、应用人工标签 CSV、人工标签门禁和 OCR 样本构建的 A10 步骤；`tools/run_pipeline_step.py` 可按 step 或 agent 选择 ready 步骤，默认只输出计划，只有显式 `--execute` 才运行 allowlisted Python 命令。
- `agent acceptance`：`tools/run_agent_acceptance.py` 读取 `work_packages.json` 的验收命令，支持按 agent 输出计划或显式执行受限的 Python/pytest 命令，便于子 agent 交付前自检。
- `agent dispatch`：`tools/export_agent_dispatch.py` 汇总 work packages、briefings、pipeline 状态和 acceptance 安全性，输出 `agent_dispatch_board_v1`，用于判断当前 ready agents 和下一步可分派命令。
- `agent handoff`：`tools/export_agent_handoffs.py` 合并 per-agent 任务卡正文、briefing、dispatch 条目和依赖决策，输出 `agent_handoff_v1`，用于给子 agent 分派完整上下文；`tools/validate_agent_handoffs.py` 打开每个 handoff 本体，校验任务卡、briefing、dispatch、依赖决策、下一步动作和安全 checklist 是否齐全。
- `agent status report`：`tools/export_agent_status_report.py` 汇总 dispatch、briefing、handoff、dependency install actions 和 recommended next action，输出 `agent_status_report_v1` JSON 以及 Markdown 表格，供主控 agent 快速判断当前应派发的 agent 和阻塞原因。
- `project contracts`：`tools/validate_project_contracts.py` 聚合 open-source stack、dependency decisions、work packages、agent handoffs、architecture contracts 和 acceptance safety，输出 `project_contracts_validation_v1`，作为主 agent/CI 的一条命令结构门禁。
- `agent artifact refresh`：`tools/refresh_agent_artifacts.py` 按顺序刷新 task cards、briefings、dispatch board 和 handoff bundles，然后运行 `project_contracts_validation_v1`，避免派生文件过期。
- `open-source stack`：`open_source_stack.json` 以机器可读格式记录每个子系统的首选库、备用库、集成边界、项目只写的薄适配层和禁止自研项；`tools/validate_open_source_stack.py` 可检查开源优先策略和安全边界。
- `dependency decisions`：`dependency_decisions.json` 以机器可读格式记录每个开源子系统的推荐工具、fallback、许可证审查状态、风险等级、证据链接和接入阻塞条件；`tools/validate_dependency_decisions.py` 确保所有子系统都有 evidence-backed 依赖决策，并把许可证信息保留为 advisory metadata；`tools/export_dependency_matrix.py` 合并 dependency decisions、open-source stack 和本机 Python module 可用性，输出 `dependency_capability_matrix_v1` 给 agent 判断哪些能力 ready、缺安装或应延后；`tools/export_dependency_install_plan.py` 从矩阵生成只读安装计划；`tools/export_agent_technical_adoption_plan.py` 再把安装命令、第一候选工具、验证标准和 agent 归属合成 `agent_technical_adoption_plan_v1`。
- `agent work packages`：`work_packages.json` 以机器可读格式记录 A1-A10 的范围、文件边界、开源优先依赖、验收命令和安全边界；`tools/validate_work_packages.py` 可检查工作包 schema、唯一 ID 和全局安全约束；`tools/export_agent_task_cards.py` 可生成 `docs/agent_tasks/` 下的 per-agent Markdown 任务卡；`tools/export_agent_briefings.py` 可生成 `docs/agent_briefings/` 下的 per-agent JSON briefing，合并工作包、开源子系统、dependency capabilities、dependency install/review actions、pipeline 步骤和验收命令；`tools/validate_agent_handoffs.py` 会校验 install/review actions，防止许可证审查项携带安装命令。
- `architecture contracts`：`tools/validate_architecture_contracts.py` 交叉检查 `work_packages.json`、`open_source_stack.json`、`dependency_decisions.json`、`docs/agent_tasks/manifest.json`、`docs/agent_briefings/manifest.json` 和 `docs/agent_handoffs/manifest.json`，确保子系统 owner、依赖决策、任务卡、briefing、handoff 和安全边界不会在多 agent 并行时断链。
- 测试：`tests/` 已覆盖配置、事件日志、HUD layout、检测/跟踪、detector adapter stub、detection prediction 导出/评估/overlay、quality gates 汇总、OCR adapter、OCR label sheet、OCR 样本/预测/评估、策略规则、动作队列、CVAT 导出、dataset manifest、dataset validation、COCO 导出和 observation 评估。

## 后果

优点：

- 各 agent 可以按模块并行工作，减少对同一文件的竞争。
- 外部依赖被限制在 adapter、导出工具或离线任务边界内，主循环保持可运行。
- 置信度、动作原因和 dry-run 默认值让策略迁移更可审计。
- 数据闭环从一开始就是一等模块，后续模型替换不会推翻录制、标注和评估流程。

代价：

- 前期会多写接口、adapter stub、manifest 转换和测试夹具。
- 单帧 demo 的短期速度会慢于直接堆 if/else 和临时脚本。
- 每引入一个外部框架，都需要显式记录输入输出 schema、版本、模型产物和失败模式。
- `GameState` 会经历多轮演进，需要保持向后兼容或提供迁移脚本。

禁止事项：

- 禁止读取游戏进程内存、注入、Hook、绕过反作弊或依赖未授权实时游戏数据。
- 禁止把颜色检测、模板匹配或硬编码屏幕坐标作为长期策略基础；它们只能用于临时管线验证。
- 禁止在策略层假设存在官方 Bot API 能力，例如真实单位列表、真实坐标、真实技能状态或全图信息。
- 禁止在主循环里直接绑定大型训练框架；必须通过 adapter、配置和离线评估接入。
- 禁止跳过 dry-run、安全限速和 HUD 不确定时的高风险动作过滤。

下一步：

1. 继续演进 `state fusion` schema，逐步把 HUD OCR、detector、tracker 的具体 adapter/model/version 从通用 metadata 升级为显式来源字段。
2. 固定 detection dataset manifest 与 COCO 导出的版本字段，并逐步把 dataset validation 纳入 CI。
3. 接入第一个真实检测框架 adapter 前，先用 CVAT/COCO 样本跑通离线评估。
4. 引入 OCR 前先定义数字 ROI、预处理、置信度和缺失值策略。
5. 将策略规则继续保持为可测试纯函数，再按需要迁移到 `py_trees` 行为树。
