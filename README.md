# 展会照片赋能分享工具（`expo-photo-share` Skill）

将参会同事拍回的展会/峰会照片，整理为一份**单文件自包含、零联网双击即开、可切换 4 套皮肤、带双风格领导数字人讲解、支持现场划重点与 AI 片段语音讲解**的 HTML 赋能分享包。

- 📘 **完整使用指南与 Codex 指令模板**：[使用手册.md](./使用手册.md)
- 🤖 **Codex 自动加载规则**：[AGENTS.md](./AGENTS.md)
- 🧩 **Skill 定义**：[.agents/skills/expo-photo-share/SKILL.md](./.agents/skills/expo-photo-share/SKILL.md)
- 🎨 **模糊图「讲解白板」重绘规范**：[.agents/skills/expo-photo-share/references/board_redesign_style.md](./.agents/skills/expo-photo-share/references/board_redesign_style.md)

---

## 直接先看效果（含真实照片实测版）

- **🔥 真实峰会照片实测版**：双击打开 [鲲鹏峰会实测_赋能分享.html](./鲲鹏峰会实测_赋能分享.html)（`1.25 MB`，用 4 张真实网上找的鲲鹏峰会现场图实测跑通：**01/02 轨道 A 本地去截图按钮与裁剪**，**03/04 轨道 B 重绘为统一讲解白板 1600×900 矢量 SVG**，右下角悬浮「查看原图」可拉帘对比！）
- **内置合成演示版**：双击打开 [展会照片赋能分享_演示版.html](./展会照片赋能分享_演示版.html)（5 张完整展示拉正 + 消人头效果，零外部依赖，发微信 / 飞书 / 钉钉双击即开）

- **顶部极简设计**：
  - **左上角品牌区**：领导头像作主 Logo（随头像风格切换同步更新），右侧分两行显示 **`高老师的阶梯教室`** + **本次赋能分享主题**（主题**双击即可直接修改**，回车保存、`Esc` 取消）。
  - 顶栏仅保留 3 个核心视图（按「先总览 → 再播放 → 后精讲」顺序，默认进入 **`总览`**）：**`总览` / `播放` / `精讲`**。
  - 右上角 **`导出分享`** 按钮始终保持**黑底白字**，不随皮肤或极光配色变化。
- **进度条旁「正视 / 侧视 / 全览」播放切换**：
  - **`正视`**：自适应比例无黑边 3D 大图播放。
  - **`侧视`**：斜向等距时间轴堆叠浏览（`Every:Second` 风格），**点击选中卡片即可全尺寸清晰展开**，再点进入精讲标注。
  - **`全览`**：把所有图片缩小平铺（横竖图完整不裁切），一眼通览全场，点任一卡片即放大回到正视播放。
- **4 套定制皮肤 + 极光幻影 5 色炫彩**（顶栏线性图标「风格」）：
  - **晴空流云**（默认 `sky`）：晴空蓝白渐变 + 柔焦白云
  - **林间微光**（`nature`）：阳光绿草坡与巨朵白云实景背景 + 通透白玻璃
  - **点阵浮光**（`pixel`）：冰蓝点阵字符矩阵（`· / + / ×`）
  - **极光幻影**（`tech`）：纯黑流光弧线，选中后展开 **蓝 / 紫 / 橙 / 红 / 绿** 5 种炫彩配色
- **双风格领导数字人形象（在「风格」弹窗内一键切换）**：
  - **`简笔画`**（默认）：[leader_digital_human_sketch.png](./leader_digital_human_sketch.png)（基于领导工作头像重绘的清爽简笔画贴纸风）
  - **`粒感插画`**：[leader_digital_human.png](./leader_digital_human.png)（蓝紫/暖橙粉粒感无五官插画风）
  - 内嵌至播放器左侧与总览页，点击即可开口讲解本页并带呼吸光晕。
- **纯净阅读与悬浮「查看原图」**：界面不展示冗余的照片处理角标；在「精讲」视图将鼠标悬浮至图片右下角即可点击 **`查看原图`** 拉帘对比。
- **双轨制图像处理（修图 + 模糊图白板重构）**：
  - **轨道 A**：纯本地算法透视拉正、消人头、裁剪与文字清晰度增强（零 AI 生图失真）。
  - **轨道 B**：实在模糊但有价值的图表/示意图/思维导图页，按「开发者学习社区讲解白板」风格重绘为统一高清矢量图（支持 `.svg` 无损嵌入），保留原图供拉帘对比，模糊字显式标 `[待核对]`。

---

## 一行指令开始（Codex / DeepSeek Harness / Gemini 通用）

> 不用手动装 `Pillow`，也不用写长篇提示词——Agent 会按 Skill 自动检测依赖、识别你直接发过来的图片或本地文件夹。

- **带把关版（推荐）**：把照片发给 Agent，只说一句：
  ```text
  用 expo-photo-share skill 整理这些展会照片，先吐出讲演标准初筛报告，我确认后生成可分享 HTML。
  ```
- **极速一键版**：赶着开会不想确认，只说一句：
  ```text
  用 expo-photo-share skill 直接整理这些展会照片并生成可分享 HTML。
  ```

### 你（用户）只需要做 4 件事

1. **上传照片**：把手机/相册里的展会照片放进 `photos/raw/`（或在 Codex 里直接告诉它照片文件夹路径）
2. **检查初筛清单**：看 Codex 吐出的《讲演标准初筛报告》，回复一句确认「保留哪些、剔除哪些、哪张模糊的按白板重绘」
3. **打开 HTML 讲演**：等 Codex 生成完后，双击打开 `展会照片赋能分享.html`，直接切换皮肤/正侧全览、听数字人播报并划重点
4. **导出分享**：讲完点右上角「导出分享」，把带着你批注的新单文件 HTML 直接发到团队群

### 直接复制给 Codex 的指令（以下 6 步由 Codex 自动协作完成）

```text
请使用 expo-photo-share skill 整理 photos/raw/ 里的展会照片，严格按以下 6 个步骤执行：

【步骤 1 · 上传原始照片】读取 photos/raw/ 中的全部照片（支持 HEIC / JPG / PNG / WebP）。
【步骤 2 · 讲演标准初筛（暂停确认）】运行 assess_photos.py 并逐张看图，先吐出《讲演标准初筛报告》表格，明确标出每张图的 4 级建议（✅ 直接达标 / 🔧 轨道 A 本地精修 / 🎨 轨道 B 按讲解白板风格重绘 / 🗑️ 建议剔除），然后暂停等我确认。
【步骤 3 · 确认视觉与头像配置】根据我回复确认保留清单、白板重绘页、默认皮肤（默认晴空流云）与数字人头像风格（简笔画 leader_digital_human_sketch.png / 粒感插画 leader_digital_human.png）。
【步骤 4 · 双轨修图与白板重绘】轨道 A 用本地算法完成透视拉正、消人头、裁剪与增强；轨道 B 对严重模糊但高价值的图表/示意图/思维导图页，按 board_redesign_style.md 重绘为统一风格 1600×900 矢量 SVG（严禁编造数据，模糊处标 [待核对]，并保留原图对比）。
【步骤 5 · 知识提炼与讲稿撰写】为每张照片提取准确 OCR 原文、3–5 条核心要点、行动启发、总览 30 秒核心洞察及 2–3 段口语化语音讲解稿。
【步骤 6 · 单文件 HTML 打包交付】运行 build_html.py 打包输出可离线双击打开的 展会照片赋能分享.html，并在完成后给我处理摘要。
```

完整指令模板、6 步人机协同流程、快捷键速查与 FAQ 请见 [使用手册.md](./使用手册.md)。

---

## 命令行管线速查（纯 Python 3 标准库 + Pillow）

```bash
# 1. 自动初筛清晰度、曝光与连拍重复
python3 .agents/skills/expo-photo-share/scripts/assess_photos.py \
  --input-dir your_expo/raw \
  --out your_expo/assessment.json

# 2. 双轨图像处理（轨道 A 本地拉正/消人头/增强，轨道 B 嵌入白板重绘 SVG/PNG）
python3 .agents/skills/expo-photo-share/scripts/process_photos.py \
  --manifest your_expo/expo_manifest.json \
  --out-dir your_expo/processed

# 3. 打包单文件自包含 HTML
python3 .agents/skills/expo-photo-share/scripts/build_html.py \
  --manifest your_expo/expo_manifest.json \
  --processed-dir your_expo/processed \
  --output 展会照片赋能分享.html
```
