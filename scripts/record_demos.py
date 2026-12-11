"""Automated Playwright + ffmpeg demo recorder V2 for the 5-minute Keynote.

Records rich, interactive walkthroughs against http://localhost:3000 (zero OSINT quota spent):
1. GH Maçonnerie Générale:
   - Informations (clicks the real hours choice "Lun–Sam : 08h00–19h00" + smooth scroll)
   - Approche (smooth scroll showing palettes + editorial brief)
   - Construction (accelerated 8x)
   - Ajustements (live chat edit + confirmation)
   - Real GoodBarber mobile preview walkthrough appended at the end!
2. Corsica Ferries:
   - Informations (smooth scroll) -> Approche (smooth scroll) -> Construction (accelerated 8x)
   - Real GoodBarber mobile preview walkthrough!
3. Side-by-side comparison of BOTH real GoodBarber previews in motion (`demo-compare-previews.mp4`, zero duplication!).
"""

from __future__ import annotations

import json
import pathlib
import subprocess
import tempfile
import time
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
MEDIA_DIR = ROOT / "pitch-deck" / "public" / "media"
VIDEO_DIR = ROOT / "pitch-deck" / "public" / "videos"
FRONTEND_URL = "http://localhost:3000"


BADGE_FONT = "/usr/share/fonts/rsms-inter-fonts/Inter-Bold.ttf"


def _run_ffmpeg(args: list[str]) -> None:
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *args], check=True)


def _ffprobe_duration(path: pathlib.Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def _smooth_scroll(page, offsets: list[int], pause: int = 1100) -> None:
    """Scroll the studio's left scrollable panel smoothly so the speaker can comment on every detail."""
    for target in offsets:
        page.evaluate(
            """(y) => {
                const el = document.querySelector('.no-scrollbar.overflow-y-auto');
                if (el) el.scrollTo({ top: y, behavior: 'smooth' });
            }""",
            target,
        )
        page.wait_for_timeout(pause)


def _speed_badge(spd: float) -> str:
    """Honest label on every fast-forwarded stretch: the audience must not think the build takes 10 seconds."""
    return (
        f",drawtext=fontfile={BADGE_FONT}:text='Vidéo accélérée ×{spd:.0f} pendant le chargement'"
        ":fontsize=19:fontcolor=white:box=1:boxcolor=0x1F2937@0.9:boxborderw=10:x=74:y=104"
    )


def _edit_accelerated(
    src_webm: pathlib.Path,
    out_mp4: pathlib.Path,
    segments: list[tuple[float, float, float]],
    append_mp4: pathlib.Path | None = None,
) -> None:
    dur = _ffprobe_duration(src_webm)
    valid = [(max(0.0, min(s, dur)), max(s + 0.2, min(e, dur)), spd) for s, e, spd in segments]
    valid = [(s, e, spd) for s, e, spd in valid if e - s >= 0.25]

    filters: list[str] = []
    labels: list[str] = []
    for idx, (s, e, spd) in enumerate(valid):
        pts = 1.0 / spd
        lbl = f"v{idx}"
        filters.append(
            f"[0:v]trim=start={s:.2f}:end={e:.2f},setpts=({pts:.4f})*(PTS-STARTPTS),fps=30,scale=1440:900:flags=lanczos"
            + (_speed_badge(spd) if spd > 1.01 else "")
            + f"[{lbl}]"
        )
        labels.append(f"[{lbl}]")

    inputs = ["-i", str(src_webm)]
    if append_mp4 and append_mp4.exists():
        inputs.extend(["-i", str(append_mp4)])
        filters.append("[1:v]fps=30,scale=1440:900:flags=lanczos,setpts=PTS-STARTPTS[vapp]")
        labels.append("[vapp]")

    fc = ";".join(filters) + f";{''.join(labels)}concat=n={len(labels)}:v=1:a=0[vout]"
    _run_ffmpeg([
        *inputs,
        "-filter_complex", fc,
        "-map", "[vout]",
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an",
        str(out_mp4),
    ])


def _record_preview_walkthrough(
    playwright,
    preview_url: str,
    out_mp4: pathlib.Path,
    out_png: pathlib.Path,
) -> bool:
    """Record a 12-14s real walkthrough of the live GoodBarber preview (Home scroll + menu + section)."""
    if not preview_url:
        return False
    tmp_dir = pathlib.Path(tempfile.mkdtemp(prefix="gb_prev_"))
    browser = playwright.chromium.launch()
    # 1. Capture crisp mobile PNG for cards/trailer
    try:
        mctx = browser.new_context(viewport={"width": 430, "height": 900}, device_scale_factor=2)
        mpage = mctx.new_page()
        mpage.goto(preview_url, wait_until="networkidle", timeout=45000)
        mpage.wait_for_timeout(4000)
        mpage.screenshot(path=str(out_png), full_page=False)
        mctx.close()
        print(f"  [PREVIEW PNG] Saved {out_png.name}", flush=True)
    except Exception as exc:
        print(f"  [PREVIEW PNG WARN] {exc}", flush=True)

    # 2. Record 1440x900 walkthrough video of the real preview
    ctx = browser.new_context(
        viewport={"width": 1440, "height": 900},
        record_video_dir=str(tmp_dir),
        record_video_size={"width": 1440, "height": 900},
    )
    page = ctx.new_page()
    try:
        page.goto(preview_url, wait_until="networkidle", timeout=45000)
        page.wait_for_timeout(3500)
        # Scroll inside the GoodBarber preview iframe/phone container
        page.mouse.move(720, 450)
        for _ in range(5):
            page.mouse.wheel(0, 320)
            page.wait_for_timeout(900)
        # Scroll back up
        for _ in range(4):
            page.mouse.wheel(0, -400)
            page.wait_for_timeout(600)
        # Try clicking a 2nd real section (tab bar or side menu) to prove multi-page navigation!
        nav_clicked = False
        section_targets = ["Devis", "Traversées", "Réserver", "À propos", "Savoir-faire", "Actus", "Services"]
        for frame in page.frames:
            if nav_clicked:
                break
            for title in section_targets:
                try:
                    item = frame.get_by_text(title, exact=False).first
                    if item.is_visible(timeout=400):
                        item.click(timeout=1200)
                        page.wait_for_timeout(2400)
                        for _ in range(3):
                            page.mouse.wheel(0, 280)
                            page.wait_for_timeout(700)
                        print(f"  [PREVIEW NAV] Opened section: {title}", flush=True)
                        nav_clicked = True
                        break
                except Exception:
                    continue
        if not nav_clicked:
            # Fallback: open side menu hamburger, then click a section inside it
            for frame in page.frames:
                try:
                    btn = frame.locator("button, [role='button']").first
                    if btn.is_visible(timeout=800):
                        btn.click(timeout=1200)
                        page.wait_for_timeout(1600)
                        for title in section_targets:
                            try:
                                item = frame.get_by_text(title, exact=False).first
                                if item.is_visible(timeout=400):
                                    item.click(timeout=1200)
                                    page.wait_for_timeout(2200)
                                    for _ in range(2):
                                        page.mouse.wheel(0, 280)
                                        page.wait_for_timeout(700)
                                    print(f"  [PREVIEW NAV MENU] Opened section: {title}", flush=True)
                                    nav_clicked = True
                                    break
                            except Exception:
                                continue
                        break
                except Exception:
                    continue
        page.wait_for_timeout(1200)
    except Exception as exc:
        print(f"  [PREVIEW VIDEO WARN] {exc}", flush=True)
    finally:
        video = page.video
        ctx.close()
        browser.close()

    src_webm = pathlib.Path(video.path())
    if src_webm.exists() and src_webm.stat().st_size > 10_000:
        _run_ffmpeg([
            "-i", str(src_webm),
            "-vf", "trim=start=2.0,setpts=PTS-STARTPTS,fps=30,scale=1440:900:flags=lanczos",
            "-c:v", "libx264", "-preset", "fast", "-crf", "20",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an",
            str(out_mp4),
        ])
        print(f"  [PREVIEW WALKTHROUGH] {out_mp4.name} ({_ffprobe_duration(out_mp4):.1f}s)", flush=True)
        return True
    return False


def _make_preview_comparison(left_mp4: pathlib.Path, right_mp4: pathlib.Path, out_mp4: pathlib.Path) -> None:
    """Side-by-side comparison of the TWO real GoodBarber apps in motion (1920x1080)."""
    skip = 2.5  # the GoodBarber preview shows its loading skeleton for the first seconds
    d1 = _ffprobe_duration(left_mp4) - skip
    d2 = _ffprobe_duration(right_mp4) - skip
    target_d = min(max(d1, d2), 18.0)
    # Crop each 1440x900 walkthrough to its phone (x 520-920 in the preview page) so both apps fill the frame.
    # shortcut: the crop assumes GoodBarber's preview page layout at 1440x900; re-measure if it changes.
    phone = "crop=420:900:510:0,scale=-2:1000:flags=lanczos,tpad=stop_mode=clone:stop_duration=25"
    fc = (
        f"color=c=#1C2A39:s=1920x1080:d={target_d:.2f}:r=30[bg];"
        f"color=c=#8C2F3F:s=466x10:d={target_d:.2f}:r=30[lbar];"
        f"color=c=#FFED00:s=466x10:d={target_d:.2f}:r=30[rbar];"
        f"[0:v]{phone}[lv];"
        f"[1:v]{phone}[rv];"
        f"[bg][lbar]overlay=434:26:shortest=1[b1];"
        f"[b1][rbar]overlay=1020:26:shortest=1[b2];"
        f"[b2][lv]overlay=434:46:shortest=1[b3];"
        f"[b3][rv]overlay=1020:46:shortest=1,trim=duration={target_d:.2f}[vout]"
    )
    _run_ffmpeg([
        "-ss", f"{skip}", "-i", str(left_mp4),
        "-ss", f"{skip}", "-i", str(right_mp4),
        "-filter_complex", fc,
        "-map", "[vout]",
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an",
        str(out_mp4),
    ])


def _record_one(
    playwright,
    dossier_match: str,
    out_mp4: pathlib.Path,
    preview_walkthrough_mp4: pathlib.Path,
    preview_png: pathlib.Path,
    click_hours_option: bool = False,
    do_chat_edit: str | None = None,
    append_preview_to_demo: bool = False,
    upload_file: pathlib.Path | None = None,
) -> str | None:
    print(f"\n=== RECORDING V2: {dossier_match} ===", flush=True)
    tmp_dir = pathlib.Path(tempfile.mkdtemp(prefix="gb_rec2_"))
    browser = playwright.chromium.launch()
    ctx = browser.new_context(
        viewport={"width": 1440, "height": 900},
        record_video_dir=str(tmp_dir),
        record_video_size={"width": 1440, "height": 900},
    )
    page = ctx.new_page()
    preview_url: str | None = None

    def _on_response(resp):
        nonlocal preview_url
        if "/api/v1/sessions/" in resp.url and resp.status == 200:
            try:
                data = resp.json()
                if isinstance(data, dict) and data.get("preview_url"):
                    preview_url = str(data["preview_url"])
            except Exception:
                pass

    page.on("response", _on_response)
    t0 = time.monotonic()
    marks: dict[str, float] = {}

    def mark(name: str) -> None:
        marks[name] = time.monotonic() - t0
        print(f"  [{marks[name]:6.1f}s] {name}", flush=True)

    page.goto(FRONTEND_URL, wait_until="networkidle", timeout=30000)
    page.wait_for_timeout(1600)
    if click_hours_option:
        page.screenshot(path=str(MEDIA_DIR / "studio-home.png"))
        print("  [UI SHOT] studio-home.png", flush=True)
    mark("home_ready")

    if upload_file:
        # Show the business card going in: the replayed dossier is the research run made from this very card.
        page.locator("input[type=file][multiple]").first.set_input_files(str(upload_file))
        page.wait_for_timeout(2500)

    page.get_by_text("Rejouer un dossier").first.click()
    page.wait_for_timeout(1000)
    page.locator("button", has_text=dossier_match).first.click()
    mark("dossier_clicked")

    # Step 1 (Analyse) -> Step 2 (Informations)
    next_btn = page.locator("button.gb-btn-next:enabled").first
    next_btn.wait_for(state="visible", timeout=90000)
    page.wait_for_timeout(1000)
    mark("step_analysis_done")
    next_btn.click()
    page.wait_for_timeout(2000)
    mark("step_info")
    if click_hours_option:
        page.wait_for_timeout(3500)  # speaker: "everything we found, sourced, before anything is built"

    # Click the real interactive hours choice + live info edit if present (human-in-the-loop!)
    if click_hours_option:
        try:
            opt = page.locator("button", has_text="Lun–Sam").first
            if opt.is_visible(timeout=3000):
                opt.hover()
                page.wait_for_timeout(1500)  # the sources disagree: the user picks, the AI never guesses
                opt.click()
                page.wait_for_timeout(3000)
                print("  [INTERACTION] Clicked hours option: Lun–Sam", flush=True)
        except Exception as exc:
            print(f"  [INTERACTION SKIP] {exc}", flush=True)
        try:
            # Show live field editing -> coral highlight in LivingPhoneStage
            tagline_input = page.locator("input.gb-field").nth(1)
            if tagline_input.is_visible(timeout=2000):
                cur = tagline_input.input_value()
                if cur and "Balagne" not in cur:
                    tagline_input.click()
                    page.keyboard.press("End")
                    page.keyboard.type(" · Balagne", delay=110)  # typed, so the audience sees it is editable
                    page.wait_for_timeout(3000)
                    print("  [INTERACTION] Live edited info field", flush=True)
        except Exception as exc:
            print(f"  [EDIT SKIP] {exc}", flush=True)

    # Smoothly scroll through Informations to show all collected facts & logo
    _smooth_scroll(page, [260, 520, 780, 1040, 0], pause=2200 if click_hours_option else 1100)

    # Step 2 -> Step 3 (Approche)
    page.locator("button.gb-btn-next:enabled").first.click()
    page.locator("#style-title").wait_for(state="visible", timeout=30000)
    page.wait_for_timeout(2000)
    if click_hours_option:
        page.wait_for_timeout(1200)
        for card in page.locator("[role='radio']").all()[:3]:  # walk over each proposed palette
            card.hover()
            page.wait_for_timeout(700)
        page.screenshot(path=str(MEDIA_DIR / "studio-approach.png"))
        print("  [UI SHOT] studio-approach.png", flush=True)
        # Demonstrate live palette switching + AI palette regeneration!
        try:
            regen_input = page.locator("#color-idea")
            if regen_input.is_visible(timeout=2000):
                regen_input.fill("plus moderne et contrasté")
                page.wait_for_timeout(800)
                page.locator("button:enabled", has_text="Régénérer").first.click()
                print("  [INTERACTION] Triggered AI palette regeneration", flush=True)
                # The form empties the field, so the button stays disabled: the end of isBusy is the input re-enabling.
                page.wait_for_timeout(600)
                page.locator("#color-idea:enabled").wait_for(state="visible", timeout=90000)
                page.wait_for_timeout(1800)
                print("  [INTERACTION] AI palettes regenerated!", flush=True)
        except Exception as exc:
            print(f"  [REGEN SKIP] {exc}", flush=True)
        # Regeneration selects a new palette: always come back to the pinned Charte officielle (#8C2F3F).
        official_card = page.locator("[role='radio']", has_text="Charte officielle").first
        official_card.wait_for(state="visible", timeout=90000)
        if official_card.get_attribute("aria-checked") != "true":
            page.locator("#color-idea:enabled").wait_for(state="visible", timeout=90000)
            official_card.click()
            page.locator("[role='radio'][aria-checked='true']", has_text="Charte officielle").wait_for(timeout=30000)
            page.wait_for_timeout(1500)
        print("  [INTERACTION] Charte officielle (#8C2F3F) selected", flush=True)
        page.wait_for_timeout(1500)
        # The build brief: readable, and the user may rewrite it (the agent follows this text).
        page.evaluate("document.querySelector('#approach')?.scrollIntoView({behavior: 'smooth', block: 'center'})")
        page.wait_for_timeout(2500)
        brief = page.locator("#approach")
        for top in (220, 440):
            brief.evaluate("(el, y) => el.scrollTo({top: y, behavior: 'smooth'})", top)
            page.wait_for_timeout(1500)
        brief.click()
        page.keyboard.press("Control+End")
        page.keyboard.type("\nMettre en avant l'intervention rapide en Balagne.", delay=55)
        page.wait_for_timeout(2500)
        page.locator("#brief-title").click()  # blur saves the edited brief
        page.wait_for_timeout(1500)
        print("  [INTERACTION] Brief read and edited", flush=True)
    else:
        _smooth_scroll(page, [360, 720])
    mark("step_approche")

    # Step 3 -> Step 4 (Construction)
    page.locator("button.gb-btn-next:enabled").first.click()
    build_btn = page.locator("button:enabled", has_text="Construire mon app").first
    build_btn.wait_for(state="visible", timeout=30000)
    page.wait_for_timeout(1500)
    mark("step_build_ready")

    build_btn.click()
    mark("build_start")

    page.locator("a", has_text="aperçu GoodBarber").first.wait_for(state="visible", timeout=300000)
    page.locator("button.gb-btn-next:enabled").first.wait_for(state="visible", timeout=60000)
    mark("build_done")
    page.wait_for_timeout(3000)

    if do_chat_edit:
        page.locator("button.gb-btn-next:enabled").first.click()
        page.locator("textarea").first.wait_for(state="visible", timeout=30000)
        page.wait_for_timeout(1500)
        mark("step_chat")
        page.locator("textarea").first.fill(do_chat_edit)
        page.wait_for_timeout(1000)
        # The "Appliqué dans GoodBarber" badge only sits on the LAST reply, so it is already shown after the
        # build: wait for one more agent reply, then for the badge (it appears once the agent is idle).
        agent_count = "() => document.body.innerText.split('Agent GoodBarber').length - 1"
        applied_js = (
            "n => document.body.innerText.split('Agent GoodBarber').length - 1 > n"
            " && document.body.innerText.includes('Appliqué dans GoodBarber')"
        )
        applied_before = page.evaluate(agent_count)
        page.locator("button:enabled", has_text="Envoyer").first.click()
        mark("chat_start")
        page.wait_for_function(applied_js, arg=applied_before, timeout=240000)
        mark("chat_done")
        page.wait_for_timeout(2000)
        page.screenshot(path=str(MEDIA_DIR / "studio-chat.png"))
        print("  [UI SHOT] studio-chat.png", flush=True)
        page.wait_for_timeout(1000)

    mark("end")
    video = page.video
    ctx.close()
    browser.close()
    src_webm = pathlib.Path(video.path())

    # Record the real GoodBarber preview walkthrough (after chat edit if any!)
    has_walkthrough = False
    if preview_url:
        has_walkthrough = _record_preview_walkthrough(playwright, preview_url, preview_walkthrough_mp4, preview_png)

    b_dur = max(1.0, marks["build_done"] - marks["build_start"])
    b_spd = max(4.0, min(14.0, b_dur / 7.5))
    a_start, a_end = marks["dossier_clicked"] + 1.5, marks["step_analysis_done"]
    a_spd = max(1.0, min(6.0, (a_end - a_start) / 4.0))  # the analysis wait has little to say: ~4 s on screen
    segs: list[tuple[float, float, float]] = [
        (0.0, a_start, 1.0),
        (a_start, a_end, a_spd),
        (a_end, marks["build_start"], 1.0),
        (marks["build_start"], marks["build_done"], b_spd),
    ]
    if do_chat_edit and "chat_start" in marks and "chat_done" in marks:
        c_dur = max(1.0, marks["chat_done"] - marks["chat_start"])
        c_spd = max(2.0, min(10.0, c_dur / 4.0)) if c_dur > 4.0 else 1.0
        segs.extend([
            (marks["build_done"], marks["chat_start"], 1.0),
            (marks["chat_start"], marks["chat_done"], c_spd),
            (marks["chat_done"], marks["end"], 1.0),
        ])
    else:
        segs.append((marks["build_done"], marks["end"], 1.0))

    _edit_accelerated(
        src_webm,
        out_mp4,
        segs,
        append_mp4=preview_walkthrough_mp4 if (append_preview_to_demo and has_walkthrough) else None,
    )
    print(f"  [MP4 DONE] {out_mp4.name} ({_ffprobe_duration(out_mp4):.1f}s)", flush=True)
    return preview_url


def main() -> None:
    import sys
    gh_only = "--gh-only" in sys.argv
    cf_only = "--cf-only" in sys.argv
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    gh_prev_mp4 = VIDEO_DIR / "preview-gh-walkthrough.mp4"
    cf_prev_mp4 = VIDEO_DIR / "preview-cf-walkthrough.mp4"

    existing_urls: dict[str, str | None] = {}
    lp_file = MEDIA_DIR / "live-preview.json"
    if lp_file.exists():
        try:
            existing_urls = json.loads(lp_file.read_text(encoding="utf-8"))
        except Exception:
            existing_urls = {}

    with sync_playwright() as pw:
        gh_url = existing_urls.get("gh_maconnerie_url") if cf_only else _record_one(
            pw,
            "GH Maçonnerie",
            VIDEO_DIR / "demo-gh-maconnerie.mp4",
            gh_prev_mp4,
            MEDIA_DIR / "preview-gh.png",
            click_hours_option=True,
            # Balagne is already typed into the brief: the chat shows another kind of change (tested live, 15 s).
            do_chat_edit="Sur l'accueil, renomme le bouton « Demander un devis » en « Devis gratuit sous 48 h ».",
            append_preview_to_demo=True,
            upload_file=MEDIA_DIR / "carte-visite-gh.jpg",
        )
        if gh_only:
            cf_url = existing_urls.get("corsica_ferries_url")
        else:
            cf_url = _record_one(
                pw,
                "Corsica Ferries",
                VIDEO_DIR / "demo-corsica-ferries.mp4",
                cf_prev_mp4,
                MEDIA_DIR / "preview-cf.png",
                click_hours_option=False,
                do_chat_edit=None,
                append_preview_to_demo=False,
            )

    if gh_prev_mp4.exists() and cf_prev_mp4.exists():
        _make_preview_comparison(gh_prev_mp4, cf_prev_mp4, VIDEO_DIR / "demo-compare-previews.mp4")
        print("  [COMPARE DONE] demo-compare-previews.mp4", flush=True)

    lp_file.write_text(
        json.dumps({"corsica_ferries_url": cf_url, "gh_maconnerie_url": gh_url}, indent=2),
        encoding="utf-8",
    )
    print("ALL V3 DEMOS RECORDED & EDITED OK!", flush=True)


if __name__ == "__main__":
    main()
