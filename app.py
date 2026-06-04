"""
Video Downloader Backend — Flask + yt-dlp
Enhanced with: TikTok/Instagram/YT Shorts HD + no-watermark support

Install dependencies:
    pip install flask yt-dlp flask-cors

Run:
    python app.py
"""

import os
import re
import json
import uuid
import threading
import subprocess
import sys
from pathlib import Path
from flask import Flask, request, jsonify, send_file, after_this_request, send_from_directory
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

DOWNLOAD_DIR = Path("downloads")
DOWNLOAD_DIR.mkdir(exist_ok=True)

jobs = {}


def detect_platform(url: str) -> str:
    """Detect which platform a URL belongs to."""
    url_lower = url.lower()
    if any(x in url_lower for x in ['tiktok.com', 'vm.tiktok.com', 'vt.tiktok.com']):
        return 'tiktok'
    if any(x in url_lower for x in ['instagram.com', 'instagr.am']):
        return 'instagram'
    if any(x in url_lower for x in ['youtube.com/shorts', 'youtu.be']) or \
       ('youtube.com' in url_lower and 'shorts' in url_lower):
        return 'yt_shorts'
    if 'youtube.com' in url_lower or 'youtu.be' in url_lower:
        return 'youtube'
    return 'generic'


def build_cmd(url: str, quality: str, fmt: str, out_dir: Path) -> list:
    """
    Build the yt-dlp command with platform-specific flags for
    HD quality and watermark removal.
    """
    platform = detect_platform(url)
    output_template = str(out_dir / "%(title)s.%(ext)s")
    base = [
        sys.executable, "-m", "yt_dlp",
        "--output", output_template,
        "--no-playlist",
        "--socket-timeout", "30",
        "--retries", "5",
        "--fragment-retries", "5",
    ]

    # ── MP3 Audio extraction (all platforms) ───────────────────────────
    if fmt == "mp3":
        return base + [
            "--format", "bestaudio/best",
            "--extract-audio",
            "--audio-format", "mp3",
            "--audio-quality", "0",
            url
        ]

    # ── TIKTOK — no watermark HD ────────────────────────────────────────
    # yt-dlp has a built-in no-watermark format ID for TikTok called
    # "download_addr-0" which is the original file without the TikTok logo.
    if platform == 'tiktok':
        return base + [
            # Try the no-watermark format first, fall back to best
            "--format", "download_addr-0/bestvideo[height>=1080]+bestaudio/bestvideo+bestaudio/best",
            "--merge-output-format", "mp4",
            # yt-dlp TikTok cookie-free header trick to get full HD
            "--add-header", "Referer:https://www.tiktok.com/",
            "--add-header", "User-Agent:Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            url
        ]

    # ── INSTAGRAM REELS / POSTS — HD no watermark ──────────────────────
    if platform == 'instagram':
        return base + [
            "--format", "bestvideo[height>=1080]+bestaudio/bestvideo+bestaudio/best",
            "--merge-output-format", "mp4",
            # Instagram requires a proper user-agent
            "--add-header", "User-Agent:Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X) AppleWebKit/605.1.15",
            "--add-header", "Referer:https://www.instagram.com/",
            url
        ]

    # ── YOUTUBE SHORTS — Force HD ───────────────────────────────────────
    if platform == 'yt_shorts':
        # Shorts are often capped at 1080p; request best available
        return base + [
            "--format", "bestvideo[height>=1080][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height>=720]+bestaudio/best",
            "--merge-output-format", "mp4",
            "--sponsorblock-remove", "all",  # remove any sponsor segments if present
            url
        ]

    # ── STANDARD YOUTUBE ────────────────────────────────────────────────
    if platform == 'youtube':
        if quality == '1080':
            fmt_str = "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=1080]+bestaudio/best"
        elif quality == '720':
            fmt_str = "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720]"
        elif quality == '480':
            fmt_str = "bestvideo[height<=480][ext=mp4]+bestaudio[ext=m4a]/best[height<=480]"
        else:
            fmt_str = "bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best"
        return base + ["--format", fmt_str, "--merge-output-format", "mp4", url]

    # ── GENERIC FALLBACK ────────────────────────────────────────────────
    if quality == '1080':
        fmt_str = "bestvideo[height<=1080]+bestaudio/best"
    elif quality == '720':
        fmt_str = "bestvideo[height<=720]+bestaudio/best"
    elif quality == '480':
        fmt_str = "bestvideo[height<=480]+bestaudio/best"
    else:
        fmt_str = "bestvideo+bestaudio/best"

    return base + ["--format", fmt_str, "--merge-output-format", "mp4", url]


def run_download(job_id: str, url: str, quality: str, fmt: str):
    out_dir = DOWNLOAD_DIR / job_id
    out_dir.mkdir(parents=True, exist_ok=True)

    platform = detect_platform(url)
    jobs[job_id]["platform"] = platform
    jobs[job_id]["status"] = "downloading"

    cmd = build_cmd(url, quality, fmt, out_dir)

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)

        if result.returncode != 0:
            jobs[job_id]["status"] = "error"
            err = result.stderr or result.stdout
            lines = [l.strip() for l in err.splitlines() if l.strip()]
            jobs[job_id]["error"] = lines[-1] if lines else "Unknown error"
            return

        files = list(out_dir.glob("*"))
        if not files:
            jobs[job_id]["status"] = "error"
            jobs[job_id]["error"] = "No file was downloaded."
            return

        downloaded_file = max(files, key=lambda f: f.stat().st_size)
        jobs[job_id]["status"] = "done"
        jobs[job_id]["filename"] = downloaded_file.name
        jobs[job_id]["filepath"] = str(downloaded_file)
        jobs[job_id]["filesize"] = downloaded_file.stat().st_size

    except subprocess.TimeoutExpired:
        jobs[job_id]["status"] = "error"
        jobs[job_id]["error"] = "Download timed out (10 min limit)."
    except FileNotFoundError:
        jobs[job_id]["status"] = "error"
        jobs[job_id]["error"] = "yt-dlp not found. Please install: pip install yt-dlp"
    except Exception as e:
        jobs[job_id]["status"] = "error"
        jobs[job_id]["error"] = str(e)


@app.route("/api/info", methods=["POST"])
def get_info():
    data = request.json or {}
    url = (data.get("url") or "").strip()
    if not url:
        return jsonify({"error": "No URL provided"}), 400

    platform = detect_platform(url)

    # Extra headers for Instagram/TikTok info fetching
    extra = []
    if platform == 'tiktok':
        extra = ["--add-header", "Referer:https://www.tiktok.com/"]
    elif platform == 'instagram':
        extra = ["--add-header", "User-Agent:Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X)"]

    try:
        result = subprocess.run(
            [sys.executable, "-m", "yt_dlp", "--dump-json", "--no-playlist", "--socket-timeout", "15", *extra, url],
            capture_output=True, text=True, timeout=30
        )
        if result.returncode != 0:
            lines = [l.strip() for l in (result.stderr or result.stdout).splitlines() if l.strip()]
            return jsonify({"error": lines[-1] if lines else "Could not fetch video info"}), 400

        info = json.loads(result.stdout.splitlines()[0])

        # Figure out max available resolution
        formats = info.get("formats", [])
        max_height = 0
        for f in formats:
            h = f.get("height") or 0
            if h > max_height:
                max_height = h

        return jsonify({
            "title":       info.get("title", "Unknown"),
            "thumbnail":   info.get("thumbnail", ""),
            "duration":    info.get("duration_string") or str(info.get("duration", "")),
            "uploader":    info.get("uploader") or info.get("channel", ""),
            "view_count":  info.get("view_count", 0),
            "like_count":  info.get("like_count", 0),
            "website":     info.get("extractor_key", ""),
            "platform":    platform,
            "max_height":  max_height,
            "no_watermark": platform in ("tiktok", "instagram"),
        })
    except subprocess.TimeoutExpired:
        return jsonify({"error": "Timed out fetching video info"}), 408
    except FileNotFoundError:
        return jsonify({"error": "yt-dlp not installed. Run: pip install yt-dlp"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/download", methods=["POST"])
def start_download():
    data = request.json or {}
    url     = (data.get("url") or "").strip()
    quality = data.get("quality", "best")
    fmt     = data.get("format", "mp4")

    if not url:
        return jsonify({"error": "No URL provided"}), 400

    job_id = str(uuid.uuid4())
    jobs[job_id] = {"status": "queued", "filename": None, "error": None, "platform": None}

    thread = threading.Thread(target=run_download, args=(job_id, url, quality, fmt), daemon=True)
    thread.start()

    return jsonify({"job_id": job_id})


@app.route("/api/status/<job_id>")
def job_status(job_id):
    job = jobs.get(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404
    return jsonify(job)


@app.route("/api/file/<job_id>")
def serve_file(job_id):
    job = jobs.get(job_id)
    if not job or job["status"] != "done":
        return jsonify({"error": "File not ready"}), 404

    filepath = job.get("filepath")
    if not filepath or not Path(filepath).exists():
        return jsonify({"error": "File missing on server"}), 404

    @after_this_request
    def cleanup(response):
        try:
            Path(filepath).unlink(missing_ok=True)
            Path(filepath).parent.rmdir()
        except Exception:
            pass
        jobs.pop(job_id, None)
        return response

    return send_file(filepath, as_attachment=True, download_name=job["filename"])


@app.route("/")
def index():
    return send_file('index.html')


if __name__ == "__main__":
    app.run(debug=False, host="0.0.0.0", port=5000, use_reloader=False)
