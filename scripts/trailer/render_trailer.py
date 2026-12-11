"""Deterministic 1920x1080@30fps motion-design trailer renderer + audio mixer.

Renders 750 frames (25.0s) of scripts/trailer/scene.html via Playwright piped
directly into ffmpeg H.264, mixes the licensed Coverr track (drop synced to
14.40s) + earshot launch SFX cues at exact millisecond offsets, masters to
-14 LUFS / -1.5 dBTP, and outputs pitch-deck/public/videos/trailer-keynote.mp4.
"""

from __future__ import annotations

import base64
import json
import pathlib
import subprocess
import time
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
TRAILER_DIR = ROOT / "scripts" / "trailer"
MEDIA_DIR = ROOT / "pitch-deck" / "public" / "media"
OUT_VIDEO = ROOT / "pitch-deck" / "public" / "videos" / "trailer-keynote.mp4"
MUSIC_MP3 = TRAILER_DIR / "audio" / "music" / "powerful_trailer_coverr.mp3"
SFX_DIR = TRAILER_DIR / "audio" / "sfx"

FPS = 30
DURATION_S = 25.0
TOTAL_FRAMES = int(FPS * DURATION_S)

# Exact audio cues matching scene.html timeline (seconds)
CUES = [
    {"time": 2.08, "sfx": "whoosh_whip.wav", "gain_db": -9.0, "label": "act0:text_swap"},
    {"time": 4.05, "sfx": "whoosh_whip.wav", "gain_db": -7.0, "label": "act1:whip_in"},
    {"time": 5.45, "sfx": "pop_soft.wav", "gain_db": -8.0, "label": "act1:card_drop"},
    {"time": 6.35, "sfx": "pop_soft.wav", "gain_db": -10.0, "label": "act1:chip_0"},
    {"time": 6.67, "sfx": "pop_soft.wav", "gain_db": -10.0, "label": "act1:chip_2"},
    {"time": 8.18, "sfx": "click_mouse.wav", "gain_db": -4.0, "label": "act1:cta_click"},
    {"time": 9.05, "sfx": "whoosh_whip.wav", "gain_db": -6.5, "label": "act2:polarity_flip"},
    {"time": 9.55, "sfx": "pop_soft.wav", "gain_db": -9.0, "label": "act2:node_0"},
    {"time": 10.00, "sfx": "pop_soft.wav", "gain_db": -9.0, "label": "act2:node_2"},
    {"time": 11.35, "sfx": "pop_soft.wav", "gain_db": -7.0, "label": "act2:hub_lock"},
    {"time": 13.88, "sfx": "swell_drop.wav", "gain_db": -5.0, "label": "act3:pre_drop_swell"},
    {"time": 14.40, "sfx": "hit_drop.wav", "gain_db": -2.5, "label": "act3:hero_drop"},
    {"time": 16.05, "sfx": "click_mouse.wav", "gain_db": -5.0, "label": "act3:chat_apply"},
    {"time": 17.48, "sfx": "whoosh_whip.wav", "gain_db": -6.0, "label": "act3:phones_reveal"},
    {"time": 20.62, "sfx": "chime_lockup.wav", "gain_db": -6.0, "label": "act4:logo_lockup"},
]


def _data_uri(path: pathlib.Path, mime: str) -> str:
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _render_video_silent(silent_mp4: pathlib.Path) -> None:
    t0 = time.monotonic()
    assets = {
        "card": _data_uri(MEDIA_DIR / "carte-visite-gh.jpg", "image/jpeg"),
        "logo": _data_uri(MEDIA_DIR / "goodbarber-logo.svg", "image/svg+xml"),
        "approach": _data_uri(
            MEDIA_DIR / ("studio-approach.png" if (MEDIA_DIR / "studio-approach.png").exists() else "preview-gh.png"),
            "image/png",
        ),
        "chat": _data_uri(
            MEDIA_DIR / ("studio-chat.png" if (MEDIA_DIR / "studio-chat.png").exists() else "preview-cf.png"),
            "image/png",
        ),
        "gh": _data_uri(MEDIA_DIR / "preview-gh.png", "image/png"),
        "cf": _data_uri(MEDIA_DIR / "preview-cf.png", "image/png"),
    }

    ffmpeg_proc = subprocess.Popen(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "image2pipe", "-vcodec", "png", "-r", str(FPS), "-i", "-",
            "-c:v", "libx264", "-preset", "medium", "-crf", "17",
            "-pix_fmt", "yuv420p", "-color_primaries", "bt709",
            "-color_trc", "bt709", "-colorspace", "bt709",
            "-movflags", "+faststart", str(silent_mp4),
        ],
        stdin=subprocess.PIPE,
    )

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.goto((TRAILER_DIR / "scene.html").as_uri(), wait_until="networkidle")
        page.evaluate("async () => { await document.fonts.ready; }")
        page.evaluate("(a) => window.setAssets(a)", assets)
        page.wait_for_timeout(300)

        assert ffmpeg_proc.stdin is not None
        for f in range(TOTAL_FRAMES):
            page.evaluate("(n) => window.renderFrame(n)", f)
            png_bytes = page.screenshot(type="png")
            ffmpeg_proc.stdin.write(png_bytes)
            if (f + 1) % 150 == 0:
                print(f"  [RENDER] {f + 1}/{TOTAL_FRAMES} frames ({time.monotonic() - t0:.1f}s)", flush=True)

        ffmpeg_proc.stdin.close()
        browser.close()

    rc = ffmpeg_proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg video encode failed with rc={rc}")
    print(f"  [VIDEO SILENT] {silent_mp4.name} ready in {time.monotonic() - t0:.1f}s", flush=True)


def _mix_audio(out_wav: pathlib.Path) -> None:
    """Mix Coverr music (drop at 24.009s aligned to 14.40s) + earshot SFX, mastered to -14 LUFS."""
    (TRAILER_DIR / "cues.json").write_text(json.dumps(CUES, indent=2), encoding="utf-8")

    # Music starts at 9.609s so 24.009s lands right on t=14.40s!
    # Subtle stop-down (-7 dB) at 14.00-14.38s before the drop, and smooth fade-out 22.8-25.0s.
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", "9.609", "-t", f"{DURATION_S:.2f}", "-i", str(MUSIC_MP3)]
    filter_parts = [
        "[0:a]aresample=48000,aformat=channel_layouts=stereo,"
        "volume='if(between(t,14.00,14.38),0.45,1.0)':eval=frame,"
        "afade=t=in:st=0:d=0.35,afade=t=out:st=22.6:d=2.4[mus]"
    ]
    mix_inputs = ["[mus]"]

    for idx, cue in enumerate(CUES, start=1):
        sfx_path = SFX_DIR / cue["sfx"]
        cmd.extend(["-i", str(sfx_path)])
        delay_ms = max(0, int(round(cue["time"] * 1000)))
        gain_db = cue["gain_db"]
        filter_parts.append(
            f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
            f"volume={gain_db}dB,adelay={delay_ms}|{delay_ms}[s{idx}]"
        )
        mix_inputs.append(f"[s{idx}]")

    n_in = len(mix_inputs)
    filter_parts.append(
        f"{''.join(mix_inputs)}amix=inputs={n_in}:duration=first:normalize=0,"
        "loudnorm=I=-14:TP=-1.5:LRA=7[aout]"
    )

    cmd.extend(["-filter_complex", ";".join(filter_parts), "-map", "[aout]", "-ar", "48000", "-ac", "2", str(out_wav)])
    subprocess.run(cmd, check=True)
    print(f"  [AUDIO MIXED] {out_wav.name} mastered to -14 LUFS / -1.5 dBTP", flush=True)


def main() -> None:
    silent_mp4 = TRAILER_DIR / "trailer_silent.mp4"
    mixed_wav = TRAILER_DIR / "soundtrack.wav"
    OUT_VIDEO.parent.mkdir(parents=True, exist_ok=True)

    _render_video_silent(silent_mp4)
    _mix_audio(mixed_wav)

    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(silent_mp4), "-i", str(mixed_wav),
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-shortest", "-movflags", "+faststart", str(OUT_VIDEO),
        ],
        check=True,
    )
    print(f"TRAILER DONE: {OUT_VIDEO}", flush=True)


if __name__ == "__main__":
    main()
