# AGENTS.md — 多 Agent 通用协作与执行准则（Codex / DeepSeek Harness / Gemini）

当用户在本仓库中用**哪怕一行自然语言**（例如「用这个 skill 整理这些展会照片」并附带图片或目录）要求**整理展会/峰会照片、筛选照片是否符合讲演标准、修复倾斜/人头遮挡、重构模糊照片、或生成可分享 HTML 赋能包**时，必须加载并严格遵循 [`.agents/skills/expo-photo-share/SKILL.md`](./.agents/skills/expo-photo-share/SKILL.md) 及其视觉重构规范 [`.agents/skills/expo-photo-share/references/board_redesign_style.md`](./.agents/skills/expo-photo-share/references/board_redesign_style.md)。

## 零门槛自动准备（兼容一行指令）

- **自动装依赖**：运行任何 Python 脚本前先自检 `python3 -c "import PIL" 2>/dev/null || python3 -m pip install -q Pillow`，**不要要求领导手动敲安装命令**。
- **双输入兼容**：用户既可以直接在聊天里粘贴/上传图片（Agent 自动落盘到 `<work_dir>/raw/`），也可以给出本地目录路径（如 `photos/raw/`）。

## 强制人机协同门禁（第 2 步）

除非用户在指令中明确要求「跳过确认直接生成」，否则**严禁跳过以下确认门禁**：

1. **先体检再动工**：扫描用户照片目录后，首先运行：
   ```bash
   python3 .agents/skills/expo-photo-share/scripts/assess_photos.py \
     --input-dir <raw_dir> \
     --out <work_dir>/assessment.json
   ```
2. **吐出《讲演标准初筛报告》**：结合量化指标与逐张看图结果，向用户输出清晰表格，包含：文件名、1 句主题、清晰度/曝光、连拍重复推荐、倾斜程度、人头/前景遮挡、文字可读性、以及 **4 级处置建议**：
   - `✅ 直接达标`
   - `🔧 精修后达标（轨道 A：本地拉正 / 消人头 / 增强）`
   - `🎨 建议按白板风格重绘（轨道 B：严重模糊但结构/图表/思维导图有价值）`
   - `🗑️ 建议剔除（严重糊片无信息 / 重复帧 / 过曝欠曝废片）`
3. **暂停等待确认**：请用户/领导确认保留与剔除清单、哪些严重模糊图走轨道 B 白板重绘、默认皮肤（`sky` / `nature` / `pixel` / `tech` + 5 色炫彩）及数字人头像（默认可复用 `leader_digital_human.png`），确认后再进入 `expo_manifest.json` 编排、`process_photos.py`、`build_html.py`。

## 硬性技术与安全边界

- **零重型依赖**：所有 Python 脚本仅允许使用标准库 + `Pillow`（兼容 Python 3.9），严禁引入 `numpy`、`cv2`、`scipy`。
- **双轨保真红线**：
  - 轨道 A 照片修复仅使用本地几何与扩散算法，不使用 AI 生图篡改真实照片内容。
  - 轨道 B 模糊图白板重绘严格遵循 `board_redesign_style.md`（浅冰蓝白渐变点阵底 + 柔光 3D 磨砂玻璃 / 矢量蓝紫粉结构图，优先输出 `1600×900` 矢量 `.svg`）；**严禁编造原图不存在的数据或结论**，看不清处标 `[待核对]`，并始终保留原图供「对比原图」。
- **单文件离线交付**：生成的 HTML 必须零外部 CDN `<script>`/`<link>` 依赖，双击即可离线打开。
- **密钥零泄露**：绝对不要把任何 OpenAI / TTS API Key 写入代码、清单或导出的 HTML 中。
- **真实照片质检经验**：
  - LED 大屏摩尔纹与截图图标会抬高量化锐度分数，因此**第 2 步必须结合视觉看图**识别斜拍糊字、反光和截图悬浮按钮。
  - 若半透明截图按钮或演讲人直接压在核心文字/Logo 上，**不要强行扩散涂抹毁掉文字**，应优先裁剪边缘、保留原文字，或对高价值模糊结构页改走轨道 B 白板重绘。
- **UI 锁定**：不要把「侧视」重新放回顶栏导航（顶栏固定为 `播放` / `精讲` / `总览`）；`正视 / 侧视 / 全览` 切换位于播放进度条右侧（侧视采用斜向等距堆叠并支持点击 `+` 展开看清，全览将全部图片缩小平铺通览）；顶栏左上角标题须保持双击可编辑；精讲页 `查看原图` 悬浮在图片右下角；界面不显示照片处理状态提示角标。
