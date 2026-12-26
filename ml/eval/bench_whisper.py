#!/usr/bin/env python3
"""Benchmark faster-whisper tiny/base/small (int8, CPU) on data/audio_samples/.

Reports model load time, per-clip inference time, real-time factor (RTF),
detected language, transcript preview, and average seconds-per-clip per model.
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from faster_whisper import WhisperModel

ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_SAMPLES_DIR = ROOT / "data" / "audio_samples"
AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".mp4", ".ogg", ".opus", ".webm", ".flac"}


def find_clips(samples_dir: Path) -> list[Path]:
    if not samples_dir.exists():
        return []
    return sorted(
        p for p in samples_dir.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXTS
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark faster-whisper on sample clips.")
    parser.add_argument(
        "--models",
        nargs="+",
        default=["tiny", "base", "small"],
        help="Model sizes to benchmark (default: tiny base small)",
    )
    parser.add_argument(
        "--samples-dir",
        type=Path,
        default=DEFAULT_SAMPLES_DIR,
        help="Directory containing audio clips (default: data/audio_samples/)",
    )
    args = parser.parse_args()

    clips = find_clips(args.samples_dir)
    if not clips:
        raise SystemExit(
            f"No audio clips found in {args.samples_dir}. "
            "Add .wav/.mp3/.m4a/.ogg/.webm clips and re-run."
        )

    print(f"Found {len(clips)} clip(s) in {args.samples_dir}")
    print(f"Models: {args.models} (device=cpu, compute_type=int8)\n")

    summary: list[tuple[str, float, float, float]] = []

    for size in args.models:
        print("=" * 72)
        print(f"MODEL: {size}")
        print("=" * 72)
        t_load_start = time.perf_counter()
        model = WhisperModel(size, device="cpu", compute_type="int8")
        load_sec = time.perf_counter() - t_load_start
        print(f"Load time: {load_sec:.2f}s")

        elapsed_list: list[float] = []
        duration_list: list[float] = []

        for clip in clips:
            t0 = time.perf_counter()
            segments, info = model.transcribe(str(clip), beam_size=1, vad_filter=True)
            text = " ".join(s.text.strip() for s in segments if s.text.strip()).strip()
            elapsed = time.perf_counter() - t0
            dur = float(getattr(info, "duration", 0.0) or 0.0)
            rtf = (elapsed / dur) if dur > 0 else 0.0

            elapsed_list.append(elapsed)
            duration_list.append(dur)

            print(
                f"  {clip.name} | dur={dur:.2f}s | time={elapsed:.2f}s | "
                f"RTF={rtf:.2f}x | lang={info.language} | text={text!r}"
            )

        avg_sec = sum(elapsed_list) / len(elapsed_list)
        total_dur = sum(duration_list)
        avg_rtf = (sum(elapsed_list) / total_dur) if total_dur > 0 else 0.0
        summary.append((size, load_sec, avg_sec, avg_rtf))

    print("\n" + "=" * 72)
    print("SUMMARY (device=cpu, compute_type=int8)")
    print("=" * 72)
    print(f"{'Model':<10} {'Load (s)':>10} {'Avg s/clip':>12} {'Avg RTF':>10}")
    for size, load_sec, avg_sec, avg_rtf in summary:
        print(f"{size:<10} {load_sec:>10.2f} {avg_sec:>12.2f} {avg_rtf:>9.2f}x")


if __name__ == "__main__":
    main()
