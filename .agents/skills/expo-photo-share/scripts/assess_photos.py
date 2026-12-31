#!/usr/bin/env python3
"""
Pure-Python + Pillow local photo quality triage & duplicate detector for exhibition albums.
Helps an Agent automatically evaluate raw uploaded photos before processing:
  - Sharpness / blur detection (FIND_EDGES RMS energy)
  - Exposure / brightness assessment (dark / normal / overexposed)
  - Near-duplicate burst grouping (64-bit dHash + Hamming distance)
  - Recommends which photo to keep in each burst group (highest sharpness)

Zero external scientific dependencies (stdlib + Pillow only).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List

try:
    from PIL import Image, ImageFilter, ImageStat
except ImportError as exc:
    sys.exit(f"ERROR: Pillow (PIL) is required ({exc})")

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from process_photos import load_image_normalized  # noqa: E402

SUPPORTED_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}


def compute_dhash(img: Image.Image) -> int:
    """Compute a 64-bit difference hash (9x8 grayscale)."""
    small = img.convert("L").resize((9, 8), Image.Resampling.BILINEAR)
    px = list(small.getdata())
    bits = 0
    for row in range(8):
        off = row * 9
        for col in range(8):
            bits = (bits << 1) | (1 if px[off + col] > px[off + col + 1] else 0)
    return bits


def hamming_distance(a: int, b: int) -> int:
    return bin(a ^ b).count("1")


def compute_sharpness(img: Image.Image) -> float:
    """Edge energy RMS on a normalized 640px grayscale copy."""
    w, h = img.size
    longest = max(w, h)
    if longest > 640:
        scale = 640.0 / float(longest)
        work = img.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.BILINEAR)
    else:
        work = img
    gray = work.convert("L")
    edges = gray.filter(ImageFilter.FIND_EDGES)
    stat = ImageStat.Stat(edges)
    rms = stat.rms[0]
    return round(float(rms), 2)


def compute_brightness(img: Image.Image) -> float:
    gray = img.convert("L").resize((240, 240), Image.Resampling.BILINEAR)
    return round(float(ImageStat.Stat(gray).mean[0]), 1)


def assess_folder(input_dir: Path, dup_threshold: int = 8) -> Dict[str, Any]:
    files = sorted(
        p for p in input_dir.iterdir()
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTS
    )
    items: List[Dict[str, Any]] = []
    hashes: List[int] = []

    for f in files:
        try:
            img = load_image_normalized(f)
        except Exception as exc:
            items.append({
                "filename": f.name,
                "error": str(exc),
                "recommended_keep": False,
            })
            hashes.append(0)
            continue

        sharpness = compute_sharpness(img)
        brightness = compute_brightness(img)
        dhash = compute_dhash(img)
        w, h = img.size

        if sharpness >= 22.0:
            blur_flag = "sharp"
        elif sharpness >= 13.0:
            blur_flag = "soft"
        else:
            blur_flag = "blurry"

        if brightness < 58.0:
            exposure_flag = "dark"
        elif brightness > 218.0:
            exposure_flag = "overexposed"
        else:
            exposure_flag = "normal"

        items.append({
            "filename": f.name,
            "size": [w, h],
            "aspect_ratio": round(w / float(max(1, h)), 3),
            "sharpness_score": sharpness,
            "blur_flag": blur_flag,
            "brightness": brightness,
            "exposure_flag": exposure_flag,
            "dhash": f"{dhash:016x}",
            "duplicate_group": None,
            "recommended_keep": blur_flag != "blurry",
        })
        hashes.append(dhash)

    # Greedy near-duplicate burst grouping via Hamming distance
    valid_indices = [i for i, it in enumerate(items) if "error" not in it]
    group_id = 0
    for i in valid_indices:
        if items[i]["duplicate_group"] is not None:
            continue
        cluster = [i]
        for j in valid_indices:
            if j <= i or items[j]["duplicate_group"] is not None:
                continue
            if hamming_distance(hashes[i], hashes[j]) <= dup_threshold:
                cluster.append(j)
        if len(cluster) > 1:
            group_id += 1
            best_idx = max(cluster, key=lambda idx: items[idx]["sharpness_score"])
            for idx in cluster:
                items[idx]["duplicate_group"] = f"G{group_id}"
                items[idx]["recommended_keep"] = (idx == best_idx)

    summary = {
        "input_dir": str(input_dir),
        "total_photos": len(items),
        "sharp_count": sum(1 for x in items if x.get("blur_flag") == "sharp"),
        "soft_count": sum(1 for x in items if x.get("blur_flag") == "soft"),
        "blurry_count": sum(1 for x in items if x.get("blur_flag") == "blurry"),
        "duplicate_groups": group_id,
        "recommended_keep_count": sum(1 for x in items if x.get("recommended_keep")),
        "photos": items,
    }
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Assess exhibition photo sharpness, exposure, and burst duplicates.")
    parser.add_argument("--input-dir", required=True, help="Directory containing raw exhibition photos")
    parser.add_argument("--out", default=None, help="Optional JSON output path")
    parser.add_argument("--dup-threshold", type=int, default=8, help="dHash Hamming distance threshold (default 8)")
    args = parser.parse_args()

    input_dir = Path(args.input_dir).resolve()
    if not input_dir.is_dir():
        sys.exit(f"ERROR: Not a directory: {input_dir}")

    report = assess_folder(input_dir, dup_threshold=args.dup_threshold)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        out_path = Path(args.out).resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
        print(f"Assessment saved to {out_path} ({report['total_photos']} photos, {report['recommended_keep_count']} recommended to keep, {report['duplicate_groups']} duplicate groups)")
    else:
        print(text)


if __name__ == "__main__":
    main()
