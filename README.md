<div align="center">

# StreamArch — YouTube Downloader Backend

**A Flask REST API that fetches YouTube video metadata and downloads video (MP4) or audio (MP3) with live progress tracking, powered by `yt-dlp` and FFmpeg.**

[![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-000000?style=for-the-badge&logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![yt-dlp](https://img.shields.io/badge/yt--dlp-FF0000?style=for-the-badge)](https://github.com/yt-dlp/yt-dlp)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-007808?style=for-the-badge&logo=ffmpeg&logoColor=white)](https://ffmpeg.org/)
[![Gunicorn](https://img.shields.io/badge/Gunicorn-499848?style=for-the-badge&logo=gunicorn&logoColor=white)](https://gunicorn.org/)
[![Render](https://img.shields.io/badge/Render-46E3B7?style=for-the-badge&logo=render&logoColor=black)](https://render.com/)

[Overview](#overview) •
[Features](#features) •
[Architecture](#architecture) •
[Getting Started](#getting-started) •
[API](#api-endpoints) •
[Cookies](#cookie-setup--age-restricted-videos) •
[Deployment](#deployment)

**Frontend repo:** [Youtube_Downloader_Frontend](https://github.com/ghanshyamhadiya/Youtube_Downloader_Frontend)

</div>

---

## Overview

StreamArch Backend is the server side of a YouTube downloader. It wraps [`yt-dlp`](https://github.com/yt-dlp/yt-dlp) behind a small JSON API: the client sends a video URL, gets back the title, thumbnail, channel, duration, view count and every available resolution, then starts a download that runs in a background thread. The client polls for progress and fetches the finished file once it is ready. FFmpeg merges the separate video and audio streams into a single MP4, or extracts audio to MP3.

It is designed to work with the [StreamArch React frontend](https://github.com/ghanshyamhadiya/Youtube_Downloader_Frontend), but any HTTP client can use it.

## Features

- **Video metadata** — title, thumbnail, channel, duration, view count and up to 25 formats.
- **Every available resolution** — one entry per height (144p and up, including 1440p/2160p when the video offers them), keeping the highest-bitrate stream for each.
- **File size estimates** — uses the reported size, or estimates it from bitrate × duration when YouTube does not provide one.
- **Video + audio merging** — downloads the selected video stream plus the best audio and merges them into MP4 with FFmpeg.
- **Audio-only mode** — extracts the best audio track and converts it to MP3 (192 kbps).
- **Background downloads with live progress** — each download gets a session ID; progress, downloaded/total size, speed, ETA and status are available while it runs.
- **Retries** — up to 10 retries for downloads and fragments.
- **Cookie support** — use a `cookies.txt` file or read cookies directly from a local browser to access age-restricted videos.
- **Automatic cleanup** — a background task runs every 10 minutes and deletes finished or failed sessions and their files.
- **Safe filenames** — titles are sanitised and the download is served with a UTF-8 aware filename.
- **Deploy-ready** — includes a `Procfile` and `render.yaml` for running with Gunicorn.

## Responsible Use

This project is for personal and educational use. Only download content that you own or have explicit permission to download, and respect YouTube's Terms of Service and the copyright of content creators.

## Tech Stack

| Layer | Technology |
| --- | --- |
| Language | Python 3 (Render config pins 3.11.0) |
| Web framework | Flask 3.0 |
| CORS | Flask-CORS 4.0 |
| Media extraction | yt-dlp |
| Media processing | FFmpeg (stream merging, MP3 extraction) |
| JS runtime for yt-dlp | Node.js (configured via `js_runtimes`) |
| Configuration | python-dotenv |
| Production server | Gunicorn |
| Hosting config | Render (`render.yaml`), Procfile |

## Architecture

```mermaid
flowchart LR
    Client["Frontend / HTTP client"]

    subgraph Flask["Flask API (app.py)"]
        Info["POST /api/video-info"]
        Start["POST /api/start-download"]
        Progress["GET /api/progress/:id"]
        File["GET /api/file/:id"]
        Sessions[("In-memory sessions")]
        Worker["Download thread"]
        Cleanup["Cleanup thread<br/>(every 10 min)"]
    end

    YT["YouTube"]
    FF["FFmpeg"]
    Disk[("downloads/ folder")]

    Client --> Info --> YT
    Client --> Start --> Sessions
    Start --> Worker
    Worker -->|yt-dlp| YT
    Worker -->|progress hook| Sessions
    Worker --> FF --> Disk
    Client --> Progress --> Sessions
    Client --> File --> Disk
    Cleanup --> Sessions
    Cleanup --> Disk
```

**Download lifecycle**

1. `POST /api/video-info` — the client sends a URL and receives metadata plus available formats.
2. `POST /api/start-download` — the server creates a session, starts a background thread and returns a `session_id`.
3. `GET /api/progress/<session_id>` — the client polls until `status` is `Complete` (or `Error`).
4. `GET /api/file/<session_id>` — the client downloads the finished MP4/MP3.
5. Within about 10–20 minutes of finishing, the cleanup task removes the session and its file.

> Sessions are kept in memory, so they are lost when the server restarts and are not shared between multiple worker processes.

## Project Structure

```text
Youtube_Downloader_Backend/
├── app.py            # Flask app: routes, yt-dlp download logic, progress hooks, cleanup task
├── requirements.txt  # Python dependencies
├── Procfile          # Process definition: gunicorn app:app
├── render.yaml       # Render web service configuration
└── .gitignore        # Ignores venv, .env, cookies.txt, downloads/
```

## Getting Started

### Prerequisites

| Requirement | Why |
| --- | --- |
| **Python 3.8+** | Runs the Flask server |
| **FFmpeg** | Merges high-quality video and audio streams and converts audio to MP3 |
| **Node.js** | JavaScript runtime that yt-dlp is configured to use for YouTube's JS challenges |

### Installation

```bash
# 1. Clone the repository
git clone https://github.com/ghanshyamhadiya/Youtube_Downloader_Backend.git
cd Youtube_Downloader_Backend

# 2. Create a virtual environment
python -m venv .venv
```

Activate the virtual environment:

| Shell | Command |
| --- | --- |
| Windows (PowerShell) | `.venv\Scripts\Activate.ps1` |
| Windows (CMD) | `.venv\Scripts\activate.bat` |
| macOS / Linux | `source .venv/bin/activate` |

```bash
# 3. Install dependencies
pip install -r requirements.txt
```

### Environment Variables

Create a `.env` file in the project root (it is already listed in `.gitignore`). All variables are optional.

| Variable | Description | Default if unset |
| --- | --- | --- |
| `FFMPEG_PATH` | Path to the FFmpeg binary | Empty — yt-dlp looks for FFmpeg on your `PATH` |
| `DOWNLOAD_FOLDER` | Folder where downloaded files are stored temporarily | `downloads/` in the working directory |
| `COOKIE_FILE` | Path to a `cookies.txt` file, or `browser:<name>` to read cookies from a local browser | `cookies.txt` next to `app.py` |
| `PORT` | Port used by `python app.py` | `5000` |

### Run

```bash
python app.py
```

The API is available at `http://localhost:5000` (all routes are under `/api`). Check it with:

```bash
curl http://localhost:5000/api/health
```

## API Endpoints

| Method | Endpoint | Body / Params | Description |
| --- | --- | --- | --- |
| `GET` | `/api/health` | — | Health check, returns `{"status": "ok"}` |
| `POST` | `/api/video-info` | `{ "url": string }` | Returns `title`, `thumbnail`, `duration`, `author`, `view_count` and `formats` (each with `format_id`, `quality`, `resolution`, `ext`, `filesize`, `height`, `fps`, `vcodec`) |
| `POST` | `/api/start-download` | `{ "url": string, "format_id"?: string, "is_audio"?: boolean }` | Starts a background download and returns `{ "session_id": string }`. Without `format_id`, the best video + audio is used. |
| `GET` | `/api/progress/<session_id>` | — | Returns `progress`, `status`, `downloaded`, `total`, `speed`, `eta`, `title`, `ext`, `error` |
| `GET` | `/api/file/<session_id>` | — | Sends the finished file as an attachment (`video/mp4` or `audio/mpeg`). Returns `404` if it is not ready. |

**Example**

```bash
curl -X POST http://localhost:5000/api/video-info \
  -H "Content-Type: application/json" \
  -d '{"url": "https://www.youtube.com/watch?v=VIDEO_ID"}'
```

## Cookie Setup & Age-Restricted Videos

Age-restricted, members-only or private videos return a `Sign in to confirm your age` error unless the request is authenticated. You can provide cookies in two ways.

> If `COOKIE_FILE` points to a file that is missing or nearly empty, the backend automatically falls back to reading cookies from Google Chrome.

### Option A — Read cookies from your browser (local use)

Set `COOKIE_FILE` in `.env` to `browser:` followed by the browser name, for example `browser:chrome`, `browser:edge`, `browser:firefox` or `browser:opera`.

For this to work:

- **Local only** — the backend must run on the same machine as the browser.
- **Active session** — you must be logged in to YouTube in that browser.
- **Close the browser** — Chrome and Edge lock their cookie database while open, so close the browser fully before starting a download.
- **Same user account** — run the backend under the same OS user as the browser (not a different administrator account).

### Option B — Export a `cookies.txt` file (cloud servers)

Use this when deploying online (for example to Render) or if reading browser cookies fails.

1. Open Chrome or Edge and go to [youtube.com](https://www.youtube.com).
2. Make sure you are logged in to your Google/YouTube account (and that the account is 18+).
3. Install the **"Get cookies.txt LOCALLY"** extension from the Chrome Web Store.
4. Click the extension icon while on the YouTube tab, then click **Export**.
5. Copy the exported file into the project root and rename it to **`cookies.txt`**.
6. Open the file and check that it contains the **`LOGIN_INFO`**, **`SID`** and **`HSID`** entries. Without them YouTube will not recognise the session and age verification will fail.

> `cookies.txt` contains your login session. It is listed in `.gitignore` — never commit or share it.

## Deployment

The repository is set up for [Render](https://render.com/) and other Procfile-based hosts:

- **Build command:** `pip install -r requirements.txt`
- **Start command:** `gunicorn app:app`
- `render.yaml` sets `PYTHON_VERSION` and `FFMPEG_PATH` for the service.

The hosting environment must provide FFmpeg (and Node.js for yt-dlp's JS runtime). Supply `cookies.txt` (Option B) if you need age-restricted downloads.

## Related Repository

| Repo | Description |
| --- | --- |
| [Youtube_Downloader_Frontend](https://github.com/ghanshyamhadiya/Youtube_Downloader_Frontend) | React + Vite UI for this API |
| **Youtube_Downloader_Backend** (this repo) | Flask + yt-dlp API |

---

<div align="center">

### Author

**Ghanshyam Hadiya**

[![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?style=for-the-badge)](https://www.linkedin.com/in/ghanshyam-hadiya-13971b2bb/)
[![GitHub](https://img.shields.io/badge/GitHub-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/ghanshyamhadiya)
[![Portfolio](https://img.shields.io/badge/Portfolio-000000?style=for-the-badge&logo=vercel&logoColor=white)](https://ghanshyamhadiya.vercel.app/)

</div>
