---
name: expo-photo-share
description: >-
  Use this skill when the user wants to organize exhibition, conference, or trade-show photos into a single-file interactive HTML deck for team enablement. Handles photo quality triage against presentation standards, perspective straightening, foreground head/occlusion erasure via local algorithms, unified whiteboard-style diagram/chart/mindmap redesign for severely blurry photos, OCR text and key takeaway extraction, live annotation, theme/style switching, and AI segment voiceover narration.
---

# Expo Photo Share Skill

将展会/峰会/论坛现场拍回的照片整理为**单文件自包含、可离线打开、可切换风格、可现场划动标注、支持片段语音讲解**的 HTML 赋能分享包。采用**双轨制图像处理**：
- **轨道 A（常规可修复照片）**：纯本地算法执行透视拉正、消人头、智能裁剪、文字清晰度增强（零 AI 生图失真）；同时 HTML 内置手动修图工具。
- **轨道 B（严重模糊但高价值照片）**：提取文字结构、示意图、数据图表、思维导图等元素，按 [board_redesign_style.md](./references/board_redesign_style.md)（「开发者学习社区 · 讲解白板」统一风格）重构为高清赋能图（优先 `1600×900` 矢量 SVG），并保留原始模糊图供「对比原图」溯源。

## Prerequisites & Zero-Friction Auto-Bootstrap

- **一行指令多 Agent 通用**：支持在 **Codex / DeepSeek Harness / Gemini / Antigravity** 中直接用一句话触发（如「用 `expo-photo-share` 整理这些展会照片」）。
- **自动依赖自检**：执行脚本前先自动检测并按需静默安装 `Pillow`（唯一第三方依赖，**不依赖** `numpy` 或 `cv2`）：
  ```bash
  python3 -c "import PIL" 2>/dev/null || python3 -m pip install -q Pillow
  ```
- **支持两种照片输入方式**：
  1. 用户直接在聊天窗口发送/上传图片 → Agent 自动保存到 `<work_dir>/raw/`。
  2. 用户提供本地目录（如 `photos/raw/`）。
- macOS 可用自带 `sips` 自动转换 `.heic`/`.heif` 照片。
- 可选：`generate_audio.py` 支持通过 OpenAI 兼容 TTS API、`edge-tts` CLI 或 macOS `say` 预先生成片段语音；即便不预生成，HTML 内置的 3 引擎语音系统也支持浏览器离线朗读 + 在线填入 API 一键生成并嵌入 AI 语音。

## Workflow

1. **自动初筛相册照片（清晰度 / 曝光 / 连拍去重）**
   - 扫描用户上传的照片目录（支持 `.jpg`、`.jpeg`、`.png`、`.webp`、`.heic`、`.heif`），一键运行：
     ```bash
     python3 .agents/skills/expo-photo-share/scripts/assess_photos.py \
       --input-dir <path/to/raw_photos> \
       --out <path/to/assessment.json>
     ```
   - 自动评估每张照片的锐度（`sharp`/`soft`/`blurry`）、曝光（`dark`/`normal`/`overexposed`）和 64-bit dHash 连拍重复组（自动挑出最清晰的一张推荐保留）。
   - **真实照片质检提示**：LED 大屏点阵摩尔纹与截图图标会让量化锐度偏高，因此必须配合视觉逐张看图识别斜拍糊字、反光与截图 UI 杂物；半透明图标若直接压在重要文字/Logo 上，**不要强行扩散涂抹毁字**，改用裁剪边缘或走轨道 B 白板重绘。
   - 如果超过 20 张照片，可并发派发轻量子代理分批查看并汇总元数据。

2. **吐出《讲演标准初筛报告》并等待确认（核心门禁）**
   - 结合 `assessment.json` 量化指标与逐张看图结果，向用户/领导输出《讲演标准初筛报告》表格，涵盖 **6 项讲演标准维度**：
     1. 清晰度（文字是否可辨）
     2. 曝光（是否过曝/欠曝）
     3. 连拍重复组（推荐保留最佳帧）
     4. 透视倾斜程度（是否可拉正）
     5. 前排人头/前景遮挡位置（是否可清除）
     6. 信息价值密度（含结构/图表/结论值得讲演）
   - 每张图给出 **4 级处置建议**：
     - `✅ 直接达标`：可直接入稿并轻度增强
     - `🔧 精修后达标（轨道 A）`：通过本地 4 点拉正 / 消人头 / 增强救回
     - `🎨 建议按白板风格重绘（轨道 B）`：严重模糊/强反光但含关键文字结构、示意图、图表或思维导图，建议按 [board_redesign_style.md](./references/board_redesign_style.md) 统一重绘
     - `🗑️ 建议剔除`：严重糊片且无高价值信息、连拍重复副帧、废片
   - **暂停等待确认**：请用户确认保留/剔除清单、哪些照片走轨道 B 白板重绘、默认皮肤（`sky` 晴空流云 / `nature` 科技亲和 / `pixel` 讲义素笺 / `tech` 极光幻影 + 4 色炫彩：蓝/紫/橙/绿）及数字人讲解头像（如根目录 `leader_digital_human_sketch.png`），除非用户明确说明「跳过确认直接生成」。

3. **逐张识图、必要时白板重绘，并编写 `expo_manifest.json`**
   - 使用 `read_file` 查看确认保留的每张原始照片，按 [manifest_schema.md](./references/manifest_schema.md) 生成清单文件：
     - **内容提取**：准确的 `ocr_text`（保留关键数字与专有名词，模糊无法辨认处标注 `[待核对]`）、精炼的 `takeaways`（核心要点）、`action_items`（对团队的启发/行动建议）、`category`、`booth_or_speaker`、`tags`。
     - **整场总览与原创主题封面**：`summary_headline`、`executive_insights`（30 秒核心洞察并关联 `photo_ids`）、`intro_narration`（整场开场语音稿）；**必须为当前主题生成一张原创 1:1 3D 磨砂炫彩玻璃立体封面 `topic_cover.jpg` 并写入 `topic_cover_image`**（不要在总览首卡放领导头像，也**禁止套用固定圆柱模板只换中间小图标**，必须按展会主题雕塑全新 3D 主体！）。通用生图 Prompt 模板：`1:1 square minimalist 3D sculpture illustration in high-craft Apple/Ant-Design frosted iridescent glassmorphism on a pure clean off-white studio background (#F7F8FA) with soft ambient shadow. Subject: [根据本次展会主题设计的原创 3D 具象主体，如工业AI机械臂托举芯片魔方 / 超节点玻璃刀片算力集群 / 具身智能玻璃机器人], crafted from translucent frosted pearl-white acrylic glass and luminous glossy cobalt-blue/sky-blue gradient segments with subtle iridescent lavender-violet edge refraction. Generous breathing room, zero text, zero letters, zero watermarks.`
     - **片段语音稿**：为每张照片撰写 2–3 段口语化 `voice_segments`（如「核心解读」「关键数据亮点」「对我们的启发」），便于同事点按分段收听或用 AI 生成语音。
     - **轨道 A 几何与遮挡坐标**：
       - 若展板/PPT 明显倾斜，标注 `processing.quad`（归一化 `[0..1]` 的左上、右上、右下、左下 4 个角点）和建议的 `processing.aspect_ratio`（如 PPT 填 `1.778`，竖版海报填 `0.75`）。
       - 若底部/边缘有人头或杂物遮挡，标注 `processing.erase_regions`（指定 `space: "warped"` 或 `"raw"`）。
     - **轨道 B 模糊照片白板风格重绘**：
       - 严格遵循 [board_redesign_style.md](./references/board_redesign_style.md)（浅冰蓝白渐变点阵底 + 冰蓝/薰衣草/柔雾粉磨砂玻璃结构图与要点对照表），根据原图类型选择三列知识白板、架构拓扑图、流程时序图、指标图表或思维导图模板。
       - 优先生成高精 `1600×900` 自包含矢量 SVG（中文零乱码、数字精准）保存至 `redesigned/<id>.svg`；抽象概念可辅以规范中的 3D 磨砂玻璃无文字 Prompt。
       - 在 `expo_manifest.json` 对应条目填入 `"processing": { "redesigned_image": "redesigned/<id>.svg" }`，**保留原始 `filename`** 供 HTML「对比原图」核对。严禁编造原图不存在的数据或结论。

4. **运行双轨图像处理管线**
   ```bash
   python3 .agents/skills/expo-photo-share/scripts/process_photos.py \
     --manifest <path/to/expo_manifest.json> \
     --out-dir <path/to/processed>
   ```
   - 轨道 A 照片依次执行：EXIF 方向校正（HEIC 转 JPEG）→ 原始坐标消人头 → 4 点透视拉正 → 拉正后消人头 → 智能裁剪 → 文字清晰度增强。
   - 轨道 B 照片自动保留原图 `_original.jpg`，并将 `redesigned_image`（`.svg` 无损拷贝或光栅图缩放优化）作为主展示图，自动打上 `badges.redesigned = true`。
   - 输出 `processed_index.json`。

5. **视觉抽检精修 / 重绘前后对比**
   - 用 `read_file` 对比查看代表性照片的原始图与 `_processed.jpg` / `_processed.svg`。
   - 轨道 A 检查：文字是否清晰、边角是否拉平、人头遮挡是否消除干净且无黑边晕染。
   - 轨道 B 检查：文字/数字/连线是否忠实原图、模糊不确定处是否标注 `[待核对]`、配色圆角字体是否符合统一白板规范、无文字重叠裁切。
   - 若有偏差，微调 `expo_manifest.json` 或重绘 SVG 后重跑第 4 步。

6. **（可选）构建期预生成片段语音**
   - 若用户配置了 TTS API 或安装了 `edge-tts`，运行：
     ```bash
     python3 .agents/skills/expo-photo-share/scripts/generate_audio.py \
       --manifest <path/to/expo_manifest.json> \
       --out-dir <path/to/processed/audio> \
       --provider openai --voice alloy
     ```
   - 详见脚本 `--help`。输出会写入 `audio_index.json`，并自动校验音频文件非空（> 2 KB），避免静默空文件混入。

7. **自动归档并打包进统一单文件总库 `高老师划重点.html`**
   - 每次用户上传新一批新主题照片时，先自动创建独立归档目录 `topics/<YYYY-MM-DD>_<主题名称>/`（存放 `raw/`、`processed/`、`redesigned/`、`assessment.json`、`expo_manifest.json`），再执行：
   ```bash
   python3 .agents/skills/expo-photo-share/scripts/build_html.py \
     --manifest topics/<YYYY-MM-DD>_<主题名称>/expo_manifest.json \
     --processed-dir topics/<YYYY-MM-DD>_<主题名称>/processed \
     --append-to 高老师划重点.html \
     --output 高老师划重点.html
   ```
   - 首次尚无 `高老师划重点.html` 时直接省略 `--append-to` 即可创建；之后每次上传都会自动把新主题作为新的磨砂白玻璃文件夹追加到同一总库首页（同名 `folder_name` / `topic_id` 原位更新）。
   - 如果执行了第 6 步，增加 `--audio-dir <path/to/processed/audio>` 参数即可将语音一并内嵌为 base64。

8. **交付提示**
   - 告知用户该 HTML **零外部依赖、双击即开**，可直接通过微信/飞书/钉钉转发。
   - 提醒同事打开后可：
     - **打开先看主题文件夹首页**：顶部带搜索框，磨砂白玻璃文件夹内露出最多 3 张展会照片并带 2 枚主题装饰贴纸，下方居中显示「主题 + 修改时间」及灰色 `X 张展会照片` 标签（演示包文件夹名为 `示例数据`）；末尾固定 **`+ 新增展会主题`** 虚线卡片，点击可一键复制 **Skill 开场白** 回到 Agent 上传新照片并自动归档入同一总库 `高老师划重点.html`；点击任意文件夹进入对应 **`总览`**。
     - **极简顶栏（无 `总览 / 播放 / 精讲` 切换栏）**：主题文件夹首页左上角仅显示单行 **「领导头像 + `高老师划重点`」**（**悬浮头像**可点击直接切换 `简笔画` / `粒感插画`）；进入 **`总览` / `播放` / `精讲`** 后，左上角自动替换为 **`‹ 返回`** 按钮，逐级返回上一层。
     - **总览 → 播放 → 精讲**：在 **`总览`** **双击主题标题**可直接编辑，点击主色 **`进入演讲模式`** 直接进入 **`播放`**；点击「风格」一键切换 **4 套皮肤**（晴空流云 / 科技亲和 / 讲义素笺 / 极光幻影），切换至「极光幻影」后额外展开**蓝、紫、橙、绿 4 种炫彩配色**；右上角 **`导出分享`** 按钮始终保持黑底白字不随主题变色。
     - 在 **`播放`** 视图的进度条内置**关键节点**（悬浮任意节点可预览对应图片缩略图与标题，点击直接跳转）；进度条右侧点击 **`正视` / `侧视` / `全览`** 切换播放视角：正视大图居中展示；侧视呈立体书脊浏览，**点击选中的当前页保持与正视完全一致的全尺寸大图**，再点一次进入精讲标注；**全览**将所有图片缩小平铺（横竖图均完整不裁切），方便一眼通览全场，点任一卡片立即回到正视大图。
     - 在 **`精讲`** 视图中，**悬浮到图片右下角会出现小巧的「查看原图」按钮**（点击拉帘对比精修/重绘前后，不占底部栏空间）；底部悬浮 Dock 仅保留 `划重点`、`修图`（**4 点拉正、涂抹消人头、裁剪、增强**）、`语音`、`演讲`。
     - 在右侧「AI 片段语音讲解」中直接点击朗读、划词朗读，或在「AI 语音引擎配置」中填入 OpenAI 兼容接口密钥，一键生成并永久嵌入 AI 语音（**密钥绝不随 HTML 导出**）。
     - 点击「导出分享」将所有标注、标题编辑、风格选择、精修图和生成的 AI 语音打包分享给下一位同事。
