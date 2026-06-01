from flask import Flask, request, jsonify, Response, send_file
from flask_cors import CORS
import yt_dlp
import os
import re
from uuid import uuid4
import threading
import time
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

CORS(app, resources={
    r"/api/*": {
        "origins": ["http://localhost:5173", "http://127.0.0.1:5173", "*"],
        "methods": ["GET", "POST", "OPTIONS"],
        "allow_headers": ["Content-Type"],
        "max_age": 3600
    }
})

FFMPEG_PATH = os.getenv('FFMPEG_PATH', '')
DOWNLOAD_FOLDER = os.getenv('DOWNLOAD_FOLDER', os.path.join(os.getcwd(), 'downloads'))

def get_cookie_opts():
    cookie_env = os.getenv('COOKIE_FILE', 'cookies.txt')
    if cookie_env.startswith('browser:'):
        browser_name = cookie_env.split(':', 1)[1]
        return {'cookiesfrombrowser': (browser_name,)}
    
    if os.path.isabs(cookie_env):
        path = cookie_env
    else:
        path = os.path.abspath(os.path.join(os.path.dirname(__file__), cookie_env))
        
    if os.path.exists(path) and os.path.getsize(path) > 100:
        return {'cookiefile': path}
        
    # Automatic fallback: if cookies.txt is missing/empty, automatically adapt cookies from Chrome
    return {'cookiesfrombrowser': ('chrome',)}

if not os.path.exists(DOWNLOAD_FOLDER):
    os.makedirs(DOWNLOAD_FOLDER)

sessions = {}

def sanitize_filename(filename):
    return re.sub(r'[<>:"/\\|?*]', '', filename).strip()[:120]

def format_filesize(bytes_size):
    if not bytes_size:
        return 'Unknown'
    units = ['B', 'KB', 'MB', 'GB']
    size = float(bytes_size)
    for unit in units:
        if size < 1024.0:
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} TB"

def format_duration(seconds):
    if not seconds:
        return 'N/A'
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"

def make_progress_hook(session_id):
    def hook(d):
        if session_id not in sessions:
            return
        if d['status'] == 'downloading':
            total = d.get('total_bytes') or d.get('total_bytes_estimate', 1)
            downloaded = d.get('downloaded_bytes', 0)
            percent = min((downloaded / total) * 100, 99) if total > 0 else 0
            sessions[session_id]['progress'] = percent
            sessions[session_id]['downloaded'] = format_filesize(downloaded)
            sessions[session_id]['total'] = format_filesize(total)
            sessions[session_id]['speed'] = d.get('_speed_str') or str(d.get('speed', 'N/A'))
            sessions[session_id]['eta'] = d.get('_eta_str', 'N/A')
        elif d['status'] == 'finished':
            sessions[session_id]['progress'] = 99
            sessions[session_id]['status'] = 'Merging...'
    return hook

def safe_content_disposition(filename):
    try:
        ascii_name = re.sub(r'[^\x00-\x7F]', '_', filename)
        return f'attachment; filename="{ascii_name}"; filename*=UTF-8\'\'{filename.encode("utf-8").decode("latin1")}'
    except:
        return f'attachment; filename="video.mp4"'

@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'ok'}), 200

@app.route('/api/video-info', methods=['POST'])
def get_video_info():
    data = request.get_json()
    url = data.get('url')
    if not url:
        return jsonify({'error': 'URL is required'}), 400

    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'skip_download': True,
        'ffmpeg_location': FFMPEG_PATH,
        'http_headers': {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'},
        'js_runtimes': {'node': {}},
        'remote_components': ['ejs:github'],
        **get_cookie_opts(),
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

        formats = []
        seen = set()
        duration = info.get('duration') or 0

        raw_formats = list(info.get('formats', []))
        # Sort by height descending, then by bitrate/filesize descending to keep the best quality formats
        raw_formats.sort(key=lambda x: (
            x.get('height') or 0,
            x.get('tbr') or x.get('vbr') or 0,
            x.get('filesize') or x.get('filesize_approx') or 0
        ), reverse=True)

        for f in raw_formats:
            height = f.get('height')
            if not height or height < 144: continue

            # Deduplicate by height only — keep highest bitrate per resolution
            key = str(height)
            if key in seen: continue
            seen.add(key)

            # Estimate filesize from bitrate × duration if not provided
            filesize = f.get('filesize') or f.get('filesize_approx') or 0
            if not filesize and duration:
                tbr = f.get('tbr')  # total bitrate in kbps
                if tbr:
                    filesize = int(tbr * 1000 / 8 * duration)  # bits to bytes

            formats.append({
                'format_id': f['format_id'],
                'quality': f"{height}p",
                'resolution': f"{f.get('width', '?')}x{height}",
                'ext': f.get('ext', 'mp4'),
                'filesize': format_filesize(filesize),
                'height': height,
                'fps': f.get('fps', 30),
                'vcodec': f.get('vcodec', 'unknown')[:10],
            })

        formats.sort(key=lambda x: x['height'], reverse=True)

        return jsonify({
            'title': info.get('title', 'Unknown'),
            'thumbnail': info.get('thumbnail', ''),
            'duration': format_duration(info.get('duration')),
            'author': info.get('uploader', 'Unknown'),
            'view_count': info.get('view_count', 0),
            'formats': formats[:25]
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/start-download', methods=['POST'])
def start_download():
    data = request.get_json()
    url = data.get('url')
    format_id = data.get('format_id')
    is_audio = data.get('is_audio', False)

    if not url:
        return jsonify({'error': 'URL is required'}), 400

    session_id = str(uuid4())
    sessions[session_id] = {
        'progress': 0,
        'title': '',
        'ext': 'mp3' if is_audio else 'mp4',
        'file': None,
        'error': None,
        'is_audio': is_audio,
        'status': 'Starting...',
        'downloaded': '0 B',
        'total': 'Unknown',
        'speed': 'N/A',
        'eta': 'N/A'
    }

    def download_thread():
        try:
            with yt_dlp.YoutubeDL({
                'quiet': True,
                'no_warnings': True,
                'skip_download': True,
                'ffmpeg_location': FFMPEG_PATH,
                'js_runtimes': {'node': {}},
                'remote_components': ['ejs:github'],
                **get_cookie_opts(),
            }) as ydl:
                info = ydl.extract_info(url, download=False)
                title = sanitize_filename(info.get('title', 'video'))

            sessions[session_id]['title'] = title
            sessions[session_id]['status'] = 'Downloading...'

            output_template = os.path.join(DOWNLOAD_FOLDER, f'{title}_{session_id}.%(ext)s')
            hook = make_progress_hook(session_id)

            if is_audio:
                opts = {
                    'format': 'bestaudio/best',
                    'outtmpl': output_template,
                    'quiet': True,
                    'postprocessors': [{'key': 'FFmpegExtractAudio', 'preferredcodec': 'mp3', 'preferredquality': '192'}],
                    'progress_hooks': [hook],
                    'ffmpeg_location': FFMPEG_PATH,
                    'retries': 10,
                    'js_runtimes': {'node': {}},
                    'remote_components': ['ejs:github'],
                    **get_cookie_opts(),
                }
            else:
                fmt = f'{format_id}+bestaudio/best' if format_id else 'bestvideo+bestaudio/best'
                opts = {
                    'format': fmt,
                    'outtmpl': output_template,
                    'quiet': True,
                    'no_warnings': True,
                    'merge_output_format': 'mp4',
                    'progress_hooks': [hook],
                    'ffmpeg_location': FFMPEG_PATH,
                    'retries': 10,
                    'fragment_retries': 10,
                    'prefer_ffmpeg': True,
                    'js_runtimes': {'node': {}},
                    'remote_components': ['ejs:github'],
                    **get_cookie_opts(),
                }

            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([url])

            # Find file
            prefix = f'{title}_{session_id}.'
            files = [f for f in os.listdir(DOWNLOAD_FOLDER) if f.startswith(prefix)]
            if files:
                latest = max(files, key=lambda f: os.path.getmtime(os.path.join(DOWNLOAD_FOLDER, f)))
                file_path = os.path.join(DOWNLOAD_FOLDER, latest)
                sessions[session_id]['file'] = file_path
                sessions[session_id]['ext'] = latest.split('.')[-1] if '.' in latest else 'mp4'

            sessions[session_id]['progress'] = 100
            sessions[session_id]['status'] = 'Complete'

        except Exception as e:
            if session_id in sessions:
                sessions[session_id]['error'] = str(e)
                sessions[session_id]['status'] = 'Error'
            print(f"Download error: {str(e)}")

    threading.Thread(target=download_thread, daemon=True).start()
    return jsonify({'session_id': session_id})

@app.route('/api/progress/<session_id>', methods=['GET'])
def get_progress(session_id):
    session = sessions.get(session_id)
    if session:
        return jsonify(session)
    return jsonify({'error': 'Session not found'}), 404

@app.route('/api/file/<session_id>', methods=['GET'])
def get_file(session_id):
    session = sessions.get(session_id)
    if not session or not session.get('file'):
        return jsonify({'error': 'File not ready'}), 404

    file_path = session['file']
    if not os.path.exists(file_path):
        return jsonify({'error': 'File not found'}), 404

    try:
        filename = f"{session.get('title', 'video')}.{session.get('ext', 'mp4')}"
        mimetype = 'audio/mpeg' if session.get('is_audio') else 'video/mp4'

        # Use send_file - do NOT delete the file immediately (let cleanup handle it later)
        return send_file(
            file_path,
            as_attachment=True,
            download_name=filename,
            mimetype=mimetype
        )
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# Cleanup old completed sessions after 10 minutes
def cleanup_task():
    while True:
        time.sleep(600)
        for sid in list(sessions.keys()):
            s = sessions.get(sid)
            if s and (s.get('progress') == 100 or s.get('error')):
                if s.get('file') and os.path.exists(s['file']):
                    try:
                        os.remove(s['file'])
                    except:
                        pass
                sessions.pop(sid, None)

threading.Thread(target=cleanup_task, daemon=True).start()

if __name__ == '__main__':
    print("UltraDownloader Backend Ready!")
    port = int(os.getenv('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)