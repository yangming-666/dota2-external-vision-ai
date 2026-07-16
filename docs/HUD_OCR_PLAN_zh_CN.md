# HUD OCR ROI 与数据采样计划

本文档定义外部视觉 AI 原型中 HUD 数字 OCR 的目标范围、ROI 来源、数据采样流程、主要风险和后续任务拆分。该方案只使用屏幕截图，不读取 Dota 2 进程、内存或实时游戏数据。

## 目标数字

优先识别 HUD 中已经可见、且可由截图直接验证的数字信息：

- 英雄等级：底部 HUD 英雄头像或等级徽标附近的等级数字。
- 技能冷却数字：技能图标上的剩余冷却时间、可用充能等可见数字。
- 物品数量：物品栏内的使用次数、充能、叠加数量等。
- 血量和蓝量数字：血条、蓝条上显示的当前值和上限值。
- 金钱：HUD 中当前金币、可靠/非可靠金币在界面可见时的数字。

这些数字用于补齐当前仅靠比例、颜色或粗粒度 HUD 状态无法表达的信息。OCR 输出必须带置信度，并且不能直接绕过策略侧的安全门槛。

## OCR 引擎选择

优先评估 PaddleOCR 或 RapidOCR，Tesseract 只作为备用方案。

- PaddleOCR/RapidOCR 对小字号、压缩截图、UI 字体和带描边数字的适配空间更大，且更容易接入后续检测、裁剪和离线回归评估流程。
- RapidOCR 依赖更轻，适合作为默认本地原型；PaddleOCR 模型生态更完整，适合需要更强识别能力时切换。
- Tesseract 更适合高对比、规则排版的传统文档 OCR。Dota 2 HUD 数字常带描边、阴影、遮罩、透明背景和动态缩放，直接识别稳定性通常不足，因此只保留为无深度学习 OCR 运行环境下的备用实现。

OCR adapter 应提供统一接口，使不同 OCR 后端可以在相同 ROI 样本上做离线对比，不把具体引擎假设散落到感知逻辑里。当前 RapidOCR adapter 已按官方 Python 接口做懒加载，只有运行 `--engine rapidocr` 时才需要安装 `rapidocr onnxruntime`。

## ROI 来源

数字 ROI 不应依赖全屏固定坐标硬编码。基础流程是：

1. 先由 `vision_ai/hud_layout.py` 定位当前截图中的 HUD 主布局，例如底部状态栏、血条、蓝条、技能栏、物品栏、小地图和右下 HUD 区域。
2. 在已定位的 HUD 布局块内，按相对位置派生具体数字 ROI，例如等级 ROI、每个技能图标的冷却数字 ROI、每个物品槽的数量 ROI、血蓝数字 ROI 和金钱 ROI。
3. 每个派生 ROI 记录来源布局、相对坐标、实际像素坐标、截图尺寸和置信度，便于回放和回归定位。
4. 如果基础 HUD 布局未通过检测门槛，禁止继续产出高置信 OCR 数字，只保留调试样本。

这样做可以让 16:9、16:10、窗口化、不同 UI 缩放下的数字裁剪共享同一套布局先验，并把真实不稳定点暴露给 ROI extractor 的评估。

## 数据采样流程

HUD OCR 的样本从只读观测录制中产生：

1. 使用 `record_observations.py` 在本地机器人练习、回放或离线测试环境录制截图和观测 JSONL。
2. 从 `observations/screenshots/` 按固定间隔、状态变化或 OCR 失败候选抽帧，覆盖升级、技能冷却变化、物品购买/消耗、血蓝波动、金钱变化等场景。
3. 使用 `tools/seed_ocr_annotations.py --config config.local.json --image calibration_screenshot.png --out ocr_annotations.json` 从标定 HUD ROI 自动生成数字 ROI 标注草稿。
4. 人工补完 `ocr_annotations.json` 中每个样本的 `expected_text`、`visible` 和必要备注，至少记录字段名、ROI 坐标、期望文本、可见性、语言/UI 形态和是否被遮罩。
5. 使用 `tools/build_ocr_samples.py` 生成 `ocr_samples_v1` 回归样本清单，保存截图路径、ROI、期望数字、来源版本和人工校验状态。
6. 使用 `tools/export_ocr_predictions.py --engine rapidocr` 或其他 engine 导出 `ocr_predictions.json` 后，使用 `tools/evaluate_ocr_samples.py` 离线对比预测与人工期望，比较总体准确率、字段级准确率、漏预测和误识样例。
7. 在 OCR adapter、ROI extractor 或后处理逻辑变更后，重复同一批样本评估，避免只凭单张截图判断效果。

采样优先覆盖真实 HUD 状态，不优先追求大量相似帧。对策略影响大的字段，例如血量、蓝量、关键技能冷却和金钱，应单独统计误识风险。

## 主要风险

- 中文/英文 UI：不同语言可能改变标签、数字邻近文本、商店与观战界面排版。
- 描边字体：Dota 2 HUD 数字有描边、阴影和发光效果，小 ROI 裁剪后容易粘连或缺笔画。
- UI 缩放：分辨率、窗口模式、HUD 缩放和系统 DPI 会改变数字大小与相对位置。
- 冷却遮罩：技能和物品冷却会叠加暗色遮罩、环形进度、充能点和快捷键提示，可能干扰数字识别。
- 商店界面：商店打开时会覆盖或挤压 HUD 区域，金钱和物品相关 ROI 可能指向不同 UI。
- 观战 UI：回放、观战、自由视角和玩家视角 HUD 有额外面板，不能默认等同本地玩家 HUD。

这些风险应体现在回归样本标签和评估报告中。无法判定的 ROI 应输出低置信或拒识，而不是猜测数字。

## 安全边界

- 只读取屏幕截图和本项目生成的观测文件。
- 不读取 Dota 2 进程内存、句柄、网络包、日志或实时内部状态。
- 不注入 DLL，不 Hook 渲染或输入链路，不绕过反作弊。
- OCR 训练、标注和评估只基于用户主动录制的截图样本。
- OCR 结果只是感知输入，策略层仍必须遵守置信度和安全动作限制。

## 下一步任务拆分

- OCR adapter：定义统一 OCR 后端接口，接入 RapidOCR/PaddleOCR，并保留 Tesseract 备用实现边界。
- ROI extractor：基于 `hud_layout` 输出派生等级、技能、物品、血蓝和金钱数字 ROI，记录置信度与调试元数据。
- 当前初版：`vision_ai/hud_roi_extractor.py` 已提供基于 `HudLayout` 的启发式 ROI 派生，作为 OCR 样本和回归评估的稳定 schema；真实使用前仍需通过录制样本校准。
- 数字后处理：限制字符集、清洗常见误读、处理空值/拒识、解析当前值/上限值和冷却秒数。
- 当前初版：`tools/seed_ocr_annotations.py` 已能从标定 HUD ROI 和截图生成 `ocr_annotations_v1` 草稿；`tools/build_ocr_samples.py` 已能把人工标注转换成 `ocr_samples_v1`；`tools/export_ocr_predictions.py` 已能用统一 OCR reader 导出 `ocr_predictions_v1`；`tools/evaluate_ocr_samples.py` 已能对预测 JSON 输出总体准确率、字段级准确率、漏预测和误识样例。
- 回归评估：在真实样本上跑 RapidOCR 预测导出，补充拒识率、置信度分布和高风险字段误读分类。
