"""
YouTube data fetching via yt-dlp
"""

import threading
import yt_dlp
from pathlib import Path


def _playlist_url(playlist_id):
    return f"https://www.youtube.com/playlist?list={playlist_id}"


def _video_url(video_id):
    return f"https://www.youtube.com/watch?v={video_id}"


def fetch_playlist_info(playlist_id, on_done, on_error):
    """Fetch playlist metadata in a background thread."""

    def _run():
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": "in_playlist",
            "skip_download": True,
        }
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(_playlist_url(playlist_id), download=False)
            on_done(info)
        except Exception as e:
            on_error(str(e))

    threading.Thread(target=_run, daemon=True).start()


def fetch_video_stream_url(video_id, on_done, on_error):
    """Get the best stream URL for a video."""

    def _run():
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
            "skip_download": True,
        }
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(_video_url(video_id), download=False)
            url = info.get("url") or info.get("formats", [{}])[-1].get("url")
            on_done(url, info)
        except Exception as e:
            on_error(str(e))

    threading.Thread(target=_run, daemon=True).start()


def download_video(video_id, output_dir, progress_callback, on_done, on_error):
    """Download a video to output_dir."""

    output_tmpl = str(Path(output_dir) / "%(id)s.%(ext)s")

    def _progress_hook(d):
        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate", 0)
            downloaded = d.get("downloaded_bytes", 0)
            if total > 0:
                progress_callback(downloaded / total)
        elif d["status"] == "finished":
            progress_callback(1.0)

    def _run():
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
            "outtmpl": output_tmpl,
            "merge_output_format": "mp4",
            "progress_hooks": [_progress_hook],
        }
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(_video_url(video_id), download=True)
            filename = ydl.prepare_filename(info).replace(".webm", ".mp4").replace(".mkv", ".mp4")
            # find the actual file
            base = str(Path(output_dir) / video_id)
            for ext in ["mp4", "mkv", "webm"]:
                p = Path(f"{base}.{ext}")
                if p.exists():
                    on_done(str(p))
                    return
            on_done(filename)
        except Exception as e:
            on_error(str(e))

    threading.Thread(target=_run, daemon=True).start()


def download_thumbnail(url, dest_path, on_done=None):
    """Download a thumbnail image."""
    import urllib.request

    def _run():
        try:
            urllib.request.urlretrieve(url, dest_path)
            if on_done:
                on_done(dest_path)
        except Exception:
            pass

    threading.Thread(target=_run, daemon=True).start()
