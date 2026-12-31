#!/usr/bin/env python3
"""
Synthesize 5 realistic exhibition photos (with perspective skew, hall backgrounds,
and out-of-focus foreground audience heads/shoulders) + demo expo_manifest.json
so the user can immediately demonstrate the full expo-photo-share pipeline.

Pure Python stdlib + Pillow (uses macOS Chinese system fonts).
"""

from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path
from typing import List, Sequence, Tuple

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
except ImportError as exc:
    sys.exit(f"ERROR: Pillow is required ({exc})")

# Reuse homography solver from sibling script
SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from process_photos import solve_homography_coeffs  # noqa: E402


FONT_CANDIDATES = [
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/STHeiti Light.ttc",
]


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        p = Path(path)
        if not p.exists():
            continue
        # Try index 2 (W6 bold) for Hiragino Sans GB when bold requested
        indices = [2, 0] if bold and "Hiragino" in path else [0]
        for idx in indices:
            try:
                return ImageFont.truetype(str(p), size=size, index=idx)
            except Exception:
                continue
    raise RuntimeError("No Chinese system font could be loaded from FONT_CANDIDATES.")


def warp_into_scene(
    scene: Image.Image,
    poster: Image.Image,
    dst_quad_px: Sequence[Tuple[float, float]],
) -> Image.Image:
    """Forward-warp a flat slide/poster onto an exhibition scene at dst_quad_px [TL,TR,BR,BL]."""
    sw, sh = scene.size
    pw, ph = poster.size
    src_pts = [(0.0, 0.0), (float(pw), 0.0), (float(pw), float(ph)), (0.0, float(ph))]
    # Pillow PERSPECTIVE maps dst -> src
    coeffs = solve_homography_coeffs(src_pts, dst_quad_px)
    warped = poster.convert("RGBA").transform(
        (sw, sh), Image.Transform.PERSPECTIVE, coeffs, Image.Resampling.BICUBIC
    )
    mask = Image.new("L", (pw, ph), 255).transform(
        (sw, sh), Image.Transform.PERSPECTIVE, coeffs, Image.Resampling.BILINEAR
    )
    out = scene.convert("RGBA")
    # Soft outer frame border glow / drop shadow
    shadow = mask.filter(ImageFilter.GaussianBlur(10))
    shadow_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 120))
    out.paste(shadow_layer, (6, 8), shadow)
    out.paste(warped, (0, 0), mask)
    return out.convert("RGB")


def draw_auditorium_bg(size: Tuple[int, int], dark: bool = True, seed: int = 1) -> Image.Image:
    w, h = size
    rng = random.Random(seed)
    img = Image.new("RGB", size, (16, 20, 30) if dark else (216, 222, 232))
    draw = ImageDraw.Draw(img)

    if dark:
        # Subtle vertical stage curtain / spotlight gradient
        for y in range(h):
            t = y / float(h)
            r = int(14 + 18 * (1 - t))
            g = int(18 + 24 * (1 - t))
            b = int(30 + 38 * (1 - t))
            draw.line([(0, y), (w, y)], fill=(r, g, b))
        # Subtle hall ceiling spotlights
        for sx in (0.18, 0.5, 0.82):
            cx = int(w * sx)
            draw.ellipse([cx - 120, -60, cx + 120, 140], fill=(38, 48, 72))
        # Auditorium floor / distant booth lines
        for i in range(6):
            y = int(h * (0.76 + i * 0.04))
            draw.line([(0, y), (w, y)], fill=(22 + i * 2, 24 + i * 2, 34 + i * 2), width=2)
    else:
        # Bright exhibition hall wall + aluminum truss grid
        for y in range(h):
            t = y / float(h)
            v = int(228 - 44 * t)
            draw.line([(0, y), (w, y)], fill=(v - 4, v, v + 8))
        for x in range(0, w, 140):
            draw.line([(x, 0), (x, int(h * 0.78))], fill=(195, 202, 214), width=2)
        draw.rectangle([0, int(h * 0.80), w, h], fill=(110, 118, 130))
        for _ in range(10):
            bx = rng.randint(0, w - 80)
            draw.rectangle([bx, 0, bx + 48, 18], fill=(240, 244, 250))

    return img.filter(ImageFilter.GaussianBlur(1.5))


def draw_audience_head(
    scene: Image.Image,
    cx: float,
    cy: float,
    head_rx: float,
    head_ry: float,
    tone: Tuple[int, int, int] = (20, 18, 22),
) -> Image.Image:
    """Draw a realistic out-of-focus foreground spectator head & shoulders silhouette."""
    w, h = scene.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    sh_w = head_rx * 2.15
    sh_h = head_ry * 1.45
    # Shoulders
    d.ellipse(
        [cx - sh_w, cy + head_ry * 0.45, cx + sh_w, cy + head_ry * 0.45 + sh_h * 2],
        fill=(tone[0], tone[1], tone[2], 255),
    )
    # Neck
    d.rectangle(
        [cx - head_rx * 0.42, cy + head_ry * 0.3, cx + head_rx * 0.42, cy + head_ry * 1.1],
        fill=(tone[0] + 10, tone[1] + 6, tone[2] + 6, 255),
    )
    # Ears
    d.ellipse([cx - head_rx * 1.08, cy - head_ry * 0.15, cx - head_rx * 0.78, cy + head_ry * 0.25], fill=(tone[0] + 16, tone[1] + 10, tone[2] + 10, 255))
    d.ellipse([cx + head_rx * 0.78, cy - head_ry * 0.15, cx + head_rx * 1.08, cy + head_ry * 0.25], fill=(tone[0] + 16, tone[1] + 10, tone[2] + 10, 255))
    # Head
    d.ellipse([cx - head_rx, cy - head_ry, cx + head_rx, cy + head_ry], fill=(tone[0], tone[1], tone[2], 255))
    # Subtle top rim highlight from stage screen glow
    d.arc([cx - head_rx * 0.9, cy - head_ry * 0.95, cx + head_rx * 0.9, cy + head_ry * 0.5], 200, 340, fill=(90, 96, 118, 160), width=6)

    blurred = layer.filter(ImageFilter.GaussianBlur(3.2))
    out = scene.convert("RGBA")
    out.alpha_composite(blurred)
    return out.convert("RGB")


# ----------------------------------------------------------------------
# Slide / Board Flat Designs
# ----------------------------------------------------------------------
def make_slide_01() -> Image.Image:
    """16:9 Keynote Slide: Edge AI Inference Cost Trend."""
    W, H = 1280, 720
    img = Image.new("RGB", (W, H), (247, 250, 255))
    d = ImageDraw.Draw(img)

    # Top accent bar & header
    d.rectangle([0, 0, W, 10], fill=(37, 99, 235))
    d.rounded_rectangle([54, 40, 290, 76], radius=18, fill=(219, 234, 254))
    d.text((74, 47), "2026 工业 AI 峰会 · 主论坛", font=load_font(19, True), fill=(30, 64, 175))
    d.text((54, 96), "端侧大模型推理成本拐点：2026 实现规模化落地", font=load_font(40, True), fill=(15, 23, 42))
    d.text((54, 152), "数据来源：头部工业芯片联合基准测试（8B 量化模型 · 本地工控机实测）", font=load_font(20), fill=(100, 116, 139))

    # 3 KPI Cards
    cards = [
        ("单位推理成本", "-72%", "对比 2024 云端 API 基准", (37, 99, 235), (239, 246, 255)),
        ("首字响应延迟", "180 ms", "NPU 算子融合 + INT4 量化", (5, 150, 105), (236, 253, 245)),
        ("内网离线可用率", "99.9%", "无需外网，满足工厂合规隔离", (124, 58, 237), (245, 243, 255)),
    ]
    for i, (lbl, val, sub, fg, bg) in enumerate(cards):
        x0 = 54 + i * 396
        d.rounded_rectangle([x0, 206, x0 + 374, 344], radius=16, fill=bg, outline=fg, width=2)
        d.text((x0 + 26, 224), lbl, font=load_font(21, True), fill=(51, 65, 85))
        d.text((x0 + 26, 258), val, font=load_font(52, True), fill=fg)
        d.text((x0 + 26, 314), sub, font=load_font(16), fill=(71, 85, 105))

    # Bottom Bar Chart Box
    d.rounded_rectangle([54, 376, 800, 622], radius=16, fill=(255, 255, 255), outline=(226, 232, 240), width=2)
    d.text((82, 396), "每百万 Token 综合推理成本（元）", font=load_font(22, True), fill=(15, 23, 42))
    bars = [("2024 云端", 18.6, (148, 163, 184)), ("2025 混合", 9.8, (96, 165, 250)), ("2026 端侧 INT4", 5.2, (37, 99, 235))]
    base_y = 576
    for i, (yr, v, col) in enumerate(bars):
        bx = 130 + i * 215
        bh = int(v / 20.0 * 128)
        d.rounded_rectangle([bx, base_y - bh, bx + 115, base_y], radius=8, fill=col)
        d.text((bx + 26, base_y - bh - 30), f"¥{v:.1f}", font=load_font(21, True), fill=(15, 23, 42))
        d.text((bx - 6, base_y + 10), yr, font=load_font(19, True), fill=(51, 65, 85))

    # Right Key Note Box
    d.rounded_rectangle([830, 376, 1226, 622], radius=16, fill=(15, 23, 42))
    d.text((860, 400), "现场三大结论", font=load_font(24, True), fill=(96, 165, 250))
    bullets = [
        "1. 质检/客服等垂类任务",
        "   7B-8B 端侧模型已够用",
        "2. 功耗降至 35W 以内，可",
        "   直接塞进产线边缘盒",
        "3. 建议 2027 Q1 优先替换",
        "   高调用量外网接口",
    ]
    y = 446
    for line in bullets:
        d.text((860, y), line, font=load_font(20), fill=(241, 245, 249))
        y += 28

    # Bottom clean margin footer (so heads sit mostly at bottom edge)
    d.rectangle([0, 646, W, H], fill=(238, 242, 249))
    d.text((54, 668), "主讲人：陈致远 · 工业边缘计算事业部 CTO", font=load_font(18), fill=(71, 85, 105))
    d.text((1040, 668), "Slide 12 / 34", font=load_font(18, True), fill=(100, 116, 139))
    return img


def make_slide_02() -> Image.Image:
    """3:2 Booth Spec Comparison Board."""
    W, H = 1200, 800
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)

    d.rectangle([0, 0, W, 116], fill=(15, 23, 42))
    d.text((52, 26), "友商 Nova-X3 vs 主流方案 · 核心参数横向对比", font=load_font(36, True), fill=(255, 255, 255))
    d.text((52, 74), "B3 馆 08 号展位公开宣传展板 · 2026 年第四季度量产版", font=load_font(19), fill=(148, 163, 184))

    # Table Header
    cols = [52, 340, 620, 900, 1148]
    headers = ["核心指标", "友商 Nova-X3", "我方现有 V3.8", "行业均值"]
    d.rounded_rectangle([cols[0], 150, cols[4], 210], radius=10, fill=(37, 99, 235))
    for i, htxt in enumerate(headers):
        d.text((cols[i] + 18, 168), htxt, font=load_font(22, True), fill=(255, 255, 255))

    rows = [
        ("峰值 INT8 算力", "128 TOPS", "96 TOPS", "80 TOPS"),
        ("典型整机功耗", "42 W", "55 W", "68 W"),
        ("端到端检测延迟", "14 ms", "19 ms", "28 ms"),
        ("工业接口支持", "双 2.5G + PoE++", "双千兆 + RS485", "单千兆"),
        ("含税批量单价", "¥ 4,890", "¥ 5,200", "¥ 6,100"),
        ("质保与交付周期", "3 年 / 2 周", "2 年 / 3 周", "1 年 / 4 周"),
    ]
    for r_idx, row in enumerate(rows):
        y0 = 222 + r_idx * 72
        bg = (248, 250, 252) if r_idx % 2 == 0 else (255, 255, 255)
        d.rectangle([cols[0], y0, cols[4], y0 + 66], fill=bg, outline=(226, 232, 240), width=1)
        for c_idx, val in enumerate(row):
            col = (220, 38, 38) if (c_idx == 1 and r_idx in (0, 4)) else (15, 23, 42) if c_idx < 2 else (71, 85, 105)
            f = load_font(22, c_idx in (0, 1))
            d.text((cols[c_idx] + 18, y0 + 20), val, font=f, fill=col)

    # Bottom callout strip
    d.rounded_rectangle([52, 672, 1148, 742], radius=12, fill=(254, 243, 199), outline=(245, 158, 11), width=2)
    d.text((78, 694), "现场观察：Nova-X3 定价低 6%，但软件 SDK 仅支持 Python，缺少 C# 与老旧 PLC 协议适配。", font=load_font(21, True), fill=(146, 64, 14))
    return img


def make_slide_03() -> Image.Image:
    """3:4 Vertical Exhibition Poster: Embodied AI 4-Layer Architecture."""
    W, H = 900, 1200
    img = Image.new("RGB", (W, H), (245, 248, 252))
    d = ImageDraw.Draw(img)

    d.rectangle([0, 0, W, 178], fill=(15, 23, 42))
    d.rounded_rectangle([50, 32, 280, 68], radius=18, fill=(16, 185, 129))
    d.text((70, 39), "参考架构 · 技术海报", font=load_font(19, True), fill=(255, 255, 255))
    d.text((50, 82), "具身智能产线部署", font=load_font(44, True), fill=(255, 255, 255))
    d.text((50, 134), "四层解耦参考架构（2026 推荐标准）", font=load_font(24), fill=(148, 163, 184))

    layers = [
        ("04 · 工业场景应用层", "柔性装配  |  异常分拣  |  无人巡检", "面向工艺工程师的低代码编排台", (124, 58, 237), (245, 243, 255)),
        ("03 · 高精运动控制层", "力控闭环 1kHz  |  轨迹避障  |  双臂协同", "安全 PLC 急停联锁，毫秒级响应", (37, 99, 235), (239, 246, 255)),
        ("02 · 端云协同决策层", "端侧 VLA 小模型  |  云端长尾微调", "日常动作本地闭环，异常样本夜间回传", (5, 150, 105), (236, 253, 245)),
        ("01 · 多模态感知融合层", "3D 深度相机  |  触觉阵列  |  声纹监测", "硬件时间同步误差 < 0.5 ms", (217, 119, 6), (255, 251, 235)),
    ]

    for i, (title, mid, desc, fg, bg) in enumerate(layers):
        y0 = 224 + i * 204
        d.rounded_rectangle([54, y0, W - 54, y0 + 158], radius=18, fill=bg, outline=fg, width=3)
        d.rounded_rectangle([78, y0 + 22, 410, y0 + 62], radius=10, fill=fg)
        d.text((96, y0 + 29), title, font=load_font(23, True), fill=(255, 255, 255))
        d.text((82, y0 + 78), mid, font=load_font(25, True), fill=(15, 23, 42))
        d.text((82, y0 + 116), desc, font=load_font(20), fill=(71, 85, 105))
        if i < 3:
            # Upward arrow between layers
            ax = W // 2
            d.polygon([(ax - 18, y0 + 186), (ax + 18, y0 + 186), (ax, y0 + 164)], fill=(100, 116, 139))

    d.rectangle([0, 1068, W, H], fill=(226, 232, 240))
    d.text((54, 1094), "核心提示：传感器时间同步与力控安全联锁是落地最大卡点", font=load_font(21, True), fill=(30, 41, 59))
    d.text((54, 1132), "展区：C2 馆 具身智能联合实验室", font=load_font(18), fill=(71, 85, 105))
    return img


def make_slide_04() -> Image.Image:
    """16:9 Dark LED Screen: Roundtable Quotes on Overseas Pricing & Compliance."""
    W, H = 1280, 720
    img = Image.new("RGB", (W, H), (11, 18, 36))
    d = ImageDraw.Draw(img)

    # Subtle glowing header stripe
    d.rectangle([0, 0, W, 8], fill=(56, 189, 248))
    d.text((62, 42), "出海增长圆桌 · 欧洲与东南亚 B2B 定价四原则", font=load_font(38, True), fill=(248, 250, 252))
    d.text((62, 96), "圆桌嘉宾：前西门子亚太销售总监 / 某上市机器人出海 VP / 欧盟合规顾问", font=load_font(19), fill=(56, 189, 248))

    quotes = [
        ("01", "硬件保底价，软件按产线订阅", "欧洲客户愿意为持续良率改善付年费，单纯卖硬件毛利会被压到 22% 以下。", (56, 189, 248)),
        ("02", "东南亚先卖「交钥匙省人包」", "越南与泰国工厂更看重 6 个月内可见的人力替代与本地驻场维修响应。", (52, 211, 153)),
        ("03", "合规证书提前 9 个月启动", "CE 机械安全 + 欧盟数据本地化是入场门票，没有证书连 POC 门都进不去。", (251, 191, 36)),
        ("04", "渠道分成别超过 20% 但给足账期", "用 60-90 天信用证替代单纯降价，更易绑定当地头部集成商长期推单。", (192, 132, 252)),
    ]
    for i, (num, title, desc, col) in enumerate(quotes):
        gx = 62 + (i % 2) * 594
        gy = 152 + (i // 2) * 234
        d.rounded_rectangle([gx, gy, gx + 562, gy + 206], radius=16, fill=(20, 30, 56), outline=col, width=2)
        d.text((gx + 26, gy + 22), num, font=load_font(36, True), fill=col)
        d.text((gx + 96, gy + 28), title, font=load_font(26, True), fill=(248, 250, 252))
        # Wrap desc cleanly
        line1 = desc[:20]
        line2 = desc[20:]
        d.text((gx + 26, gy + 92), line1, font=load_font(21), fill=(203, 213, 225))
        if line2:
            d.text((gx + 26, gy + 128), line2, font=load_font(21), fill=(203, 213, 225))

    d.rectangle([0, 636, W, H], fill=(15, 23, 42))
    d.text((62, 658), "圆桌主持人总结：2027 出海不是卷低价，而是卷合规确定性与本地服务响应。", font=load_font(20, True), fill=(148, 163, 184))
    return img


def make_slide_05() -> Image.Image:
    """16:9 Booth Live-Demo Dashboard Monitor."""
    W, H = 1280, 720
    img = Image.new("RGB", (W, H), (242, 246, 250))
    d = ImageDraw.Draw(img)

    d.rectangle([0, 0, W, 86], fill=(6, 78, 59))
    d.text((48, 22), "产线视觉质检 V4.2 · 72 小时现场连续压测看板", font=load_font(32, True), fill=(255, 255, 255))
    d.rounded_rectangle([1010, 24, 1228, 62], radius=18, fill=(16, 185, 129))
    d.text((1036, 30), "● 运行稳定 72h+", font=load_font(19, True), fill=(255, 255, 255))

    kpis = [
        ("综合检出良率", "99.42%", "较上代 +1.15%", (5, 150, 105)),
        ("单件检测节拍", "1.8 s", "支持 2400 件/小时", (37, 99, 235)),
        ("关键漏检/误检率", "0.08%", "达到车规级标准", (217, 119, 6)),
        ("客户 ROI 回收", "4.5 月", "单线年省人工 ¥48 万", (124, 58, 237)),
    ]
    for i, (lbl, val, sub, col) in enumerate(kpis):
        x0 = 48 + i * 300
        d.rounded_rectangle([x0, 116, x0 + 282, 260], radius=14, fill=(255, 255, 255), outline=(226, 232, 240), width=2)
        d.rectangle([x0, 116, x0 + 8, 260], fill=col)
        d.text((x0 + 24, 134), lbl, font=load_font(19, True), fill=(71, 85, 105))
        d.text((x0 + 24, 168), val, font=load_font(44, True), fill=col)
        d.text((x0 + 24, 224), sub, font=load_font(16), fill=(100, 116, 139))

    # Trend chart area
    d.rounded_rectangle([48, 290, 1232, 650], radius=16, fill=(255, 255, 255), outline=(226, 232, 240), width=2)
    d.text((78, 314), "连续 12 班次综合良率稳定性曲线（目标红线 99.0%）", font=load_font(22, True), fill=(15, 23, 42))

    # Grid lines
    for g in range(5):
        gy = 376 + g * 54
        d.line([(92, gy), (1190, gy)], fill=(226, 232, 240), width=1)
    # Target line
    d.line([(92, 484), (1190, 484)], fill=(239, 68, 68), width=2)
    d.text((1040, 456), "目标 99.0%", font=load_font(16, True), fill=(220, 38, 38))

    pts_vals = [99.18, 99.26, 99.31, 99.22, 99.35, 99.40, 99.38, 99.45, 99.41, 99.47, 99.44, 99.42]
    pts = []
    for i, val in enumerate(pts_vals):
        px = 112 + i * 96
        py = 592 - int((val - 98.8) / 0.8 * 210)
        pts.append((px, py))
    d.line(pts, fill=(5, 150, 105), width=5)
    for i, (px, py) in enumerate(pts):
        d.ellipse([px - 7, py - 7, px + 7, py + 7], fill=(255, 255, 255), outline=(5, 150, 105), width=3)
        d.text((px - 18, 608), f"B{i+1}", font=load_font(15), fill=(100, 116, 139))

    d.text((48, 670), "备注：实测样本含铝壳划痕、焊点虚焊与偏位 3 类缺陷，光源抗环境眩光干扰能力显著提升。", font=load_font(18), fill=(71, 85, 105))
    return img


def main() -> None:
    workspace = Path(__file__).resolve().parents[4]  # .../展会照片分享
    demo_dir = workspace / "demo_photos"
    raw_dir = demo_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    # 1. Right-seat skewed keynote slide + 2 bottom foreground heads
    sw, sh = 1400, 960
    s1_quad = [(185, 158), (1252, 86), (1296, 818), (138, 748)]
    s1_bg = draw_auditorium_bg((sw, sh), dark=True, seed=11)
    s1_scene = warp_into_scene(s1_bg, make_slide_01(), s1_quad)
    s1_scene = draw_audience_head(s1_scene, cx=420, cy=818, head_rx=68, head_ry=72, tone=(22, 19, 24))
    s1_scene = draw_audience_head(s1_scene, cx=870, cy=848, head_rx=70, head_ry=74, tone=(28, 22, 24))
    s1_name = "01_端侧AI推理成本趋势_主论坛PPT.jpg"
    s1_scene.save(raw_dir / s1_name, "JPEG", quality=92)

    # 2. Left-angled booth comparison board + 1 head on lower right margin
    s2_quad = [(118, 92), (1216, 168), (1248, 812), (96, 872)]
    s2_bg = draw_auditorium_bg((sw, sh), dark=False, seed=22)
    s2_scene = warp_into_scene(s2_bg, make_slide_02(), s2_quad)
    s2_scene = draw_audience_head(s2_scene, cx=1030, cy=846, head_rx=66, head_ry=72, tone=(34, 28, 26))
    s2_name = "02_竞品X3核心参数对比展板.jpg"
    s2_scene.save(raw_dir / s2_name, "JPEG", quality=92)

    # 3. Tilted vertical exhibition poster + 2 spectators heads at bottom edge
    sw3, sh3 = 1120, 1280
    s3_quad = [(210, 74), (940, 128), (976, 1176), (176, 1138)]
    s3_bg = draw_auditorium_bg((sw3, sh3), dark=False, seed=33)
    s3_scene = warp_into_scene(s3_bg, make_slide_03(), s3_quad)
    s3_scene = draw_audience_head(s3_scene, cx=390, cy=1192, head_rx=66, head_ry=66, tone=(24, 22, 28))
    s3_scene = draw_audience_head(s3_scene, cx=735, cy=1198, head_rx=62, head_ry=64, tone=(30, 26, 26))
    s3_name = "03_具身智能四层技术架构海报.jpg"
    s3_scene.save(raw_dir / s3_name, "JPEG", quality=92)

    # 4. Mid-back auditorium wide dark screen + 3 audience heads across bottom
    s4_quad = [(170, 150), (1216, 198), (1234, 780), (154, 738)]
    s4_bg = draw_auditorium_bg((sw, sh), dark=True, seed=44)
    s4_scene = warp_into_scene(s4_bg, make_slide_04(), s4_quad)
    s4_scene = draw_audience_head(s4_scene, cx=360, cy=746, head_rx=62, head_ry=72, tone=(20, 18, 24))
    s4_scene = draw_audience_head(s4_scene, cx=690, cy=762, head_rx=68, head_ry=78, tone=(26, 22, 26))
    s4_scene = draw_audience_head(s4_scene, cx=1010, cy=776, head_rx=64, head_ry=74, tone=(22, 20, 22))
    s4_name = "04_圆桌论坛金句_出海定价与合规策略.jpg"
    s4_scene.save(raw_dir / s4_name, "JPEG", quality=92)

    # 5. Pure perspective straightening + booth clutter removal (no heads)
    s5_quad = [(164, 176), (1240, 108), (1268, 790), (130, 842)]
    s5_bg = draw_auditorium_bg((sw, sh), dark=False, seed=55)
    s5_scene = warp_into_scene(s5_bg, make_slide_05(), s5_quad)
    s5_name = "05_新品现场实测看板_能耗与良率.jpg"
    s5_scene.save(raw_dir / s5_name, "JPEG", quality=92)

    def norm_quad(q: Sequence[Tuple[float, float]], w: int, h: int) -> List[List[float]]:
        return [[round(x / w, 4), round(y / h, 4)] for x, y in q]

    manifest = {
        "expo_name": "2026 工业 AI 与智能制造峰会 · 赋能分享",
        "expo_date": "2026-12-28",
        "location": "上海国家会展中心（演示数据）",
        "collector": "产品与市场部参会小组",
        "default_theme": "sky",
        "default_tech_color": "purple",
        "presenter_avatar": "../leader_digital_human.png",
        "summary_headline": "端侧大模型推理成本一年下降 72%，2027 年将是工厂级 AI 质检与具身智能规模化落地的黄金窗口；出海需重点布局软件订阅与欧盟合规前置。",
        "intro_narration": "大家好，欢迎收听本次 2026 工业 AI 峰会的 30 秒快速赋能。我们从现场精选了 5 张最核心的照片，已完成自动拉正与人头消除。核心结论有三点：第一，端侧大模型推理成本下降 72%，离线工控机已跨过落地临界点；第二，友商 Nova-X3 硬件低价但缺少老旧 PLC 生态；第三，出海欧洲必须提前 9 个月布局合规认证。",
        "categories": ["主论坛趋势", "竞品参数", "技术架构", "出海策略", "现场实测"],
        "executive_insights": [
            {
                "title": "端侧大模型跨过 ROI 临界点",
                "detail": "INT4 量化 + NPU 融合使推理成本降至 2024 年的 28%，首字延迟 180ms、离线可用率 99.9%，最适合内网隔离工厂部署。",
                "photo_ids": ["p01", "p05"],
            },
            {
                "title": "友商 Nova-X3 价格激进但生态存在短板",
                "detail": "峰值算力高 33%、含税单价低 6%，但仅提供 Python SDK，缺少 C# 与老旧 PLC 协议适配，这是我方差异化抓手。",
                "photo_ids": ["p02"],
            },
            {
                "title": "出海欧洲需转向「软件订阅 + 合规前置」",
                "detail": "硬件保底价防毛利下滑，CE 机械安全与欧盟数据本地化需提前 9 个月启动，东南亚则优先主打 6 个月可见省人的交钥匙包。",
                "photo_ids": ["p04", "p03"],
            },
        ],
        "photos": [
            {
                "id": "p01",
                "filename": f"raw/{s1_name}",
                "title": "端侧 AI 推理成本趋势 · 主论坛 PPT",
                "category": "主论坛趋势",
                "booth_or_speaker": "主论坛 A 厅 · 陈致远（工业边缘计算事业部 CTO）",
                "shot_note": "右前观众席斜拍，底部有 2 位前排观众人头遮挡，已自动拉正并消除遮挡。",
                "tags": ["端侧AI", "降本72%", "离线部署"],
                "takeaways": [
                    "单位推理成本较 2024 云端 API 下降 72%（从 ¥18.6/百万 Token 降至 ¥5.2）。",
                    "首字响应延迟压至 180ms，内网离线可用率 99.9%，满足军工与半导体厂隔离要求。",
                    "7B-8B 量化模型功耗已压进 35W，可直接塞入产线边缘工控盒。",
                ],
                "action_items": [
                    "2027 Q1 启动离线质检小模型 POC，优先评估高调用量外网 API 替换收益。",
                ],
                "ocr_text": "2026 工业 AI 峰会 · 主论坛\n端侧大模型推理成本拐点：2026 实现规模化落地\n数据来源：头部工业芯片联合基准测试（8B 量化模型 · 本地工控机实测）\n单位推理成本：-72%（对比 2024 云端 API 基准）\n首字响应延迟：180 ms（NPU 算子融合 + INT4 量化）\n内网离线可用率：99.9%（无需外网，满足工厂合规隔离）\n每百万 Token 综合推理成本：2024 云端 ¥18.6 | 2025 混合 ¥9.8 | 2026 端侧 INT4 ¥5.2\n现场三大结论：1. 质检/客服垂类 7B-8B 已够用 2. 功耗降至 35W 以内 3. 建议 2027 Q1 优先替换外网接口",
                "voice_segments": [
                    {
                        "id": "p01_s1",
                        "label": "核心解读",
                        "text": "这张主论坛核心 PPT 揭示了一个关键拐点：2026 年端侧大模型的单位推理成本较两年前云端方案下降了百分之七十二，每百万 Token 只要五块二。",
                    },
                    {
                        "id": "p01_s2",
                        "label": "关键数据",
                        "text": "配合 INT4 量化和 NPU 算子融合，首字延迟只有 180 毫秒，而且离线可用率达到 99.9%，完全解决工厂不能连外网的痛点。",
                    },
                    {
                        "id": "p01_s3",
                        "label": "对我们的启发",
                        "text": "建议明年第一季度我们就拿高调用量的质检或客服场景做一次端侧小模型试点，把边缘盒功耗控制在 35 瓦以内。",
                    },
                ],
                "processing": {
                    "quad": norm_quad(s1_quad, sw, sh),
                    "aspect_ratio": 1.778,
                    "erase_regions": [
                        {"type": "ellipse", "cx": 0.275, "cy": 0.99, "rx": 0.088, "ry": 0.085, "space": "warped"},
                        {"type": "ellipse", "cx": 0.655, "cy": 0.99, "rx": 0.092, "ry": 0.085, "space": "warped"},
                    ],
                    "enhance": True,
                },
                "initial_annotations": [
                    {"id": "ann_p01_1", "type": "rect", "color": "#ef4444", "width": 4, "x1": 0.04, "y1": 0.28, "x2": 0.34, "y2": 0.48},
                    {"id": "ann_p01_2", "type": "highlighter", "color": "#facc15", "width": 20, "points": [[0.41, 0.72], [0.55, 0.72]]},
                    {"id": "ann_p01_3", "type": "note", "color": "#ef4444", "x": 0.33, "y": 0.29, "text": "核心亮点：降本幅度超预期，可直接放入 Q1 立项测算！"},
                ],
            },
            {
                "id": "p02",
                "filename": f"raw/{s2_name}",
                "title": "友商 Nova-X3 核心参数对比展板",
                "category": "竞品参数",
                "booth_or_speaker": "B3 馆 08 号展位公开宣传展板",
                "shot_note": "展位左侧斜拍，右下角有 1 位观众人头遮挡，已透视拉正并消除遮挡。",
                "tags": ["竞品分析", "Nova-X3", "定价对比"],
                "takeaways": [
                    "友商 Nova-X3 峰值算力达 128 TOPS（高于我方 V3.8 的 96 TOPS），整机功耗 42W。",
                    "含税批量单价 ¥4,890，比我方现有方案低约 6%，且承诺 2 周交付、3 年质保。",
                    "关键短板：SDK 仅支持 Python，暂不支持 C# 与传统 PLC 协议，老厂改造门槛高。",
                ],
                "action_items": [
                    "销售话术突出我方存量 PLC 协议兼容性与免重构成本优势。",
                    "硬件团队评估下代 V4 芯片是否补齐双 2.5G + PoE++ 接口。",
                ],
                "ocr_text": "友商 Nova-X3 vs 主流方案 · 核心参数横向对比\n峰值 INT8 算力：Nova-X3 128 TOPS | 我方 V3.8 96 TOPS | 行业均值 80 TOPS\n典型整机功耗：Nova-X3 42W | 我方 V3.8 55W | 行业均值 68W\n端到端检测延迟：Nova-X3 14ms | 我方 V3.8 19ms | 行业均值 28ms\n工业接口支持：Nova-X3 双 2.5G + PoE++ | 我方 V3.8 双千兆 + RS485 | 行业均值 单千兆\n含税批量单价：Nova-X3 ¥4,890 | 我方 V3.8 ¥5,200 | 行业均值 ¥6,100\n质保与交付周期：Nova-X3 3年/2周 | 我方 V3.8 2年/3周 | 行业均值 1年/4周\n现场观察：Nova-X3 定价低 6%，但软件 SDK 仅支持 Python，缺少 C# 与老旧 PLC 协议适配。",
                "voice_segments": [
                    {
                        "id": "p02_s1",
                        "label": "核心解读",
                        "text": "这张展板是友商 Nova-X3 的核心参数表。单纯看纸面硬件，它的算力达到 128 TOPS，单价四千八百九，比我们低了约百分之六。",
                    },
                    {
                        "id": "p02_s2",
                        "label": "突破口建议",
                        "text": "但我们现场确认过，它的 SDK 只支持 Python，缺少 C# 和老旧 PLC 协议适配。销售在打单时可以重点放大存量产线零改造接入的优势。",
                    },
                ],
                "processing": {
                    "quad": norm_quad(s2_quad, sw, sh),
                    "aspect_ratio": 1.5,
                    "erase_regions": [
                        {"type": "ellipse", "cx": 0.80, "cy": 0.985, "rx": 0.098, "ry": 0.088, "space": "warped"},
                    ],
                    "enhance": True,
                },
                "initial_annotations": [],
            },
            {
                "id": "p03",
                "filename": f"raw/{s3_name}",
                "title": "具身智能产线部署四层参考架构",
                "category": "技术架构",
                "booth_or_speaker": "C2 馆 · 具身智能联合实验室",
                "shot_note": "竖版海报仰拍倾斜，底边有 2 位观众人头侵入，已拉正并净空底边。",
                "tags": ["具身智能", "参考架构", "端云协同"],
                "takeaways": [
                    "标准解耦为 4 层：多模态感知融合 → 端云协同决策 → 高精运动控制 → 工业场景应用。",
                    "日常高频动作在端侧 VLA 小模型本地闭环，长尾异常样本夜间回传云端微调。",
                    "落地最大技术卡点是传感器硬件时间同步（误差需 < 0.5ms）及力控安全 PLC 联锁。",
                ],
                "action_items": [
                    "架构组对照四层边界梳理现有方案接口，将感知时间同步写入下版验收清单。",
                ],
                "ocr_text": "具身智能产线部署 四层解耦参考架构（2026 推荐标准）\n04 工业场景应用层：柔性装配 | 异常分拣 | 无人巡检（低代码编排台）\n03 高精运动控制层：力控闭环 1kHz | 轨迹避障 | 双臂协同（安全 PLC 急停联锁）\n02 端云协同决策层：端侧 VLA 小模型 | 云端长尾微调（异常样本夜间回传）\n01 多模态感知融合层：3D 深度相机 | 触觉阵列 | 声纹监测（硬件时间同步误差 < 0.5ms）\n核心提示：传感器时间同步与力控安全联锁是落地最大卡点",
                "voice_segments": [
                    {
                        "id": "p03_s1",
                        "label": "架构总览",
                        "text": "这张竖版海报给出了具身智能进厂的四层标准架构，从下到上依次是感知融合、端云决策、高精运动控制和工业应用层。",
                    },
                    {
                        "id": "p03_s2",
                        "label": "落地卡点",
                        "text": "最值得研发同学留意的是两条硬指标：感知端时间同步误差必须小于零点五毫秒，控制端要做好一千赫兹级力控闭环和安全急停联锁。",
                    },
                ],
                "processing": {
                    "quad": norm_quad(s3_quad, sw3, sh3),
                    "aspect_ratio": 0.75,
                    "erase_regions": [
                        {"type": "ellipse", "cx": 0.28, "cy": 0.99, "rx": 0.12, "ry": 0.068, "space": "warped"},
                        {"type": "ellipse", "cx": 0.71, "cy": 0.99, "rx": 0.115, "ry": 0.068, "space": "warped"},
                    ],
                    "enhance": True,
                },
                "initial_annotations": [],
            },
            {
                "id": "p04",
                "filename": f"raw/{s4_name}",
                "title": "圆桌论坛金句 · 出海定价与合规策略",
                "category": "出海策略",
                "booth_or_speaker": "国际论坛 B 厅 · 出海增长圆桌",
                "shot_note": "会场后排远距离斜拍，底部有 3 位观众人头遮挡，已透视矫正并消除杂物。",
                "tags": ["出海", "欧洲合规", "东南亚", "定价"],
                "takeaways": [
                    "欧洲市场坚持「硬件保底价 + 软件按产线订阅」，避免纯卖硬件毛利跌破 22%。",
                    "东南亚工厂更看重 6 个月可见的人力替代与本地驻场维修，宜推交钥匙省人包。",
                    "CE 机械安全 + 欧盟数据本地化必须提前 9 个月启动，否则无法进入客户 POC。",
                ],
                "action_items": [
                    "市场部联合法务启动 CE 与欧盟数据本地化评估排期。",
                    "渠道政策设计 60–90 天信用证替代单纯降价，绑定区域头部集成商。",
                ],
                "ocr_text": "出海增长圆桌 · 欧洲与东南亚 B2B 定价四原则\n01 硬件保底价，软件按产线订阅：欧洲客户愿意为持续良率改善付年费，单纯卖硬件毛利会被压到 22% 以下。\n02 东南亚先卖「交钥匙省人包」：越南与泰国工厂更看重 6 个月内可见的人力替代与本地驻场维修响应。\n03 合规证书提前 9 个月启动：CE 机械安全 + 欧盟数据本地化是入场门票，没有证书连 POC 门都进不去。\n04 渠道分成别超过 20% 但给足账期：用 60-90 天信用证替代单纯降价，更易绑定当地头部集成商长期推单。",
                "voice_segments": [
                    {
                        "id": "p04_s1",
                        "label": "定价原则",
                        "text": "出海圆桌的四条金句非常实在：去欧洲千万别只卖硬件，要走硬件保底加软件按产线订阅；去东南亚则主打六个月回本的交钥匙省人包。",
                    },
                    {
                        "id": "p04_s2",
                        "label": "合规提醒",
                        "text": "最关键的是合规前置，CE 机械安全和欧盟数据本地化一定要提前九个月启动，不然连客户的 POC 大门都进不去。",
                    },
                ],
                "processing": {
                    "quad": norm_quad(s4_quad, sw, sh),
                    "aspect_ratio": 1.778,
                    "erase_regions": [
                        {"type": "ellipse", "cx": 0.20, "cy": 0.97, "rx": 0.095, "ry": 0.10, "space": "warped"},
                        {"type": "ellipse", "cx": 0.505, "cy": 0.97, "rx": 0.098, "ry": 0.10, "space": "warped"},
                        {"type": "ellipse", "cx": 0.80, "cy": 0.97, "rx": 0.095, "ry": 0.10, "space": "warped"},
                    ],
                    "enhance": True,
                },
                "initial_annotations": [],
            },
            {
                "id": "p05",
                "filename": f"raw/{s5_name}",
                "title": "产线视觉质检 V4.2 现场压测看板",
                "category": "现场实测",
                "booth_or_speaker": "D1 馆 现场实机演示区",
                "shot_note": "侧角度拍摄演示屏，四周展位背景杂乱，已拉正并裁剪聚焦核心看板数据。",
                "tags": ["视觉质检", "良率99.42%", "ROI"],
                "takeaways": [
                    "连续运行 72 小时稳定无漂移：综合检出良率 99.42%（高于 99.0% 目标红线）。",
                    "单件检测节拍 1.8 秒（约 2400 件/小时），关键漏检/误检率压至 0.08%。",
                    "单线年省人工 ¥48 万，客户平均 ROI 回收周期仅 4.5 个月。",
                ],
                "action_items": [
                    "将本看板作为售前标杆案例页，用于汽配/3C 铝壳客户沟通。",
                ],
                "ocr_text": "产线视觉质检 V4.2 · 72 小时现场连续压测看板\n综合检出良率：99.42%（较上代 +1.15%）\n单件检测节拍：1.8 s（支持 2400 件/小时）\n关键漏检/误检率：0.08%（达到车规级标准）\n客户 ROI 回收：4.5 月（单线年省人工 ¥48 万）\n连续 12 班次稳定保持在 99.0% 目标红线以上。\n备注：实测样本含铝壳划痕、焊点虚焊与偏位 3 类缺陷，光源抗环境眩光能力显著提升。",
                "voice_segments": [
                    {
                        "id": "p05_s1",
                        "label": "实测亮点",
                        "text": "最后这张是现场 72 小时连续压测看板：视觉质检 V4.2 综合良率达到 99.42%，漏检率只有千分之零点八，单件节拍一点八秒。",
                    },
                    {
                        "id": "p05_s2",
                        "label": "商业价值",
                        "text": "折算下来一条产线一年能省四十八万人工成本，四点五个月就能收回投资，非常适合售前团队直接拿去给汽配和 3C 客户讲案例。",
                    },
                ],
                "processing": {
                    "quad": norm_quad(s5_quad, sw, sh),
                    "aspect_ratio": 1.778,
                    "erase_regions": [],
                    "enhance": True,
                },
                "initial_annotations": [],
            },
        ],
    }

    manifest_path = demo_dir / "expo_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Generated 5 demo raw photos in {raw_dir}")
    print(f"Wrote manifest: {manifest_path}")


if __name__ == "__main__":
    main()
