#!/usr/bin/env python3
"""
Optional build-time voiceover audio generator for expo_manifest.json.
Supports:
  - openai: Any OpenAI-compatible /v1/audio/speech endpoint (OpenAI, SiliconFlow, etc.)
  - edge-tts: Local `edge-tts` CLI if installed
  - macos-say: macOS `say` + `afconvert` to AAC (.m4a)

Verifies every generated audio file is > 2048 bytes to catch silent/sandboxed outputs cleanly.
Pure Python stdlib only.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Tuple

MIN_VALID_AUDIO_BYTES = 2048


def synth_openai(
    text: str,
    out_path: Path,
    api_base: str,
    api_key: str,
    model: str,
    voice: str,
) -> None:
    url = api_base.rstrip("/")
    if not url.endswith("/audio/speech"):
        url = f"{url}/audio/speech"

    payload = json.dumps(
        {
            "model": model,
            "voice": voice,
            "input": text,
            "response_format": "mp3",
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            audio_bytes = resp.read()
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="ignore")
        raise RuntimeError(f"TTS HTTP {exc.code}: {body[:300]}") from exc

    out_path.write_bytes(audio_bytes)


def synth_edge_tts(text: str, out_path: Path, voice: str) -> None:
    edge_bin = shutil.which("edge-tts")
    if not edge_bin:
        raise RuntimeError("`edge-tts` CLI not found. Install with `pip install edge-tts`.")
    subprocess.run(
        [edge_bin, "--voice", voice, "--text", text, "--write-media", str(out_path)],
        check=True,
    )


def synth_macos_say(text: str, out_path: Path, voice: str) -> None:
    say_bin = shutil.which("say")
    afconvert_bin = shutil.which("afconvert")
    if not say_bin or not afconvert_bin:
        raise RuntimeError("macOS `say` and `afconvert` are required for provider=macos-say.")

    with tempfile.NamedTemporaryFile(suffix=".aiff", delete=False) as tmp:
        aiff_path = Path(tmp.name)
    try:
        subprocess.run([say_bin, "-v", voice, "-o", str(aiff_path), text], check=True)
        if aiff_path.stat().st_size <= MIN_VALID_AUDIO_BYTES:
            raise RuntimeError(
                f"macOS `say` produced silent/empty audio ({aiff_path.stat().st_size} bytes). "
                "This commonly happens inside a restricted sandbox without audio daemon access."
            )
        subprocess.run(
            [afconvert_bin, "-f", "m4af", "-d", "aac", "-b", "48000", str(aiff_path), str(out_path)],
            check=True,
        )
    finally:
        aiff_path.unlink(missing_ok=True)


def collect_segments(manifest: Dict) -> List[Tuple[str, str]]:
    tasks: List[Tuple[str, str]] = []
    intro = (manifest.get("intro_narration") or "").strip()
    if intro:
        tasks.append(("__intro__", intro))

    for photo in manifest.get("photos", []):
        for seg in photo.get("voice_segments", []) or []:
            seg_id = (seg.get("id") or "").strip()
            text = (seg.get("text") or "").strip()
            if seg_id and text:
                tasks.append((seg_id, text))
    return tasks


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate segment voiceover audio for expo_manifest.json")
    parser.add_argument("--manifest", required=True, help="Path to expo_manifest.json")
    parser.add_argument("--out-dir", required=True, help="Directory to store generated audio clips")
    parser.add_argument(
        "--provider",
        choices=["openai", "edge-tts", "macos-say"],
        default="openai",
        help="TTS backend",
    )
    parser.add_argument("--api-base", default="https://api.openai.com/v1", help="OpenAI-compatible API base")
    parser.add_argument("--api-key", default=None, help="API key (falls back to OPENAI_API_KEY / TTS_API_KEY)")
    parser.add_argument("--model", default="tts-1", help="TTS model name for OpenAI-compatible API")
    parser.add_argument("--voice", default=None, help="Voice ID/name")
    args = parser.parse_args()

    manifest_path = Path(args.manifest).resolve()
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    with manifest_path.open("r", encoding="utf-8") as f:
        manifest = json.load(f)

    tasks = collect_segments(manifest)
    if not tasks:
        print("No narration segments found in manifest.")
        return

    api_key = args.api_key or os.environ.get("OPENAI_API_KEY") or os.environ.get("TTS_API_KEY") or ""
    if args.provider == "openai" and not api_key:
        sys.exit("ERROR: Provide --api-key or set OPENAI_API_KEY / TTS_API_KEY for provider=openai.")

    default_voice = {
        "openai": "nova",
        "edge-tts": "zh-CN-XiaoxiaoNeural",
        "macos-say": "Tingting",
    }[args.provider]
    voice = args.voice or default_voice
    ext = ".m4a" if args.provider == "macos-say" else ".mp3"
    mime = "audio/mp4" if args.provider == "macos-say" else "audio/mpeg"

    audio_map: Dict[str, Dict[str, str]] = {}
    succeeded = 0
    failed = 0

    for seg_id, text in tasks:
        out_file = out_dir / f"{seg_id}{ext}"
        try:
            if args.provider == "openai":
                synth_openai(text, out_file, args.api_base, api_key, args.model, voice)
            elif args.provider == "edge-tts":
                synth_edge_tts(text, out_file, voice)
            else:
                synth_macos_say(text, out_file, voice)

            size = out_file.stat().st_size if out_file.exists() else 0
            if size <= MIN_VALID_AUDIO_BYTES:
                out_file.unlink(missing_ok=True)
                raise RuntimeError(f"Generated file too small ({size} bytes), rejected as silent/invalid.")

            audio_map[seg_id] = {
                "file": out_file.name,
                "mime": mime,
                "size_bytes": str(size),
            }
            succeeded += 1
            print(f"[OK] {seg_id} -> {out_file.name} ({size / 1024:.1f} KB)")
        except Exception as exc:
            failed += 1
            print(f"[SKIP] {seg_id}: {exc}", file=sys.stderr)

    index_path = out_dir / "audio_index.json"
    with index_path.open("w", encoding="utf-8") as f:
        json.dump(
            {
                "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "provider": args.provider,
                "voice": voice,
                "items": audio_map,
            },
            f,
            ensure_ascii=False,
            indent=2,
        )

    print(f"Summary: {succeeded} generated, {failed} skipped -> {index_path}")
    if succeeded == 0 and failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
