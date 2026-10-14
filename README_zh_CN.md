# Dota 2 外部视觉 AI 技术测试原型

这个目录提供一个独立于 Dota 2 进程的技术测试骨架。它只从屏幕截图构造低保真状态，并通过可替换输入后端输出动作；默认是 `dry_run`，只打印动作，不会控制鼠标键盘。

## 边界

- 不读取 Dota 2 进程内存。
- 不读取、拦截或解密实时游戏数据。
- 不注入 DLL，不使用 Hook，不绕过反作弊。
- 不接入网络对局自动化。
- 建议只在本地大厅、机器人练习、回放、离线测试环境使用。

现有 Lua bot 的策略可以作为参考，但它依赖官方 Bot Scripting API，例如 `GetNearbyHeroes`、`GetUnitList`、`GetTower`、`DotaTime`。外部视觉版本无法获得这些精确对象，因此只能把它们降级成“屏幕可见事实”和“置信度”。

开发必须遵守 [Dota-aware 外部视觉 AI 开发约束](DOTA_AWARE_DESIGN_zh_CN.md)：先建立 Dota 2 HUD、主视野、小地图和操作延迟的先验，再写识别和策略。颜色检测只允许作为临时管线验证，不能作为长期策略基础。

## 结构

- `config.example.json`：默认配置和 ROI 占位。
- `work_packages.json`：机器可读多 agent 工作包、文件边界、验收命令和安全边界。
- `open_source_stack.json`：机器可读子系统开源栈、集成边界和禁止自研项。
- `dependency_decisions.json`：机器可读依赖选择、许可证/风险状态、证据链接和接入阻塞条件。
- `docs/agent_tasks/`：由 `work_packages.json` 生成的每个 agent 任务卡。
- `docs/adr/`：架构决策记录，固化模块拆分、开源优先和安全边界。
- `docs/HUD_OCR_PLAN_zh_CN.md`：HUD 数字 OCR 的 ROI、采样、风险和任务拆分计划。
- `DOTA_AWARE_DESIGN_zh_CN.md`：Dota 2 视觉状态和策略迁移约束。
- `calibrate.py`：按当前屏幕分辨率生成 `config.local.json` 和 ROI 预览图。
- `record_observations.py`：只读录制截图和观测 JSONL，不发送输入。
- `run.py`：主循环入口。
- `vision_ai/screen_capture.py`：屏幕截图输入。
- `vision_ai/config.py`：配置 schema 校验和运行时 dict 输出。
- `vision_ai/events.py`：统一 JSONL 事件日志 schema 和 dataclass/enum 序列化。
- `vision_ai/hud_layout.py`：HUD ROI 检测、默认布局缩放和标定预览。
- `vision_ai/perception.py`：从截图估计游戏状态。
- `vision_ai/detection.py`：检测器协议、检测结果和 mock detector。
- `vision_ai/detectors/`：`MMDetection`、`RF-DETR`、`YOLOX` 的适配器边界骨架。
- `vision_ai/ocr.py`、`vision_ai/ocr_adapters/`：HUD 数字 OCR 协议和 PaddleOCR/RapidOCR/Tesseract 适配器边界骨架。
- `vision_ai/hud_roi_extractor.py`：从 `HudLayout` 派生等级、技能冷却、物品数量、血蓝数字等 OCR ROI。
- `vision_ai/tracking.py`：跟踪器协议和简单 ID 跟踪器。
- `vision_ai/state_fusion.py`：将 HUD、检测和跟踪结果融合成 `GameState`，并写入显式 `FusionMetadata`。
- `vision_ai/strategy.py`：参考当前项目 bot 代码的高层策略。
- `vision_ai/input_controller.py`：动作输出后端，默认 `dry_run`。
- `vision_ai/types.py`：状态和动作数据结构。

## 安装

```powershell
git clone https://github.com/yangming-666/dota2-external-vision-ai.git
cd dota2-external-vision-ai
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

如果使用 `pyproject.toml` 安装开发依赖：

```powershell
pip install -e ".[dev]"
```

`mss` 是可选增强依赖；没有它时会退回到 `PIL.ImageGrab`。`pyserial` 只在使用 `serial_hid` 后端时需要。

Windows 本地高性能截图可以单独安装 DXcam backend。默认 `capture.backend` 是 `auto`，仍优先使用现有 mss/PIL 路径；只有显式配置为 `dxcam` 时才启用 DXcam：

```powershell
pip install -e ".[capture-fast]"
```

HUD OCR 默认不强制安装重依赖。需要跑 RapidOCR 预测导出时，再单独安装：

```powershell
pip install rapidocr onnxruntime
```

## 验证

```powershell
python tools/check_environment.py --config config.example.json
python tools/validate_open_source_stack.py --input open_source_stack.json
python tools/validate_dependency_decisions.py --input dependency_decisions.json --open-source-stack open_source_stack.json
python tools/export_dependency_matrix.py --out dependency_matrix.json
python tools/export_dependency_install_plan.py --agent A10 --out dependency_install_plan.json
python tools/prepare_agent_dependencies.py --agent A10 --out dependency_prepare_A10.json
python tools/export_agent_technical_adoption_plan.py --out docs/agent_technical_adoption_plan.json --markdown docs/agent_technical_adoption_plan.md
python tools/next_technical_adoption_action.py --markdown
python tools/check_code_quality.py --out code_quality.json
python tools/validate_work_packages.py --input work_packages.json
python tools/refresh_agent_artifacts.py
python tools/validate_agent_execution_queue.py --queue docs/agent_execution_queue.json
python tools/validate_project_contracts.py
python tools/export_goal_completion_audit.py --out docs/goal_completion_audit.json --markdown docs/goal_completion_audit.md
python tools/run_agent_acceptance.py --agent A8
python -m pytest
python -m compileall .
```

`prepare_agent_dependencies.py` 默认只输出计划，不安装依赖。确认某个 agent 的安装命令符合当前环境后，再显式执行：

```powershell
python tools/prepare_agent_dependencies.py --agent A10 --execute --out dependency_prepare_A10.json
```

需要额外检查 Dota 2 窗口是否能被识别时：

```powershell
python tools/check_environment.py --config config.local.json --check-window
```

如果安装了 `ruff`，可额外运行：

```powershell
ruff check .
ruff format --check .
```

安装 `annotation-utils` 后，检测 overlay 工具会在 `--backend auto` 下优先使用 Roboflow supervision 的 `Detections`/annotator；需要固定旧路径时可以显式使用 `--backend pil`。

## 自动标定

打开 Dota 2，本地机器人练习或回放进入游戏画面后运行：

```powershell
python calibrate.py
```

脚本会自动查找标题包含 `Dota 2` 的窗口，不需要指定显示器。多显示器环境下也会直接截取 Dota 2 窗口所在区域；如果没有找到窗口，会自动等待。如果窗口存在但还在主菜单、英雄选择或加载界面，脚本会继续等待，直到连续多帧检测到底部 HUD 血条/蓝条。

脚本会生成：

- `config.local.json`：按当前截图尺寸缩放后的本地配置。
- `calibration_screenshot.png`：原始截图。
- `calibration_preview.png`：带 ROI 框的预览图。

如果只想做脚本调试，不等待窗口和 HUD：

```powershell
python calibrate.py --no-wait
```

确认预览图里 `health_bar`、`mana_bar`、`center_play_area`、`minimap` 大致框对后，用本地配置测试：

```powershell
python run.py --config config.local.json --frames 20 --verbose
```

`run.py` 也会自动等待 Dota 2 窗口和游戏 HUD。找不到窗口或没进入游戏时不会输出控制动作。调试时可跳过等待：

```powershell
python run.py --config config.local.json --frames 20 --verbose --no-wait
```

如果希望等待超时后退出：

```powershell
python run.py --config config.local.json --verbose --wait-timeout 120
```

需要保留 dry-run 运行证据时，可输出结构化事件日志：

```powershell
python run.py --config config.local.json --frames 100 --events events/run_events.jsonl
```

## 观测录制

进入本地机器人练习后，先录制只读样本：

```powershell
python tools/check_recording_readiness.py --config config.local.json --out recording_readiness.json --debug-dir readiness_debug
python record_observations.py --config config.local.json --seconds 300 --fps 1
```

`check_recording_readiness.py` 只做窗口和 HUD 短采样，不发送输入。它会输出 `recording_readiness_v1`：如果没有 Dota 2 窗口，状态是 `waiting_for_dota_window`；如果窗口存在但还没进游戏 HUD，状态是 `waiting_for_in_game_hud`；只有连续多帧检测到底部血蓝条后才会给出 `next_command`。报告中的 `display` 会列出当前显示器数量、每个显示器矩形、Dota 2 窗口命中的显示器，以及窗口是否跨多个显示器；这用于确认多屏、副屏、负坐标窗口不是配置错误。报告中的 `phase_hint.phase` 会进一步区分 `window_missing`、`non_game_hud_screen`、`roi_out_of_frame`、`hud_color_threshold_mismatch`、`roi_mismatch_recalibration_available` 和 `in_game_hud`。加上 `--debug-dir readiness_debug` 后，会额外保存 `latest_frame.png`、`hud_preview.png`、`health_bar.png` 和 `mana_bar.png`，并在 JSON 的 `debug.crops` 中写入 ROI 尺寸、是否越界、平均 RGB、非暗像素比例和颜色匹配列比例；`debug.auto_detected_bars` 会复用 HUD color scan 给出候选血蓝条，用于判断 ROI 偏移、仍在菜单/英雄选择界面，还是颜色阈值不适配。

需要脚本持续等待窗口和进局 HUD 时，用等待器。默认只等待并输出录制命令，不会自动开始录制：

```powershell
python tools/wait_for_recording_readiness.py --config config.local.json --timeout 600 --poll-interval 2
```

如果确实要在 readiness 通过后自动开始只读录制，再显式增加 `--execute-recording`。

如果 `recording_readiness.json` 的 `phase_hint.phase` 是 `roi_mismatch_recalibration_available`，说明自动扫描找到了血蓝条候选但当前配置 ROI 没命中。可以生成一个建议配置文件进行人工比对；工具不会覆盖 `config.local.json`：

```powershell
python tools/suggest_config_from_readiness.py --config config.local.json --readiness recording_readiness.json --out config.suggested.json --summary config_suggestion.json
```

输出目录：

- `observations/observations.jsonl`：每帧的 HUD、英雄状态、敌方候选和建议动作。
- `observations/manifest.json`：录制会话元数据、等待门槛、帧数、动作分布和 HUD 数值摘要。
- `observations/screenshots/`：对应截图。
- `observations/events.jsonl`：录制启动、等待 HUD、成功记录帧和完成事件。

这个脚本不会调用输入后端。后续识别和策略修改应优先基于这些样本分析，而不是直接调真实输入。

可从录制样本中按固定间隔导出 CVAT 标注图片和 manifest：

```powershell
python tools/export_cvat_frames.py --input observations --out dataset/cvat_frames --every 5
```

也可以先做离线质量评估：

```powershell
python tools/evaluate_observations.py --input observations/observations.jsonl --out observations/summary.json
```

重点看 `hud.detected_rate`、`hud.health_ratio.pstdev`、`hud.mana_ratio.pstdev` 和 `actions.high_risk_when_hud_uncertain_count`。后者必须保持为 `0`，否则说明 HUD 不稳定时策略仍在输出高风险动作。

策略规则改动后，可用当前代码重放旧观测样本：

```powershell
python tools/replay_policy.py --input observations/observations.jsonl --config config.local.json --out observations/policy_replay.json
```

重点看 `changed_action_count` 和 `high_risk_action_count`。

修改策略后，可用已录制的状态离线回放当前 Strategy，检查动作分布、原建议动作差异和高风险动作数量：

```powershell
python tools/replay_policy.py --input observations/observations.jsonl --config config.local.json --out observations/replay_summary.json
```

输出目录包含 `images/` 和 `manifest.json`，不会修改原始 `observations`。

标注后可构建模型无关 detection dataset manifest：

```powershell
python tools/build_detection_dataset.py --frames-manifest dataset/cvat_frames/manifest.json --cvat-xml dataset/cvat_annotations.xml --out dataset/detection_manifest.json
```

如果还没标注，也可以先省略 `--cvat-xml` 生成未标注清单，用于检查图片路径和抽样覆盖。
随后生成标注计划，明确当前还需要补标哪些帧和目标类别：

```powershell
python tools/summarize_detection_annotation_plan.py --manifest dataset/detection_manifest.json --out docs/detection_annotation_plan.json
```

训练/导出前先跑数据质量门禁：

```powershell
python tools/validate_detection_dataset.py --input dataset/detection_manifest.json --out dataset/validation_summary.json
```

需要接 MMDetection 等 COCO 生态工具时，再导出 COCO detection JSON：

```powershell
python tools/export_coco_detection.py --input dataset/detection_manifest.json --out dataset/coco/annotations.json
```

检测模型或 adapter 输出预测 JSON 后，可用同一批标注离线评估。默认候选是 RF-DETR；如果本机还没安装或接入 RF-DETR，预测导出会写出 `skipped_missing_engine`，再由技术评估汇总给出下一步安装/接入建议。需要只验证格式时可用 `--engine static --engine-config detector_config.json`。

```powershell
python tools/export_detection_predictions.py --manifest dataset/detection_manifest.json --engine rfdetr --out dataset/detection_predictions.json --allow-missing-engine
python tools/evaluate_detection_predictions.py --manifest dataset/detection_manifest.json --predictions dataset/detection_predictions.json --out dataset/detection_eval.json
python tools/summarize_detection_technical_eval.py --manifest dataset/detection_manifest.json --predictions dataset/detection_predictions.json --eval dataset/detection_eval.json --out docs/detection_technical_eval.json
python tools/export_detection_overlays.py --manifest dataset/detection_manifest.json --predictions dataset/detection_predictions.json --out dataset/detection_overlays
```

预测文件格式：

```json
{
  "predictions": [
    {
      "item_id": 1,
      "label": "enemy_hero",
      "bbox": [10, 20, 40, 50],
      "confidence": 0.92
    }
  ]
}
```

HUD OCR 标注草稿可先由标定后的 HUD ROI 和截图自动生成。随后导出 label sheet，把每个 ROI 裁成小图。人工维护一个 `ocr_labels.csv`，至少包含 `field,expected_text` 两列，再由工具回写 `ocr_annotations.json`，不需要手算 ROI 或手改大 JSON：

```powershell
python tools/seed_ocr_annotations.py --config config.local.json --image calibration_screenshot.png --out ocr_annotations.json
python tools/export_ocr_label_sheet.py --annotations ocr_annotations.json --out dataset/ocr_label_sheet
python tools/apply_ocr_labels.py --annotations ocr_annotations.json --labels ocr_labels.csv --out ocr_annotations.json
```

HUD OCR 回归样本可由人工补完后的标注 JSON 生成：

```powershell
python tools/build_ocr_samples.py --annotations ocr_annotations.json --out dataset/ocr_samples.json
```

OCR 后端或后处理逻辑输出预测 JSON 后，用同一批样本做离线评估：

```powershell
python tools/export_ocr_predictions.py --samples dataset/ocr_samples.json --engine rapidocr --out dataset/ocr_predictions.json --allow-missing-engine
python tools/evaluate_ocr_samples.py --samples dataset/ocr_samples.json --predictions dataset/ocr_predictions.json --out dataset/ocr_eval.json
python tools/summarize_ocr_technical_eval.py --samples dataset/ocr_samples.json --predictions dataset/ocr_predictions.json --eval dataset/ocr_eval.json --out docs/ocr_technical_eval.json
```

已有 observation、policy、detection、OCR 等离线报告后，可以汇总成统一质量门禁：

```powershell
python tools/summarize_quality_gates.py --dataset-validation dataset/validation_summary.json --observation-summary observations/summary.json --policy-replay observations/policy_replay.json --detection-eval dataset/detection_eval.json --ocr-eval dataset/ocr_eval.json --out quality_gates.json
```

如果不确定下一步该跑哪个离线命令，可先生成只读 pipeline plan：

```powershell
python tools/plan_offline_pipeline.py --config config.local.json --out offline_pipeline_plan.json
```

输出中的 `next_ready` 会列出当前输入已经具备、可以交给对应 agent 执行的步骤。
如果很多步骤因为缺少真实项目输入而阻塞，可以导出输入采集计划；它会把缺失项归并成 readiness、observation、CVAT frames、检测标注、OCR 标注等具体下一步：

```powershell
python tools/export_project_input_plan.py --out docs/project_input_plan.json --markdown docs/project_input_plan.md
```

如果目标是从 Dota 2 HUD 就绪一路推进到检测标注输入，可以使用只读数据准备编排器。默认只输出当前计划，不执行：

```powershell
python tools/prepare_detection_annotation_inputs.py --config config.local.json
```

确认当前场景适合自动准备后，再显式执行。默认只推进不会进入实时 Dota 2 窗口/HUD 等待的步骤；如果 `auto_configure_readiness` 或 `record_observations` 已经 ready，会写出 `skipped_wait_step`，避免命令意外卡在游戏/HUD 等待：

```powershell
python tools/prepare_detection_annotation_inputs.py --config config.local.json --execute --all-ready
```

确认已经打开 Dota 2 并允许工具等待窗口/HUD 后，可以让 readiness 自动配置参与推进：

```powershell
python tools/prepare_detection_annotation_inputs.py --config config.local.json --execute --all-ready --include-readiness-wait
```

确认已经进入可录制测试局后，才允许实时录制步骤参与自动推进。工具会按顺序推进 `auto_configure_readiness`、`record_observations`、`export_cvat_frames`、`build_detection_dataset` 和 `summarize_detection_annotation_plan`，遇到窗口/HUD 等待或缺输入会停止并写出 `detection_annotation_input_prep.json`：

```powershell
python tools/prepare_detection_annotation_inputs.py --config config.local.json --execute --all-ready --include-readiness-wait --include-live-recording
```

需要让工具直接选择当前 ready 步骤时，使用 pipeline runner。默认只输出计划，不执行：

```powershell
python tools/run_pipeline_step.py
python tools/run_pipeline_step.py --step check_recording_readiness
```

确认该步骤符合当前测试场景后，再显式执行：

```powershell
python tools/run_pipeline_step.py --step check_recording_readiness --execute
```

当 `recording_readiness.json` 中 `ready=true` 后，pipeline 会自动把 A2 的录制步骤解锁：

```powershell
python tools/run_pipeline_step.py --agent A2
python tools/run_pipeline_step.py --step record_observations --execute
```

需要查看当前应分派给哪些 agent 时，生成 dispatch board：

```powershell
python tools/export_agent_dispatch.py --work-packages work_packages.json --briefings docs/agent_briefings/manifest.json --out docs/agent_dispatch.json
python tools/export_agent_status_report.py --out docs/agent_status_report.json --markdown docs/agent_status_report.md
```

需要把“子功能 -> agent -> 开源工具 -> 当前输入阻塞 -> 禁止自研项”放在一张表中时，生成架构执行地图：

```powershell
python tools/export_architecture_execution_map.py --out docs/architecture_execution_map.json --markdown docs/architecture_execution_map.md
```

需要查看每个子系统为什么优先选某个开源工具时，生成工具评分表：

```powershell
python tools/export_tool_selection_scorecard.py --matrix dependency_matrix.json --out docs/tool_selection_scorecard.json --markdown docs/tool_selection_scorecard.md
```

需要按依赖波次查看多个 agent 可以怎样并行推进时，生成执行计划：

```powershell
python tools/export_agent_execution_plan.py --out docs/agent_execution_plan.json --markdown docs/agent_execution_plan.md
```

需要把当前 runbook 转成可执行队列、区分 live readiness 和可并行依赖准备时：

```powershell
python tools/export_agent_execution_queue.py --out docs/agent_execution_queue.json --markdown docs/agent_execution_queue.md
```

需要按队列组统一计划/执行时，使用 queue runner。默认只输出计划：

```powershell
python tools/run_agent_execution_queue.py --group dependency_prepare
```

执行时必须显式选择组或 agent，避免把 live readiness 和依赖安装混在一次命令里：

```powershell
python tools/run_agent_execution_queue.py --group dependency_prepare --execute --refresh
python tools/run_agent_execution_queue.py --group live_readiness --execute --refresh
```

需要给当前状态生成每个 agent 的可执行 runbook 时：

```powershell
python tools/export_agent_runbook.py --out docs/agent_runbook.json --markdown docs/agent_runbook.md
```

需要按 runbook 自动选择当前 ready agent 时，使用 ready-agent runner。默认只输出计划，不执行：

```powershell
python tools/run_ready_agent.py
```

确认当前推荐动作符合测试场景后，再显式执行：

```powershell
python tools/run_ready_agent.py --execute
```

如果要查看某个等待中的 agent 为什么不能执行，可以只读查看它的推荐动作：

```powershell
python tools/run_ready_agent.py --agent A2 --allow-waiting
```

如果某个 agent 的 blocker 是缺少推荐开源库，runbook 会把它转换成依赖准备动作。默认仍只输出计划，不安装：

```powershell
python tools/run_ready_agent.py --agent A10
```

确认要安装该 agent 的推荐依赖后，再显式执行：

```powershell
python tools/run_ready_agent.py --agent A10 --execute
```

如果希望动作完成后立即刷新 dependency matrix、briefing、runbook 和 status report，加 `--refresh`：

```powershell
python tools/run_ready_agent.py --agent A10 --execute --refresh
```

需要给某个子 agent 分派完整上下文时，生成 handoff bundle：

```powershell
python tools/export_agent_handoffs.py --agent A10 --out docs/agent_handoffs
python tools/validate_agent_handoffs.py --manifest docs/agent_handoffs/manifest.json
```

每个 briefing 会包含该 agent 负责子系统的 `dependency_capabilities` 和 `dependency_install_actions`，用于判断推荐开源库当前是 ready、缺本机模块、缺项目输入，还是应延后；安装计划只给建议命令，不会自动安装。
`validate_agent_handoffs.py` 会校验这些 action：只有 `install_python_modules` 可以携带 `pip install ...`，`defer` 等非安装动作不能带安装命令。许可证字段只作为本地技术验证项目的参考元数据，不作为推进 blocker。

某个 agent 交付前可以先查看它自己的验收命令；默认只输出计划，不执行：

```powershell
python tools/run_agent_acceptance.py --agent A10
```

确认命令安全后再显式执行：

```powershell
python tools/run_agent_acceptance.py --agent A10 --execute
```

人工标注样本格式：

```json
{
  "samples": [
    {
      "image": "observations/screenshots/frame_000001.png",
      "field": "hero_level",
      "roi": [10, 20, 30, 40],
      "expected_text": "7",
      "visible": true
    }
  ]
}
```

预测文件格式：

```json
{
  "predictions": [
    {
      "id": "000000_hero_level",
      "text": "7",
      "confidence": 0.98
    }
  ]
}
```

## 运行

```powershell
python run.py --config config.local.json
```

默认输出类似：

```text
[dry_run] MOVE_CAMERA {'dx': 0, 'dy': 0}
```

要启用 Windows `SendInput`，先复制配置：

```powershell
Copy-Item config.example.json config.local.json
```

然后把 `input.backend` 改为 `sendinput`。建议先把 `safety.enabled` 保持为 `true`，并设置较低 `max_actions_per_second`。

## 策略映射

当前原型只实现保守规则：

- 血量低于阈值：撤退方向输入。
- 画面中心存在低血量敌对候选：尝试攻击移动。
- 默认：轻量巡航或无动作。

后续可以按这个顺序扩展：

1. 稳定识别 Dota 2 窗口、HUD 血蓝条、技能栏、物品栏和小地图 ROI。
2. 用 dry-run 日志验证 5-10 分钟本地机器人练习，确认观测不会把菜单、加载界面或商店界面误判为游戏状态。
3. 用录屏帧离线标注主视野单位、单位血条、技能冷却、鼠标目标。
4. 把 `mode_laning_generic.lua`、`mode_farm_generic.lua`、`team_desires.lua` 中的 desire 规则改写为依赖 `GameState` 的纯函数，并保留置信度门槛。
5. 只在本地测试环境打开真实输入后端。
