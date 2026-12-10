"""Métadonnées d'une vidéo (titre, description, miniature) avec yt-dlp, sans télécharger la vidéo."""
import asyncio, json, sys


async def video_info(url: str) -> dict:
    try:
        proc = await asyncio.create_subprocess_exec(
            sys.executable, "-m", "yt_dlp", "--dump-json", "--skip-download", "--no-warnings",
            "--no-playlist", url,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)
        if proc.returncode != 0:
            return {"error": stderr.decode(errors="ignore")[-300:]}
        d = json.loads(stdout.decode())
    except Exception as e:  # noqa: BLE001
        return {"error": f"yt-dlp indisponible : {e}"}
    return {
        "url": d.get("webpage_url") or url, "title": d.get("title"),
        "description": (d.get("description") or "")[:500], "thumbnail": d.get("thumbnail"),
        "channel": d.get("channel") or d.get("uploader"), "duration_s": d.get("duration"),
        "upload_date": d.get("upload_date"),
    }
