# StreamArch - YouTube Downloader Backend

A robust Flask-based backend that handles extracting metadata and downloading YouTube videos in high quality (up to 4K) by wrapping `yt-dlp` and integrating with `ffmpeg` for media stream merging. It uses Node.js as a JS runtime and supports cookie authentication to bypass bot challenges.

## Prerequisites

Ensure you have the following installed on your system:
1. **Python 3.8+**
2. **Node.js** (Used as the JavaScript challenge solver runtime for `yt-dlp`)
3. **FFmpeg** (Required to merge high-quality video and audio streams)

---

## Configuration

Create a `.env` file in the root of the backend directory (`Yt_Backend/`) with the following variables:

```env
FFMPEG_PATH=C:\ffmpeg\bin\ffmpeg.exe
SECRET_KEY=your-random-secret-key-here
DOWNLOAD_FOLDER=downloads
COOKIE_FILE=cookies.txt
PORT=5000
```

---

## Cookie Setup & Bypassing Age Restrictions

If you attempt to download an age-restricted, members-only, or private video, you will see a `Sign in to confirm your age` error. You can authenticate your session using either of the following two methods:

### Option A: Automatic Browser Cookies (Recommended for Local Use)
The backend can read and decrypt active session cookies directly from your web browser. 

1. Edit your `.env` file and set the `COOKIE_FILE` variable:
   ```env
   # Grabs cookies from Google Chrome
   COOKIE_FILE=browser:chrome
   ```
   *(You can also use `browser:edge`, `browser:firefox`, or `browser:opera`)*
2. **Requirements for this to work:**
   * **Local Run Only:** The backend must be running on the same PC as your browser.
   * **Active Session:** You must be logged into YouTube on that browser.
   * **Close the Browser:** Completely close your browser (Chrome/Edge) before starting a download, as browsers lock their cookie databases while open.
   * **Permissions:** Run the backend terminal under the same Windows user account as your browser (do not run as a different administrator account).

---

### Option B: Exporting Cookies to a File (Best for Cloud Servers)
If you deploy this application online (e.g. to Render) or if browser decryption fails:

1. Open Chrome or Edge and go to [youtube.com](https://www.youtube.com).
2. **Make sure you are logged in** to your Google/YouTube account (and that the account is 18+).
3. Install the browser extension **"Get cookies.txt LOCALLY"** (available on the Chrome Web Store).
4. Click the extension icon while on the YouTube homepage tab.
5. Click **Export** to download the text file.
6. Copy the exported file into your `Yt_Backend` folder and rename it to **`cookies.txt`**.
7. **Verify:** Open the file in a text editor and ensure it contains the lines for **`LOGIN_INFO`**, **`SID`**, and **`HSID`**. If these lines are missing, YouTube will not recognize your login session and age verification will fail.

---

## Installation & Setup

1. Navigate to the backend directory:
   ```bash
   cd Yt_Backend
   ```

2. Create a virtual environment:
   ```bash
   python -m venv .venv
   ```

3. Activate the virtual environment:
   * **Windows (PowerShell):**
     ```powershell
     .venv\Scripts\Activate.ps1
     ```
   * **Windows (CMD):**
     ```cmd
     .venv\Scripts\activate.bat
     ```
   * **macOS/Linux:**
     ```bash
     source .venv/bin/activate
     ```

4. Install the required dependencies:
   ```bash
   pip install -r requirements.txt
   ```

---

## Running the Backend

Start the development server using:
```bash
python app.py
```
The backend server will run on `http://localhost:5000`.

---

Developed and Maintained by: **Ghanshyam Hadiya**
