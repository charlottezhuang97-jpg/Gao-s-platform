# 展会照片赋能分享工具（`expo-photo-share` Skill）

将参会同事拍回的展会/峰会照片，整理为一份**单文件自包含、零联网双击即开、可切换 4 套皮肤、带无五官粒感领导数字人讲解、支持现场划重点与 AI 片段语音讲解**的 HTML 赋能分享包。

- 📘 **完整使用指南与 Codex 指令模板**：[使用手册.md](./使用手册.md)
- 🤖 **Codex 自动加载规则**：[AGENTS.md](./AGENTS.md)
- 🧩 **Skill 定义**：[.agents/skills/expo-photo-share/SKILL.md](./.agents/skills/expo-photo-share/SKILL.md)
- 🎨 **模糊图「讲解白板」重绘规范**：[.agents/skills/expo-photo-share/references/board_redesign_style.md](./.agents/skills/expo-photo-share/references/board_redesign_style.md)

---

## 直接先看演示效果

双击打开根目录下的 [展会照片赋能分享_演示版.html](./展会照片赋能分享_演示版.html)（零外部依赖，发微信 / 飞书 / 钉钉双击即开）：

- **顶部极简设计**：
  - **左上角标题双击即可直接修改**（回车保存、`Esc` 取消，同步更新总览与导出文件名）。
  - 顶栏仅保留 3 个核心视图：**`播放` / `精讲` / `总览`**。
- **进度条旁「正视 / 侧视 / 全览」播放切换**：
  - **`正视`**：自适应比例无黑边 3D 大图播放。
  - **`侧视`**：斜向等距时间轴堆叠浏览（`Every:Second` 风格），**点击选中卡片上的「+」即可全尺寸清晰展开**，再点进入精讲标注。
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

## Codex 10 秒快速开始

把照片放进 `photos/raw/`，在仓库根目录启动 `codex` 并粘贴：

```text
请使用 expo-photo-share skill 整理 photos/raw/ 里的展会照片。
先运行 assess_photos.py 并逐张查看，吐出《讲演标准初筛报告》表格
（标明直接达标 / 轨道 A 精修 / 轨道 B 按讲解白板风格重绘 / 建议剔除），
暂停等我确认后再执行处理、提取要点与讲解稿，并打包为单文件 HTML。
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
