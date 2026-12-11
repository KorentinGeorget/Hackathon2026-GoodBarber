"""Deterministic 1920x1080@30fps motion-design trailer renderer + audio mixer.

Renders 750 frames (25.0s) of scripts/trailer/scene.html via Playwright piped
directly into ffmpeg H.264, mixes the licensed Coverr track (drop synced to
14.43s) + earshot launch SFX cues at exact millisecond offsets, masters to
-18 LUFS / -1.5 dBTP with a fade-out from 20.6s, and outputs pitch-deck/public/videos/trailer-keynote.mp4.

The WAVs are git-ignored; regenerate audio/sfx/v2/ with earshot `sfx_render` (seed 0 defaults):
tick_word=fit/land.light/finger_wood, pop_<note>=pro_pop/bloop pitch C5/Eb5/G5/C6,
swish_up=swish/flick dur .32 apex .12, suck=reverse_swell/short, land_card=pro_pop_in/deep,
typing=pro_typing_run/soft dur 1.15, chip=ui_pop/soft, click=pro_click/mouse,
iris=whoosh_big/swell dur .8 apex .45, ding_<note>=pro_notify/ding_2045 pitch C6/Eb6/G6,
unfold=whoosh_fast/crisp dur .6 apex .3, riser=riser/rush dur 2, sub_hit=cut_hit/sub,
blade=swish/blade, whip=whoosh_fast/whip dur .6 apex .25, to_logo=whoosh_big/reverse dur 1.05 apex .98.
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

# Audio cues matching scene.html (seconds). `at` places a take so its measured peak (earshot sfx_render
# meta peak_s / apex) lands on the visual event; the beat grid is 0.19 + 0.5k (120 BPM, drop at 14.43).
def at(event: float, sfx: str, gain_db: float, label: str, peak: float = 0.0) -> dict:
    return {"time": round(event - peak, 3), "sfx": sfx, "gain_db": gain_db, "label": label}


TICK, POPS = "v2/tick_word.wav", ["v2/pop_c5.wav", "v2/pop_eb5.wav", "v2/pop_g5.wav", "v2/pop_c6.wav", "v2/pop_c6.wav"]
CUES = [
    # PROBLÈME: words drop one by one, presence fragments pop around, everything is sucked into the card
    *[at(0.19 + 0.25 * i, TICK, -11.0, f"l1:word_{i}") for i in range(4)],
    at(0.94, "v2/land_card.wav", -10.0, "card:appear", 0.019),
    *[at(1.18 + 0.25 * i, POPS[i], -13.0, f"fragment_{i}") for i in range(5)],
    at(2.69, "v2/swish_up.wav", -9.0, "l1:whip_out", 0.119 - 0.06),
    *[at(2.81 + 0.11 * i, TICK, -15.0, f"l2:word_{i}") for i in (0, 2, 4, 6)],
    at(4.19, "v2/swish_up.wav", -9.0, "l2:whip_out", 0.119 - 0.06),
    at(4.45, "v2/suck.wav", -10.0, "fragments:sucked", 0.333),
    at(4.57, "v2/whip.wav", -11.0, "card:fly", 0.249),
    at(4.94, "v2/land_card.wav", -6.0, "card:lands_in_composer", 0.019),
    # CAS D'USAGE: typing, chips on the beat, click, iris to the dark dossier
    at(5.19, "v2/typing.wav", -13.0, "composer:typing"),
    *[at(6.19 + 0.25 * i, "v2/chip.wav", -12.0, f"chip_{i}", 0.042) for i in range(4)],
    at(7.42, "v2/click.wav", -4.0, "cta:click", 0.004),
    at(7.9, "v2/iris.wav", -7.0, "iris:dark", 0.451),
    *[at(8.19 + 0.25 * i, POPS[i], -12.0, f"node_{i}") for i in range(4)],
    *[at(8.43 + 0.12 * i, TICK, -15.0, f"ta:word_{i}") for i in (0, 2, 4)],
    *[at(9.69 + 0.25 * i, f"v2/ding_{n}.wav", -12.0, f"tag_{i}", 0.007) for i, n in enumerate(("c6", "eb6", "g6"))],
    at(9.95, "v2/swish_up.wav", -11.0, "ta:whip_out", 0.119 - 0.06),
    *[at(10.19 + 0.12 * i, TICK, -15.0, f"tb:word_{i}") for i in (2, 4)],
    at(11.05, "v2/swish_up.wav", -10.0, "tb:whip_out", 0.119 - 0.06),
    at(11.45, "v2/unfold.wav", -8.0, "hub:unfolds_to_approach", 0.300),
    at(12.19, "v2/chip.wav", -8.0, "badge:charte_officielle", 0.042),
    at(12.43, "v2/riser.wav", -9.0, "crash_zoom:riser"),
    # BÉNÉFICES: the drop slams the GH phone in, one blade per benefit, CF whips in
    at(14.43, "v2/sub_hit.wav", -3.0, "drop:sub", 0.021),
    at(14.43, "hit_drop.wav", -3.0, "drop:hit"),
    *[at(14.93 + i, "v2/blade.wav", -9.0, f"benefit_{i}", 0.059) for i in range(3)],
    at(17.5, "v2/whip.wav", -8.0, "cf_phone:whip_in", 0.249),
    # OUTRO: phones spin into the logo, chime on the lockup, soft ticks on the signature
    at(20.42, "v2/to_logo.wav", -8.0, "phones:merge_to_logo", 0.98),
    at(20.42, "chime_lockup.wav", -6.0, "logo:lockup"),
    *[at(20.92 + 0.25 * i, TICK, -17.0, f"lo:word_{i}") for i in range(7)],
    at(22.93, "v2/chip.wav", -15.0, "sub:hackathon", 0.042),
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
    """Mix Coverr music (drop aligned to 14.43s) + earshot SFX, mastered to -14 LUFS."""
    (TRAILER_DIR / "cues.json").write_text(json.dumps(CUES, indent=2), encoding="utf-8")

    # Music starts at 9.609s so its drop lands on t=14.43s (measured with earshot).
    # Subtle stop-down (-7 dB) at 14.03-14.41s before the drop, and fade-out 20.6-22.6s (the track hits again at 22.5s).
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", "9.609", "-t", f"{DURATION_S:.2f}", "-i", str(MUSIC_MP3)]
    filter_parts = [
        "[0:a]aresample=48000,aformat=channel_layouts=stereo,bass=g=-6:f=55,"
        "volume='if(between(t,14.03,14.41),0.45,1.0)':eval=frame,"
        "afade=t=in:st=0:d=0.35,afade=t=out:st=20.6:d=2.0[mus]"  # gone before the track hits again at 22.5 s
    ]
    mix_inputs = ["[mus]"]

    for idx, cue in enumerate(CUES, start=1):
        sfx_path = SFX_DIR / cue["sfx"]
        cmd.extend(["-i", str(sfx_path)])
        delay_ms = max(0, int(round(cue["time"] * 1000)))
        gain_db = cue["gain_db"]
        filter_parts.append(
            f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,"
            f"highpass=f=35,volume={gain_db}dB,adelay={delay_ms}|{delay_ms}[s{idx}]"
        )
        mix_inputs.append(f"[s{idx}]")

    n_in = len(mix_inputs)
    filter_parts.append(
        f"{''.join(mix_inputs)}amix=inputs={n_in}:duration=first:normalize=0,"
        # -18 LUFS: the room PA plays it, -14 was too loud; quadratic master fade (from 20.6 s, silent at 24.6 s) after the lockup chime so the speaker takes over.
        "loudnorm=I=-18:TP=-1.5:LRA=7,volume='if(gt(t,20.6),pow(max(0,1-(t-20.6)/4.0),2),1)':eval=frame[aout]"
    )

    cmd.extend(["-filter_complex", ";".join(filter_parts), "-map", "[aout]", "-ar", "48000", "-ac", "2", str(out_wav)])
    subprocess.run(cmd, check=True)
    print(f"  [AUDIO MIXED] {out_wav.name} mastered to -18 LUFS, fading out from 20.6s", flush=True)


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
