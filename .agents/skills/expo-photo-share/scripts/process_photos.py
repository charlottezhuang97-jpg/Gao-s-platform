#!/usr/bin/env python3
"""
Pure-Python + Pillow exhibition photo processing pipeline.
Performs:
  1. HEIC conversion (via macOS sips) & EXIF orientation normalization
  2. Local head/occlusion erasure (directional clean-margin sampling + Laplace diffusion)
  3. 4-point projective perspective straightening (exact 8x8 Gaussian elimination)
  4. Optional crop
  5. Gentle slide/text clarity enhancement (autocontrast + contrast + unsharp mask)
  6. Generates processed, original, and thumbnail JPEGs plus processed_index.json

Zero external scientific dependencies (uses only Python stdlib + Pillow).
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

try:
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps
except ImportError as exc:
    sys.exit(f"ERROR: Pillow (PIL) is required. Install with `pip install pillow`. ({exc})")


def solve_linear_system(matrix: List[List[float]], rhs: List[float]) -> List[float]:
    """Solve Ax = b using Gaussian elimination with partial pivoting."""
    n = len(rhs)
    aug = [row[:] + [rhs[i]] for i, row in enumerate(matrix)]

    for col in range(n):
        pivot_row = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[pivot_row][col]) < 1e-12:
            raise ValueError("Singular matrix while solving perspective homography.")
        if pivot_row != col:
            aug[col], aug[pivot_row] = aug[pivot_row], aug[col]

        pivot = aug[col][col]
        for j in range(col, n + 1):
            aug[col][j] /= pivot

        for r in range(n):
            if r == col:
                continue
            factor = aug[r][col]
            if factor == 0.0:
                continue
            for j in range(col, n + 1):
                aug[r][j] -= factor * aug[col][j]

    return [aug[i][n] for i in range(n)]


def solve_homography_coeffs(
    src_pts: Sequence[Tuple[float, float]],
    dst_pts: Sequence[Tuple[float, float]],
) -> Tuple[float, ...]:
    """
    Solve coefficients (a, b, c, d, e, f, g, h) for Pillow Image.Transform.PERSPECTIVE.
    Maps (x, y) in dst_pts -> (u, v) in src_pts via:
        u = (a*x + b*y + c) / (g*x + h*y + 1)
        v = (d*x + e*y + f) / (g*x + h*y + 1)
    """
    matrix: List[List[float]] = []
    rhs: List[float] = []
    for (x, y), (u, v) in zip(dst_pts, src_pts):
        matrix.append([x, y, 1.0, 0.0, 0.0, 0.0, -u * x, -u * y])
        rhs.append(u)
        matrix.append([0.0, 0.0, 0.0, x, y, 1.0, -v * x, -v * y])
        rhs.append(v)
    return tuple(solve_linear_system(matrix, rhs))


def load_image_normalized(path: Path) -> Image.Image:
    """Load an image, converting HEIC/HEIF via macOS sips when needed, and apply EXIF rotation."""
    ext = path.suffix.lower()
    if ext in {".heic", ".heif"}:
        sips_bin = shutil.which("sips")
        if not sips_bin:
            raise RuntimeError(
                f"Cannot convert {path.name}: HEIC requires macOS `sips` utility."
            )
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
            tmp_path = Path(tmp.name)
        try:
            subprocess.run(
                [sips_bin, "-s", "format", "jpeg", str(path), "--out", str(tmp_path)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
            )
            with Image.open(tmp_path) as im:
                return ImageOps.exif_transpose(im).convert("RGB")
        finally:
            tmp_path.unlink(missing_ok=True)

    with Image.open(path) as im:
        return ImageOps.exif_transpose(im).convert("RGB")


def resize_max_dim(img: Image.Image, max_dim: int) -> Image.Image:
    w, h = img.size
    longest = max(w, h)
    if longest <= max_dim or max_dim <= 0:
        return img.copy()
    scale = max_dim / float(longest)
    new_size = (max(1, int(round(w * scale))), max(1, int(round(h * scale))))
    return img.resize(new_size, Image.Resampling.LANCZOS)


def warp_perspective(
    img: Image.Image,
    quad_norm: Sequence[Sequence[float]],
    aspect_ratio: Optional[float],
    max_dim: int,
) -> Image.Image:
    """Rectify skewed quadrilateral [TL, TR, BR, BL] (normalized 0..1) into a crisp rectangle."""
    iw, ih = img.size
    src_pts = [(float(p[0]) * iw, float(p[1]) * ih) for p in quad_norm]
    if len(src_pts) != 4:
        raise ValueError("processing.quad must contain exactly 4 corner points [TL, TR, BR, BL].")

    def dist(p1: Tuple[float, float], p2: Tuple[float, float]) -> float:
        return math.hypot(p1[0] - p2[0], p1[1] - p2[1])

    top_w = dist(src_pts[0], src_pts[1])
    bot_w = dist(src_pts[3], src_pts[2])
    left_h = dist(src_pts[0], src_pts[3])
    right_h = dist(src_pts[1], src_pts[2])

    base_w = max(top_w, bot_w, 64.0)
    base_h = max(left_h, right_h, 64.0)

    if aspect_ratio and aspect_ratio > 0:
        out_w = max(base_w, base_h * float(aspect_ratio))
        out_h = out_w / float(aspect_ratio)
    else:
        out_w = base_w
        out_h = base_h

    # Clamp output dimensions while preserving aspect ratio
    if max(out_w, out_h) > max_dim:
        scale = max_dim / max(out_w, out_h)
        out_w *= scale
        out_h *= scale

    # Ensure sufficient resolution even if source quad was small
    if max(out_w, out_h) < min(max_dim, 1280):
        upscale = min(1.6, min(max_dim, 1280) / max(out_w, out_h))
        out_w *= upscale
        out_h *= upscale

    W = max(64, int(round(out_w)))
    H = max(64, int(round(out_h)))
    dst_pts = [(0.0, 0.0), (float(W), 0.0), (float(W), float(H)), (0.0, float(H))]

    coeffs = solve_homography_coeffs(src_pts, dst_pts)
    warped = img.transform((W, H), Image.Transform.PERSPECTIVE, coeffs, Image.Resampling.BICUBIC)
    # Trim 3px outer border to remove residual antialiased shadow/backdrop fringes from oblique edges
    trim = 3
    if W > trim * 4 and H > trim * 4:
        warped = warped.crop((trim, trim, W - trim, H - trim))
    return warped


def build_erase_mask(size: Tuple[int, int], regions: Sequence[Dict[str, Any]]) -> Image.Image:
    """Create a binary mask (mode 'L') from normalized shape definitions."""
    w, h = size
    mask = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(mask)
    for reg in regions:
        rtype = reg.get("type", "ellipse")
        if rtype == "ellipse":
            cx = float(reg["cx"]) * w
            cy = float(reg["cy"]) * h
            rx = float(reg["rx"]) * w
            ry = float(reg["ry"]) * h
            draw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=255)
        elif rtype == "rect":
            x1 = float(reg["x1"]) * w
            y1 = float(reg["y1"]) * h
            x2 = float(reg["x2"]) * w
            y2 = float(reg["y2"]) * h
            draw.rectangle([x1, y1, x2, y2], fill=255)
        elif rtype == "poly":
            pts = [(float(p[0]) * w, float(p[1]) * h) for p in reg.get("points", [])]
            if len(pts) >= 3:
                draw.polygon(pts, fill=255)
    return mask


def inpaint_regions(img: Image.Image, regions: Sequence[Dict[str, Any]]) -> Image.Image:
    """
    Erase foreground occlusions (e.g., audience heads) using:
      1. Slight mask dilation to capture soft dark hair fringes.
      2. Clean-margin directional sampling (sampling 3px outside dilated mask).
      3. Inverse-distance weighted fill biased away from image bottom edge.
      4. 18 iterations of Gauss-Seidel Laplace diffusion inside masked bbox only.
      5. Feathered alpha blend back onto the image.
    Runs strictly on padded bounding boxes so pure-Python execution stays fast.
    """
    if not regions:
        return img

    w, h = img.size
    raw_mask = build_erase_mask((w, h), regions)
    if raw_mask.getbbox() is None:
        return img

    # Dilate mask (~4px radius) so blurred hair edges are fully included
    dilated_mask = raw_mask.filter(ImageFilter.MaxFilter(9))
    bbox = dilated_mask.getbbox()
    if bbox is None:
        return img

    # Process connected/overlapping regions individually by bbox or as one combined patch
    pad = 28
    bx0 = max(0, bbox[0] - pad)
    by0 = max(0, bbox[1] - pad)
    bx1 = min(w, bbox[2] + pad)
    by1 = min(h, bbox[3] + pad)

    patch_img = img.crop((bx0, by0, bx1, by1)).convert("RGB")
    patch_mask = dilated_mask.crop((bx0, by0, bx1, by1))
    pw, ph = patch_img.size

    # Downscale very large patches slightly during diffusion for speed while keeping edges soft
    scale = 1.0
    if pw * ph > 240_000:
        scale = math.sqrt(240_000.0 / float(pw * ph))
        sw = max(16, int(round(pw * scale)))
        sh = max(16, int(round(ph * scale)))
        work_img = patch_img.resize((sw, sh), Image.Resampling.BILINEAR)
        work_mask = patch_mask.resize((sw, sh), Image.Resampling.NEAREST)
    else:
        sw, sh = pw, ph
        work_img = patch_img.copy()
        work_mask = patch_mask.copy()

    px_rgb = work_img.load()
    px_m = work_mask.load()
    margin = 3

    # Build flat arrays for fast Gauss-Seidel iterations
    total = sw * sh
    r_buf = [0.0] * total
    g_buf = [0.0] * total
    b_buf = [0.0] * total
    is_masked = [False] * total
    masked_indices: List[int] = []

    for y in range(sh):
        row_off = y * sw
        for x in range(sw):
            idx = row_off + x
            cr, cg, cb = px_rgb[x, y]
            r_buf[idx] = float(cr)
            g_buf[idx] = float(cg)
            b_buf[idx] = float(cb)
            if px_m[x, y] > 127:
                is_masked[idx] = True
                masked_indices.append(idx)

    # Pre-compute an anti-text-stroke smoothed copy for clean boundary color sampling
    # so thin dark text strokes right next to an erased head do not smear into vertical streaks.
    sample_img = work_img.filter(ImageFilter.MedianFilter(5))
    sample_px = sample_img.load()
    sr_buf = [0.0] * total
    sg_buf = [0.0] * total
    sb_buf = [0.0] * total
    for y in range(sh):
        row_off = y * sw
        for x in range(sw):
            idx = row_off + x
            cr, cg, cb = sample_px[x, y]
            sr_buf[idx] = float(cr)
            sg_buf[idx] = float(cg)
            sb_buf[idx] = float(cb)

    # Check if the occlusion touches the bottom border (classic auditorium head)
    touches_bottom = (bbox[3] >= h - 6)

    # Directional clean-margin initialization
    for idx in masked_indices:
        y, x = divmod(idx, sw)
        ws = 0.0
        sr = sg = sb = 0.0

        # Directions: (dx, dy, weight_multiplier)
        dirs = (
            (0, -1, 1.5 if touches_bottom else 1.2),  # Up
            (-1, 0, 1.15),                             # Left
            (1, 0, 1.15),                              # Right
            (0, 1, 0.3 if touches_bottom else 1.1),    # Down
        )
        for dx, dy, mult in dirs:
            cx, cy = x + dx, y + dy
            dist_step = 1
            while 0 <= cx < sw and 0 <= cy < sh:
                if not is_masked[cy * sw + cx]:
                    mx = min(sw - 1, max(0, cx + dx * margin))
                    my = min(sh - 1, max(0, cy + dy * margin))
                    if is_masked[my * sw + mx]:
                        mx, my = cx, cy
                    wt = mult / float(dist_step + 1.5)
                    midx = my * sw + mx
                    sr += sr_buf[midx] * wt
                    sg += sg_buf[midx] * wt
                    sb += sb_buf[midx] * wt
                    ws += wt
                    break
                cx += dx
                cy += dy
                dist_step += 1

        if ws > 0.0:
            r_buf[idx] = sr / ws
            g_buf[idx] = sg / ws
            b_buf[idx] = sb / ws

    # Pin unmasked boundary pixels to smoothed background during diffusion to prevent streak bleed
    diff_r = r_buf[:]
    diff_g = g_buf[:]
    diff_b = b_buf[:]
    for idx in range(total):
        if not is_masked[idx]:
            diff_r[idx] = sr_buf[idx]
            diff_g[idx] = sg_buf[idx]
            diff_b[idx] = sb_buf[idx]

    # Gauss-Seidel Laplace diffusion (22 passes) for seamless gradient continuity
    for _ in range(22):
        for idx in masked_indices:
            y, x = divmod(idx, sw)
            cnt = 0.0
            sr = sg = sb = 0.0
            if x > 0:
                n = idx - 1
                sr += diff_r[n]; sg += diff_g[n]; sb += diff_b[n]; cnt += 1.0
            if x < sw - 1:
                n = idx + 1
                sr += diff_r[n]; sg += diff_g[n]; sb += diff_b[n]; cnt += 1.0
            if y > 0:
                n = idx - sw
                sr += diff_r[n]; sg += diff_g[n]; sb += diff_b[n]; cnt += 1.0
            if y < sh - 1:
                n = idx + sw
                sr += diff_r[n]; sg += diff_g[n]; sb += diff_b[n]; cnt += 1.0
            if cnt > 0.0:
                diff_r[idx] = sr / cnt
                diff_g[idx] = sg / cnt
                diff_b[idx] = sb / cnt

    # Write back diffused patch
    for idx in masked_indices:
        y, x = divmod(idx, sw)
        px_rgb[x, y] = (
            max(0, min(255, int(round(diff_r[idx])))),
            max(0, min(255, int(round(diff_g[idx])))),
            max(0, min(255, int(round(diff_b[idx])))),
        )

    if scale != 1.0:
        inpainted_patch = work_img.resize((pw, ph), Image.Resampling.BICUBIC)
    else:
        inpainted_patch = work_img

    # Slight soft feather along mask edge for invisible blending
    feather_mask = patch_mask.filter(ImageFilter.GaussianBlur(radius=2.5))
    out = img.copy()
    blended_patch = Image.composite(inpainted_patch, patch_img, feather_mask)
    out.paste(blended_patch, (bx0, by0))
    return out


def crop_normalized(img: Image.Image, crop_box: Sequence[float]) -> Image.Image:
    w, h = img.size
    x1 = max(0, min(w - 1, int(round(float(crop_box[0]) * w))))
    y1 = max(0, min(h - 1, int(round(float(crop_box[1]) * h))))
    x2 = max(x1 + 1, min(w, int(round(float(crop_box[2]) * w))))
    y2 = max(y1 + 1, min(h, int(round(float(crop_box[3]) * h))))
    return img.crop((x1, y1, x2, y2))


def enhance_slide(img: Image.Image) -> Image.Image:
    """Gentle readability enhancement for exhibition slides, posters, and tables."""
    out = ImageOps.autocontrast(img, cutoff=0.3)
    out = ImageEnhance.Contrast(out).enhance(1.06)
    out = out.filter(ImageFilter.UnsharpMask(radius=1.2, percent=110, threshold=3))
    return out


def parse_svg_size(svg_path: Path) -> Tuple[int, int]:
    """Extract [width, height] from an SVG viewBox or width/height attributes."""
    try:
        head = svg_path.read_text(encoding="utf-8", errors="ignore")[:4000]
        m = re.search(
            r'viewBox\s*=\s*["\']\s*[\d.\-]+\s+[\d.\-]+\s+([\d.]+)\s+([\d.]+)\s*["\']',
            head,
            flags=re.IGNORECASE,
        )
        if m:
            return max(1, int(round(float(m.group(1))))), max(1, int(round(float(m.group(2)))))
        mw = re.search(r'\bwidth\s*=\s*["\']\s*([\d.]+)', head, flags=re.IGNORECASE)
        mh = re.search(r'\bheight\s*=\s*["\']\s*([\d.]+)', head, flags=re.IGNORECASE)
        if mw and mh:
            return max(1, int(round(float(mw.group(1))))), max(1, int(round(float(mh.group(1)))))
    except Exception:
        pass
    return 1600, 900


def process_manifest(args: argparse.Namespace) -> None:
    manifest_path = Path(args.manifest).resolve()
    base_dir = Path(args.base_dir).resolve() if args.base_dir else manifest_path.parent
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    with manifest_path.open("r", encoding="utf-8") as f:
        manifest = json.load(f)

    photos = manifest.get("photos", [])
    index_items: Dict[str, Any] = {}
    t_start = time.time()

    for idx, photo in enumerate(photos, start=1):
        pid = photo["id"]
        src_path = base_dir / photo["filename"]
        if not src_path.exists():
            raise FileNotFoundError(f"Photo file not found: {src_path}")

        t0 = time.time()
        orig_img = load_image_normalized(src_path)
        proc_cfg = photo.get("processing", {}) or {}
        orig_out = resize_max_dim(orig_img, args.orig_max_dim)
        orig_file = out_dir / f"{pid}_original.jpg"
        orig_out.save(orig_file, "JPEG", quality=max(70, args.jpeg_quality - 6), optimize=True)

        # Track B: severely blurry photo replaced by unified whiteboard-style redesigned diagram/infographic
        redesigned_rel = (proc_cfg.get("redesigned_image") or "").strip()
        if redesigned_rel:
            redesign_path = base_dir / redesigned_rel
            if not redesign_path.exists():
                redesign_path = manifest_path.parent / redesigned_rel
            if not redesign_path.exists():
                raise FileNotFoundError(f"Redesigned image not found: {redesigned_rel}")

            if redesign_path.suffix.lower() == ".svg":
                proc_file = out_dir / f"{pid}_processed.svg"
                shutil.copyfile(redesign_path, proc_file)
                pw, ph = parse_svg_size(redesign_path)
                proc_size = [pw, ph]
                proc_mime = "image/svg+xml"
                thumb_file = proc_file
                thumb_mime = "image/svg+xml"
            else:
                red_img = load_image_normalized(redesign_path)
                red_img = resize_max_dim(red_img, args.max_dim)
                thumb_out = resize_max_dim(red_img, args.thumb_dim)
                proc_file = out_dir / f"{pid}_processed.jpg"
                thumb_file = out_dir / f"{pid}_thumb.jpg"
                red_img.save(proc_file, "JPEG", quality=args.jpeg_quality, optimize=True)
                thumb_out.save(thumb_file, "JPEG", quality=78, optimize=True)
                proc_size = list(red_img.size)
                proc_mime = "image/jpeg"
                thumb_mime = "image/jpeg"

            dt = time.time() - t0
            print(
                f"[{idx}/{len(photos)}] {pid} (白板重绘) "
                f"{orig_img.size[0]}x{orig_img.size[1]} -> {proc_size[0]}x{proc_size[1]} "
                f"in {dt:.2f}s"
            )
            index_items[pid] = {
                "id": pid,
                "processed_file": proc_file.name,
                "processed_mime": proc_mime,
                "original_file": orig_file.name,
                "thumb_file": thumb_file.name,
                "thumb_mime": thumb_mime,
                "processed_size": proc_size,
                "original_size": list(orig_out.size),
                "badges": {
                    "rectified": False,
                    "heads_removed": False,
                    "cropped": False,
                    "enhanced": False,
                    "redesigned": True,
                },
            }
            continue

        working = orig_img.copy()

        rectified = False
        heads_removed = False
        cropped = False
        enhanced = False

        erase_all = proc_cfg.get("erase_regions") or []
        erase_raw = [r for r in erase_all if r.get("space", "warped") == "raw"]
        erase_warped = [r for r in erase_all if r.get("space", "warped") != "raw"]

        if erase_raw:
            working = inpaint_regions(working, erase_raw)
            heads_removed = True

        quad = proc_cfg.get("quad")
        if quad and len(quad) == 4:
            aspect_ratio = proc_cfg.get("aspect_ratio")
            working = warp_perspective(working, quad, aspect_ratio, args.max_dim)
            rectified = True

        if erase_warped:
            working = inpaint_regions(working, erase_warped)
            heads_removed = True

        crop_box = proc_cfg.get("crop")
        if crop_box and len(crop_box) == 4:
            working = crop_normalized(working, crop_box)
            cropped = True

        working = resize_max_dim(working, args.max_dim)

        if proc_cfg.get("enhance", True):
            working = enhance_slide(working)
            enhanced = True

        thumb_out = resize_max_dim(working, args.thumb_dim)

        proc_file = out_dir / f"{pid}_processed.jpg"
        thumb_file = out_dir / f"{pid}_thumb.jpg"

        working.save(proc_file, "JPEG", quality=args.jpeg_quality, optimize=True)
        thumb_out.save(thumb_file, "JPEG", quality=78, optimize=True)

        dt = time.time() - t0
        flags = []
        if rectified:
            flags.append("拉正")
        if heads_removed:
            flags.append("消人头")
        if cropped:
            flags.append("裁剪")
        if enhanced:
            flags.append("增强")

        print(
            f"[{idx}/{len(photos)}] {pid} ({', '.join(flags) or '原样'}) "
            f"{orig_img.size[0]}x{orig_img.size[1]} -> {working.size[0]}x{working.size[1]} "
            f"in {dt:.2f}s"
        )

        index_items[pid] = {
            "id": pid,
            "processed_file": proc_file.name,
            "processed_mime": "image/jpeg",
            "original_file": orig_file.name,
            "thumb_file": thumb_file.name,
            "thumb_mime": "image/jpeg",
            "processed_size": list(working.size),
            "original_size": list(orig_out.size),
            "badges": {
                "rectified": rectified,
                "heads_removed": heads_removed,
                "cropped": cropped,
                "enhanced": enhanced,
                "redesigned": False,
            },
        }

    index_path = out_dir / "processed_index.json"
    with index_path.open("w", encoding="utf-8") as f:
        json.dump(
            {
                "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "items": index_items,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )

    print(f"Done: processed {len(photos)} photos in {time.time() - t_start:.2f}s -> {index_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Local exhibition photo processing pipeline.")
    parser.add_argument("--manifest", required=True, help="Path to expo_manifest.json")
    parser.add_argument("--base-dir", default=None, help="Base directory for raw photo filenames")
    parser.add_argument("--out-dir", required=True, help="Output directory for processed images")
    parser.add_argument("--max-dim", type=int, default=1500, help="Max dimension for processed JPEG")
    parser.add_argument("--orig-max-dim", type=int, default=1100, help="Max dimension for original comparison JPEG")
    parser.add_argument("--thumb-dim", type=int, default=420, help="Max dimension for thumbnail JPEG")
    parser.add_argument("--jpeg-quality", type=int, default=84, help="JPEG quality (1-95)")
    args = parser.parse_args()
    process_manifest(args)


if __name__ == "__main__":
    main()
