# VortexDL — Video Downloader

A self-hosted video downloader website supporting 1000+ platforms
(YouTube, TikTok, Instagram, Twitter/X, Facebook, Vimeo, Reddit, and more).

---

## Files

```
video-downloader/
├── app.py        ← Flask backend (Python)
├── index.html    ← Frontend website
└── README.md     ← This file
```

---

## Setup (takes ~2 minutes)

### 1. Install Python dependencies

```bash
pip install flask yt-dlp flask-cors
```

### 2. Start the backend server

```bash
python app.py
```

You should see:
```
 * Running on http://0.0.0.0:5000
```

### 3. Open the frontend

Just open `index.html` in your browser (double-click it or drag it into Chrome/Firefox).

> **Important:** Keep the terminal with `app.py` running while you use the site.

---

## Usage

1. Paste any video URL into the input box
2. Click **Inspect** (or press Enter / paste) to preview the video
3. Choose quality (Best / 1080p / 720p / 480p) and format (MP4 or MP3)
4. Click **Download Now**
5. The file will download to your browser's downloads folder

---

## Deploying to a Server (VPS)

If you want to use this from anywhere (not just your own computer):

1. Upload both files to a VPS (DigitalOcean, Linode, AWS, etc.)
2. Install dependencies: `pip install flask yt-dlp flask-cors`
3. Run the server: `python app.py` (or use `gunicorn` for production)
4. In `index.html`, change this line:
   ```js
   const API = 'http://localhost:5000';
   ```
   to your server's public IP or domain:
   ```js
   const API = 'https://your-domain.com';
   ```
5. Add HTTPS via Nginx + Let's Encrypt for security

---

## Supported Sites

yt-dlp supports 1000+ sites. Notable ones:
- YouTube, YouTube Shorts
- TikTok
- Instagram (Reels, Posts)
- Twitter / X
- Facebook
- Reddit
- Vimeo
- Twitch (clips & VODs)
- Dailymotion
- Bilibili
- SoundCloud
- And hundreds more → https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md

---

## Notes & Legal

- This tool downloads using **yt-dlp**, an open-source project.
- Downloading copyrighted content may violate platform Terms of Service.
- Use for personal/private use only. Do not redistribute downloaded content.
- The tool runs entirely on your machine — no data is sent to any third party.
