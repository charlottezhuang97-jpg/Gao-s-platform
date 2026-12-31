#!/usr/bin/env python3
"""
Package expo_manifest.json, processed images, and optional generated audio clips
into a single self-contained, zero-dependency interactive HTML file.
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict

TEMPLATE_PLACEHOLDER = "<!--__EXPO_DATA_JSON__-->"


def encode_data_url(path: Path, mime: str) -> str:
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def safe_json_for_script(obj: Any) -> str:
    """Serialize JSON safely for inline <script> embedding (prevents </script> injection)."""
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    return raw.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def encode_avatar_source(raw_src: str, manifest_parent: Path) -> str:
    """Encode an avatar image (data URL or local path) as a compact base64 data URL."""
    raw = (raw_src or "").strip()
    if not raw:
        return ""
    if raw.startswith("data:image/"):
        return raw
    avatar_path = (manifest_parent / raw).resolve()
    if not avatar_path.exists():
        return ""
    try:
        import io
        from PIL import Image
        with Image.open(avatar_path) as im:
            im = im.convert("RGB")
            if max(im.size) > 480:
                im.thumbnail((480, 480), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=86, optimize=True)
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            return f"data:image/jpeg;base64,{b64}"
    except Exception:
        mime = "image/png" if avatar_path.suffix.lower() == ".png" else "image/jpeg"
        return encode_data_url(avatar_path, mime)


def main() -> None:
    script_dir = Path(__file__).resolve().parent
    default_template = script_dir.parent / "resources" / "viewer_template.html"

    parser = argparse.ArgumentParser(description="Build single-file self-contained exhibition HTML.")
    parser.add_argument("--manifest", required=True, help="Path to expo_manifest.json")
    parser.add_argument("--processed-dir", required=True, help="Directory produced by process_photos.py")
    parser.add_argument("--audio-dir", default=None, help="Optional directory produced by generate_audio.py")
    parser.add_argument("--template", default=str(default_template), help="Path to viewer_template.html")
    parser.add_argument("--output", required=True, help="Output standalone HTML path")
    args = parser.parse_args()

    manifest_path = Path(args.manifest).resolve()
    processed_dir = Path(args.processed_dir).resolve()
    template_path = Path(args.template).resolve()
    output_path = Path(args.output).resolve()

    if not template_path.exists():
        sys.exit(f"ERROR: HTML template not found: {template_path}")

    index_path = processed_dir / "processed_index.json"
    if not index_path.exists():
        sys.exit(f"ERROR: processed_index.json not found in {processed_dir}. Run process_photos.py first.")

    with manifest_path.open("r", encoding="utf-8") as f:
        manifest = json.load(f)
    with index_path.open("r", encoding="utf-8") as f:
        proc_index = json.load(f).get("items", {})

    audio_items: Dict[str, Dict[str, str]] = {}
    audio_dir = Path(args.audio_dir).resolve() if args.audio_dir else None
    if audio_dir and (audio_dir / "audio_index.json").exists():
        with (audio_dir / "audio_index.json").open("r", encoding="utf-8") as f:
            audio_items = json.load(f).get("items", {})

    # Assemble payload
    photos_out = []
    rectified_count = 0
    heads_removed_count = 0
    redesigned_count = 0
    voice_segment_count = 0
    embedded_audio_count = 0

    for photo in manifest.get("photos", []):
        pid = photo["id"]
        if pid not in proc_index:
            sys.exit(f"ERROR: Photo id '{pid}' missing from processed_index.json.")
        pinfo = proc_index[pid]
        proc_path = processed_dir / pinfo["processed_file"]
        orig_path = processed_dir / pinfo["original_file"]
        thumb_path = processed_dir / pinfo["thumb_file"]

        badges = pinfo.get("badges", {})
        if badges.get("rectified"):
            rectified_count += 1
        if badges.get("heads_removed"):
            heads_removed_count += 1
        if badges.get("redesigned"):
            redesigned_count += 1

        segments_out = []
        for seg in photo.get("voice_segments", []) or []:
            seg_copy = {
                "id": seg.get("id", f"{pid}_s{len(segments_out)+1}"),
                "label": seg.get("label", "讲解片段"),
                "text": seg.get("text", ""),
                "audio_data_url": seg.get("audio_data_url") or "",
            }
            sid = seg_copy["id"]
            if not seg_copy["audio_data_url"] and audio_dir and sid in audio_items:
                ainfo = audio_items[sid]
                af = audio_dir / ainfo["file"]
                if af.exists() and af.stat().st_size > 2048:
                    seg_copy["audio_data_url"] = encode_data_url(af, ainfo.get("mime", "audio/mpeg"))
                    embedded_audio_count += 1
            segments_out.append(seg_copy)
            voice_segment_count += 1

        photos_out.append(
            {
                "id": pid,
                "title": photo.get("title", pid),
                "category": photo.get("category", "未分类"),
                "booth_or_speaker": photo.get("booth_or_speaker", ""),
                "shot_note": photo.get("shot_note", ""),
                "tags": photo.get("tags", []),
                "takeaways": photo.get("takeaways", []),
                "action_items": photo.get("action_items", []),
                "ocr_text": photo.get("ocr_text", ""),
                "narration_script": photo.get("narration_script", ""),
                "voice_segments": segments_out,
                "badges": badges,
                "processed_size": pinfo.get("processed_size", [1280, 720]),
                "original_size": pinfo.get("original_size", [1100, 720]),
                "processed_image": encode_data_url(proc_path, pinfo.get("processed_mime", "image/jpeg")),
                "original_image": encode_data_url(orig_path, "image/jpeg"),
                "thumb_image": encode_data_url(thumb_path, pinfo.get("thumb_mime", "image/jpeg")),
                "annotations": photo.get("initial_annotations", []),
            }
        )

    intro_audio_url = manifest.get("intro_audio_url") or ""
    if not intro_audio_url and audio_dir and "__intro__" in audio_items:
        ainfo = audio_items["__intro__"]
        af = audio_dir / ainfo["file"]
        if af.exists() and af.stat().st_size > 2048:
            intro_audio_url = encode_data_url(af, ainfo.get("mime", "audio/mpeg"))
            embedded_audio_count += 1

    avatars_out = []
    for entry in manifest.get("presenter_avatars") or []:
        if not isinstance(entry, dict):
            continue
        aid = (entry.get("id") or "").strip()
        label = (entry.get("label") or aid).strip()
        src = (entry.get("path") or entry.get("data_url") or "").strip()
        if not aid or not src:
            continue
        data_url = encode_avatar_source(src, manifest_path.parent)
        if data_url:
            avatars_out.append({"id": aid, "label": label, "data_url": data_url})

    requested_style = (manifest.get("default_avatar_style") or "").strip()
    active_avatar_style = ""
    presenter_avatar_url = ""
    if avatars_out:
        matched = next((a for a in avatars_out if a["id"] == requested_style), avatars_out[0])
        active_avatar_style = matched["id"]
        presenter_avatar_url = matched["data_url"]
    else:
        presenter_avatar_url = encode_avatar_source(manifest.get("presenter_avatar") or "", manifest_path.parent)

    nature_bg_url = ""
    nature_bg_path = template_path.parent / "nature_bg.jpg"
    if nature_bg_path.exists():
        nature_bg_url = encode_data_url(nature_bg_path, "image/jpeg")

    categories = manifest.get("categories") or sorted({p["category"] for p in photos_out})

    payload = {
        "schema_version": 3,
        "export_version": str(int(time.time() * 1000)),
        "brand_name": manifest.get("brand_name", "高老师的阶梯教室"),
        "folder_name": manifest.get("folder_name", ""),
        "expo_name": manifest.get("expo_name", "展会照片赋能分享"),
        "expo_date": manifest.get("expo_date", ""),
        "updated_at": manifest.get("updated_at") or time.strftime("%Y-%m-%d %H:%M"),
        "location": manifest.get("location", ""),
        "collector": manifest.get("collector", ""),
        "theme": manifest.get("default_theme", "sky"),
        "tech_color": manifest.get("default_tech_color", "purple"),
        "presenter_avatar": presenter_avatar_url,
        "presenter_avatars": avatars_out,
        "avatar_style": active_avatar_style,
        "nature_bg": nature_bg_url,
        "summary_headline": manifest.get("summary_headline", ""),
        "intro_narration": manifest.get("intro_narration", ""),
        "intro_audio_url": intro_audio_url,
        "categories": categories,
        "stats": {
            "total": len(photos_out),
            "rectified_count": rectified_count,
            "heads_removed_count": heads_removed_count,
            "redesigned_count": redesigned_count,
            "voice_segment_count": voice_segment_count,
            "embedded_audio_count": embedded_audio_count,
        },
        "executive_insights": manifest.get("executive_insights", []),
        "photos": photos_out,
    }

    template_html = template_path.read_text(encoding="utf-8")
    if TEMPLATE_PLACEHOLDER not in template_html:
        sys.exit(f"ERROR: Placeholder {TEMPLATE_PLACEHOLDER} not found in {template_path}")

    safe_json = safe_json_for_script(payload)
    final_html = template_html.replace(TEMPLATE_PLACEHOLDER, safe_json, 1)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(final_html, encoding="utf-8")

    size_bytes = output_path.stat().st_size
    size_str = f"{size_bytes / (1024 * 1024):.2f} MB" if size_bytes >= 1024 * 1024 else f"{size_bytes / 1024:.1f} KB"
    print(f"Built standalone HTML: {output_path} ({size_str})")
    print(
        f"  Photos: {len(photos_out)} | Rectified: {rectified_count} | "
        f"Heads removed: {heads_removed_count} | Redesigned: {redesigned_count} | "
        f"Voice segments: {voice_segment_count} | Embedded audio clips: {embedded_audio_count}"
    )


if __name__ == "__main__":
    main()
