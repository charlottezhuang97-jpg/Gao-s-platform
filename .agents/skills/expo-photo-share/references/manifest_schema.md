# `expo_manifest.json` 数据结构规范

所有脚本（`process_photos.py`、`generate_audio.py`、`build_html.py`）和 HTML 查看器均以本清单为统一数据源。

## 顶层字段

```json
{
  "expo_name": "2026 工业 AI 与智能制造峰会",
  "folder_name": "示例数据",
  "expo_date": "2026-12-28",
  "updated_at": "2026-12-31 15:20",
  "location": "上海国家会展中心",
  "collector": "产品与市场部参会小组",
  "default_theme": "sky",
  "default_tech_color": "purple",
  "presenter_avatar": "leader_digital_human_sketch.png",
  "default_avatar_style": "sketch",
  "presenter_avatars": [
    { "id": "sketch", "label": "简笔画", "path": "leader_digital_human_sketch.png" },
    { "id": "risograph", "label": "粒感插画", "path": "leader_digital_human.png" }
  ],
  "summary_headline": "端侧推理成本一年下降 72%，2027 年将是工厂级大模型规模化落地窗口。",
  "intro_narration": "欢迎收听本次展会 30 秒速览……",
  "categories": ["主论坛趋势", "竞品参数", "技术架构", "出海策略", "现场实测"],
  "executive_insights": [
    {
      "title": "端侧大模型已跨过 ROI 临界点",
      "detail": "推理成本下降 72%，离线可用率达 99.9%，适合内网隔离工厂部署。",
      "photo_ids": ["p01", "p05"]
    }
  ],
  "photos": []
}
```

| 字段 | 类型 | 必填 | 说明 |
| :--- | :--- | :---: | :--- |
| `topic_id` | string | 否 | 主题文件夹唯一标识（用于 `build_html.py --append-to` 多主题合并时原位更新；留空时按 `folder_name` 自动生成） |
| `topic_cover_image` | string | 推荐 | 总览首卡左侧 **原创 3D 磨砂炫彩玻璃主题立体封面图**路径（如 `topic_cover.jpg`，1:1 正方形、无文字；仅复用材质光影，主体按主题重新雕刻，禁止只换小图标或放领导头像） |
| `expo_name` | string | 是 | 展会标题，也用于生成 `localStorage` 键名与导出文件名 |
| `folder_name` | string | 否 | 主题文件夹首页展示名称（如 `示例数据`）；留空时回退至 `expo_name` |
| `folder_stickers` | string[] | 否 | 可选文件夹正面 2 枚装饰贴纸 ID（留空时按主题关键词自动匹配）；可选值：`stamp-ai`、`stamp-compute`、`stamp-expo`、`stamp-cloud`、`diecut-chip`、`diecut-server`、`diecut-chart`、`diecut-globe` |
| `expo_date` | string | 否 | 日期字符串，展示在总览统计行 |
| `updated_at` | string | 否 | 修改时间（`YYYY-MM-DD HH:mm`），打包或本机编辑保存时自动更新 |
| `location` | string | 否 | 展会地点 |
| `collector` | string | 否 | 采集人/团队 |
| `default_theme` | string | 否 | 初始皮肤：`sky`（晴空流云，默认）/ `nature`（科技亲和）/ `pixel`（讲义素笺）/ `tech`（极光幻影） |
| `default_tech_color` | string | 否 | 极光幻影炫彩配色：`blue` / `purple`（默认）/ `orange` / `green` |
| `presenter_avatar` | string | 否 | 可选默认数字人讲解形象图片路径（或 data URL），打包时自动缩放内嵌 |
| `default_avatar_style` | string | 否 | 当配置了多款头像 `presenter_avatars` 时的默认样式 ID |
| `presenter_avatars` | object[] | 否 | 可选多款数字人头像列表 `[{ "id", "label", "path" }]`，悬浮点击左上角头像即可一键切换 |
| `summary_headline` | string | 否 | 总览页一句话核心结论 |
| `intro_narration` | string | 否 | 整场开场语音讲解稿 |
| `categories` | string[] | 否 | 分类列表（缺失时自动从 `photos` 汇总） |
| `executive_insights` | object[] | 否 | 总览页「30 秒核心洞察」卡片，`photo_ids` 用于点击跳转 |
| `photos` | object[] | 是 | 照片详情数组 |

---

## `photos[]` 单张照片字段

```json
{
  "id": "p01",
  "filename": "raw/01_端侧AI推理成本趋势_主论坛PPT.jpg",
  "title": "端侧 AI 推理成本趋势 · 主论坛 PPT",
  "category": "主论坛趋势",
  "booth_or_speaker": "主论坛 A 厅 · 某头部芯片 CTO 主题演讲",
  "shot_note": "右前观众席斜拍，底部有前排 2 位观众人头遮挡。",
  "tags": ["端侧AI", "降本", "延迟"],
  "takeaways": [
    "量化 + NPU 算子融合使单位推理成本较 2024 年下降 72%。"
  ],
  "action_items": [
    "Q1 启动离线质检小模型 POC，评估 8B 量化模型在工控机上的延迟。"
  ],
  "ocr_text": "识别出的完整文字……",
  "narration_script": "整页完整口语讲解稿……",
  "voice_segments": [
    {
      "id": "p01_s1",
      "label": "核心解读",
      "text": "这张主论坛核心 PPT 展示了……"
    }
  ],
  "processing": {
    "quad": [[0.14, 0.16], [0.89, 0.08], [0.91, 0.87], [0.11, 0.79]],
    "aspect_ratio": 1.778,
    "crop": null,
    "erase_regions": [
      { "type": "ellipse", "cx": 0.28, "cy": 0.94, "rx": 0.11, "ry": 0.13, "space": "warped" }
    ],
    "enhance": true,
    "redesigned_image": null
  },
  "initial_annotations": [
    {
      "id": "ann_1",
      "type": "highlighter",
      "color": "#FACC15",
      "width": 18,
      "points": [[0.08, 0.32], [0.34, 0.32]]
    },
    {
      "id": "ann_2",
      "type": "rect",
      "color": "#EF4444",
      "width": 4,
      "x1": 0.06,
      "y1": 0.24,
      "x2": 0.36,
      "y2": 0.48
    },
    {
      "id": "ann_3",
      "type": "note",
      "color": "#EF4444",
      "x": 0.36,
      "y": 0.25,
      "text": "重点关注：降幅超预期，可直接纳入 Q1 方案测算"
    }
  ]
}
```

### `processing` 处理参数说明

所有坐标均为归一化浮点数 `[0.0 .. 1.0]`：

- **`quad`**（可选）：原图上需要拉正的矩形 4 个角点，顺序固定为 **`[左上 TL, 右上 TR, 右下 BR, 左下 BL]`**。
- **`aspect_ratio`**（可选）：目标宽高比（如 `1.778` 对应 16:9，`1.333` 对应 4:3，`1.5` 对应 3:2，`0.75` 对应 3:4 竖版海报），用于消除大角度斜拍造成的横向压缩。
- **`crop`**（可选）：`[x1, y1, x2, y2]`，若无 `quad` 则对原图裁剪，若有 `quad` 则在拉正后裁剪。
- **`erase_regions`**（可选）：需要用本地扩散修复算法消除的人头/杂物区域数组：
  - `space`: `"raw"`（在拉正前的原图坐标上消除）或 `"warped"`（在拉正后的画面坐标上消除，推荐用于贴近底边的观众人头）。
  - 支持三种形状：
    - `{ "type": "ellipse", "cx": float, "cy": float, "rx": float, "ry": float, "space": "..." }`
    - `{ "type": "rect", "x1": float, "y1": float, "x2": float, "y2": float, "space": "..." }`
    - `{ "type": "poly", "points": [[x, y], ...], "space": "..." }`
- **`enhance`**（可选，默认 `true`）：开启后执行轻量自动色阶、对比度微调与 `UnsharpMask` 锐化，提高 PPT 与表格文字可读性。
- **`redesigned_image`**（可选，轨道 B 专用）：当原图**严重模糊/强反光/字迹过小**无法靠本地算法救回时，填按 [board_redesign_style.md](./board_redesign_style.md)（「开发者学习社区 · 讲解白板」统一风格）重构后的高清图片相对路径（支持 `.svg` / `.png` / `.jpg` / `.jpeg` / `.webp`）。管线会保留原图 `_original.jpg` 供「对比原图」溯源，并自动标记 `badges.redesigned = true`。`.svg` 会原样无损嵌入为 `image/svg+xml` 并从 `viewBox` 读取尺寸，保证中文和数字 100% 锐利精准。

### `voice_segments[]` 片段语音字段

- `id`（必填）：全局唯一片段 ID（如 `p01_s1`）。
- `label`（必填）：短标签（如 `核心解读`、`关键数据`、`落地建议`）。
- `text`（必填）：口语化讲解文本，HTML 内可直接修改、试听或用 AI 生成语音。
- `audio_data_url`（可选）：由 `build_html.py` 注入或浏览器内 AI TTS 生成后的 `data:audio/...;base64,...`。

### `initial_annotations[]` 初始标注对象

全部使用归一化 `[0..1]` 坐标，保证缩放、切屏、全屏演示时位置始终精准对齐：

- `highlighter` / `pen`: `{ id, type, color, width, points: [[x, y], ...] }`
- `rect` / `arrow`: `{ id, type, color, width, x1, y1, x2, y2 }`
- `note`: `{ id, type: "note", color, x, y, text }`
