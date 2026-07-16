# 多 Agent 分工方案

目标：把复杂项目拆成可并行推进的工作包。每个 agent 有明确产出、文件边界和验收标准，避免互相覆盖。

机器可读版本在 `work_packages.json`，可用下面命令校验：

```powershell
python tools/validate_open_source_stack.py --input open_source_stack.json
python tools/validate_dependency_decisions.py --input dependency_decisions.json --open-source-stack open_source_stack.json
python tools/validate_work_packages.py --input work_packages.json
python tools/refresh_agent_artifacts.py
python tools/validate_project_contracts.py
```

每个 agent 的可分派任务卡在 `docs/agent_tasks/`，机器可读 briefing 在 `docs/agent_briefings/`，完整交接包在 `docs/agent_handoffs/`，当前调度板在 `docs/agent_dispatch.json`，可重新生成：

```powershell
python tools/refresh_agent_artifacts.py
python tools/validate_project_contracts.py
```

每个 agent 的验收命令可统一查询；默认只输出计划，不执行：

```powershell
python tools/run_agent_acceptance.py --agent A10
```

子 agent 交付前显式执行自己的验收：

```powershell
python tools/run_agent_acceptance.py --agent A10 --execute
```

## 协作原则

- 主 agent 负责架构、接口、合并和最终安全边界。
- 子 agent 只处理明确范围，不跨文件随意重构。
- 每个工作包必须产出可验证证据：文档、脚本、测试、样本报告或运行命令输出。
- 默认全部停留在 `dry_run` 和观测录制阶段，不开启真实输入。
- 不允许任何 agent 增加读取游戏内存、注入、Hook、绕过反作弊或网络对局自动化。

## Agent 拆分

| Agent | 负责范围 | 主要文件/目录 | 不负责 | 首个交付 |
|---|---|---|---|---|
| A1 Capture/HUD | 窗口捕获、HUD ROI、血蓝/等级/技能栏识别 | `vision_ai/screen_capture.py`, `calibrate.py`, 新增 `vision_ai/hud_*` | 策略和输入 | HUD layout schema + 样本回归测试 |
| A2 Dataset/Annotation | 观测录制、CVAT/Label Studio 导出导入、样本索引 | `record_observations.py`, `tools/export_cvat_frames.py`, `tools/build_detection_dataset.py`, `tools/validate_detection_dataset.py`, `tools/export_coco_detection.py` | 模型训练 | `observations.jsonl -> CVAT -> detection_manifest -> validation -> COCO` 转换脚本 |
| A3 Detection/Tracking | 主视野单位检测、血条检测、跟踪接口 | `vision_ai/detection.py`, `vision_ai/detectors/`, `vision_ai/tracking.py`, `tools/export_detection_predictions.py` | HUD OCR 和策略 | Detector/Tracker 抽象 + adapter stubs + prediction export + mock 测试 |
| A4 Policy | Lua bot 策略降级、行为树/规则引擎、动作原因 | `vision_ai/strategy.py`, `vision_ai/policy_rules.py` | 图像识别 | 低血撤退/补刀/保持距离的纯函数策略测试 |
| A5 Input/Safety | 动作队列、SendInput/HID 后端、安全门、速率限制 | `vision_ai/input_controller.py`, `vision_ai/actions.py` | 视觉模型 | dry-run action queue + 安全测试 |
| A6 Evaluation/QA | 离线回放评估、pytest 样本回归、CI | `tests/`, `tools/evaluate_observations.py`, `tools/replay_policy.py`, `tools/evaluate_detection_predictions.py`, `tools/export_detection_overlays.py`, `tools/summarize_quality_gates.py` | 生产策略 | observation replay + detection metrics + overlays + quality gates |
| A7 Research Librarian | 开源库跟踪、许可证、版本矩阵、依赖决策门禁 | `OPEN_SOURCE_STACK_zh_CN.md`, `dependency_decisions.json`, `tools/validate_dependency_decisions.py`, `tools/export_dependency_matrix.py`, `tools/export_dependency_install_plan.py`, `docs/adr/` | 运行时代码实现 | 依赖矩阵、能力矩阵、安装计划、风险清单和 dependency decisions 校验 |
| A8 Pipeline/Infra | 配置、日志、事件 schema、离线任务、agent 验收调度、briefing、dispatch、handoff 导出和校验 | `vision_ai/config.py`, `vision_ai/events.py`, `tools/`, `pyproject.toml`, `tools/check_environment.py`, `tools/check_recording_readiness.py`, `tools/suggest_config_from_readiness.py`, `tools/wait_for_recording_readiness.py`, `tools/plan_offline_pipeline.py`, `tools/run_pipeline_step.py`, `tools/run_agent_acceptance.py`, `tools/export_agent_briefings.py`, `tools/export_agent_dispatch.py`, `tools/export_agent_handoffs.py`, `tools/validate_agent_handoffs.py`, `tools/validate_project_contracts.py`, `tools/refresh_agent_artifacts.py` | 视觉模型和策略 | Pydantic config + JSONL event schema + pytest/ruff config + environment check + recording readiness + config suggestion from readiness + readiness wait loop + pipeline plan + safe pipeline runner + acceptance runner + agent briefing + dispatch board + handoff bundle + project contract validation + artifact refresh |
| A9 State Fusion | HUD、检测、跟踪到策略状态的融合 | `vision_ai/state_fusion.py`, `vision_ai/types.py` | 检测模型和输入 | 版本化 `GameState` + `FusionMetadata` 融合函数 |
| A10 HUD OCR | HUD 数字 ROI、OCR adapter、回归样本 | `vision_ai/ocr.py`, `vision_ai/ocr_adapters/`, `vision_ai/hud_roi_extractor.py`, `tools/seed_ocr_annotations.py`, `tools/export_ocr_label_sheet.py`, `tools/apply_ocr_labels.py`, `tools/build_ocr_samples.py`, `tools/export_ocr_predictions.py`, `tools/evaluate_ocr_samples.py` | 策略决策 | OCR ROI schema + RapidOCR lazy adapter + annotation seed + label sheet + label apply + regression samples + prediction evaluation |

## 并行顺序

第一阶段：只读观测闭环

1. A1 完成 HUD layout 稳定化。
2. A2 完成数据导出和样本索引。
3. A6 建立针对录制样本的测试框架。
4. A8 建立类型化配置、结构化日志和事件 schema。

第二阶段：主视野语义

1. A3 接入 mock detector，再接 CVAT 标注数据训练/评估。当前已完成 Detector/Tracker 抽象、simple tracker、MMDetection/RF-DETR/YOLOX adapter stubs 和 detection prediction 导出。
2. A2 维护数据转换。
3. A6 加入检测指标和截图可视化 diff。当前已完成 detection prediction 的 IoU/precision/recall/F1 离线评估和 GT/Prediction overlay 导出。
4. A9 持续演进状态融合 schema。当前已有 `state_fusion_v1` 和显式 `FusionMetadata`，兼容现有 `GameState.notes`。

第三阶段：策略迁移

1. A4 从当前 Lua bot 提取可降级规则，例如低血撤退、补刀、避免塔伤。
2. A5 只提供 dry-run action queue。当前已完成最小动作队列和高风险拒绝纯函数。
3. A6 用录制样本验证策略不会在 HUD 不确定时输出高风险动作。

第四阶段：受控输入

1. A5 开启本地练习环境输入后端。
2. A4 增加动作失败反馈。
3. A6 做人工审核日志，不做网络对局自动化。

## Agent 任务模板

```text
任务：
负责文件：
禁止改动：
上下文：
验收标准：
运行命令：
安全边界：
```

## 当前可立即分派任务

### A1: HUD layout 模块化

任务：把 `calibrate.py` 中的 HUD 检测函数迁移到 `vision_ai/hud_layout.py`，并给 `health_bar/mana_bar/center_play_area/minimap` 增加单元测试。

验收：

- `calibrate.py` 只调用 `detect_hud_rois(frame)`。
- 测试用人工构造图像验证绿色/蓝色横条能被检测。
- `python -m pytest` 通过。

### A2: CVAT 导出

任务：新增 `tools/export_cvat_frames.py`，从 `observations/` 中抽样截图并生成 CVAT 任务输入清单。

验收：

- 支持 `--input observations --out dataset/cvat_frames --every 5`。
- 输出截图副本和 `manifest.json`。
- 不改变原始 observations。

### A4: 策略纯函数化

状态：已实现初版。

任务：`Strategy.decide` 已拆成规则编排，核心规则在 `vision_ai/policy_rules.py`，包括 `retreat_rule`、`attack_visible_candidate_rule`、`idle_camera_rule`。

验收：

- 添加 pytest 覆盖低血、HUD 不确定、敌方候选低置信度三类情况。
- `Strategy.decide` 只编排规则，不直接写复杂条件。

### A6: 离线评估脚本

状态：已实现初版。

任务：`tools/evaluate_observations.py` 读取 `observations/observations.jsonl`，统计 HUD 检出率、HUD 抖动、动作分布和高风险动作触发条件；`tools/evaluate_detection_predictions.py` 读取 `detection_manifest_v1` 和检测预测 JSON，输出 IoU 匹配后的 TP/FP/FN、precision、recall、F1 和类别级指标；`tools/export_detection_overlays.py` 输出标注/预测 overlay 图片用于人工审核；`tools/summarize_quality_gates.py` 汇总 dataset validation、observation safety、policy replay、detection eval、OCR eval 的 pass/fail。

验收：

- 支持 `--input observations/observations.jsonl`。
- 输出 JSON summary。
- HUD 不确定时输出 `RETREAT/ATTACK_MOVE` 的帧数必须单独统计。
- 支持 `--manifest dataset/detection_manifest.json --predictions dataset/detection_predictions.json` 评估检测预测。
- 支持 `--manifest dataset/detection_manifest.json --predictions dataset/detection_predictions.json --out dataset/detection_overlays` 导出可视化 overlay。
- 支持 `tools/summarize_quality_gates.py` 对已生成报告做统一质量门禁汇总。

### A8: 配置和日志基础

状态：已实现初版。

任务：`vision_ai/config.py` 已用 Pydantic 模型描述当前 JSON 配置；`vision_ai/events.py` 已提供统一 JSONL 事件 helper，并接入 `run.py --events` 与 `record_observations.py`；`pyproject.toml` 已固定项目元数据、可选依赖组、pytest 和 ruff 配置；`tools/check_environment.py` 已提供 Python、依赖、配置和可选 Dota 窗口自检；`tools/check_recording_readiness.py` 已提供录制前只读窗口/HUD readiness 预检；`tools/suggest_config_from_readiness.py` 已能从 readiness 的自动血蓝条候选生成建议配置而不覆盖本地配置；`tools/wait_for_recording_readiness.py` 已能轮询等待 readiness，通过后输出或显式执行只读录制命令；`tools/plan_offline_pipeline.py` 已能根据当前文件状态输出离线流程 next-ready 命令，并要求 `recording_readiness.json:ready` 后才解锁 A2 录制；`tools/run_pipeline_step.py` 已能按 step 或 agent 选择 ready 步骤，默认只计划，显式 `--execute` 才执行安全 Python 命令；`tools/run_agent_acceptance.py` 已能按 agent 查询或显式执行工作包验收命令；`tools/export_agent_briefings.py` 已能合并工作包、开源子系统、pipeline 步骤和验收命令，生成每个 agent 的机器可读 briefing；`tools/export_agent_dispatch.py` 已能汇总当前 ready agent、pipeline 状态和验收安全性；`tools/export_agent_handoffs.py` 已能生成单 agent 或全量 handoff bundle；`tools/validate_agent_handoffs.py` 已能校验 handoff 本体包含任务卡、briefing、dispatch、依赖决策、下一步动作和安全 checklist；`tools/validate_project_contracts.py` 已能汇总运行项目结构、依赖、agent 交接物和 acceptance 安全门禁；`tools/refresh_agent_artifacts.py` 已能一条命令刷新任务卡、briefings、dispatch、handoffs 并执行总门禁。

验收：

- `run.py` 和 `record_observations.py` 仍能读取现有 `config.local.json`。
- 配置缺字段时有清晰错误。
- `record_observations.py` 默认输出 `events.jsonl`，`run.py` 可用 `--events` 输出 dry-run 运行证据。
- `tools/check_environment.py --config config.example.json` 可输出环境自检报告。
- `tools/plan_offline_pipeline.py --config config.local.json` 可输出离线流程计划。
- `tools/run_pipeline_step.py --step check_recording_readiness` 可输出录制前 readiness 预检；`recording_readiness.json` 为 ready 后，`tools/run_pipeline_step.py --agent A2` 才会输出 A2 录制步骤。
- `tools/run_agent_acceptance.py --agent A8` 可输出 A8 验收计划，`--execute` 可执行受限的 Python/pytest 验收命令。
- `tools/export_agent_briefings.py --work-packages work_packages.json --open-source-stack open_source_stack.json --out docs/agent_briefings` 可输出 per-agent JSON briefing。
- `tools/export_agent_dispatch.py --work-packages work_packages.json --briefings docs/agent_briefings/manifest.json --out docs/agent_dispatch.json` 可输出当前 ready agent 和调度状态。
- `tools/export_agent_handoffs.py --agent A10 --out docs/agent_handoffs` 可输出包含任务卡、briefing、dispatch 和依赖决策的完整交接包。
- `tools/validate_agent_handoffs.py --manifest docs/agent_handoffs/manifest.json` 可校验 handoff 包本体质量。
- `tools/validate_project_contracts.py` 可一次性汇总全部架构和 agent 交接物门禁。
- `tools/refresh_agent_artifacts.py` 可刷新所有派生 agent 交接物并立即运行总门禁。
- `python -m pytest` 可直接在 `external_vision_ai` 目录运行。
- 不引入 Hydra，Hydra 留到实验矩阵变复杂之后。
