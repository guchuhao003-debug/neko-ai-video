# FluxSave Video MVP

FluxSave Video is a lightweight video download MVP built with FastAPI, yt-dlp,
React, Vite, and Tailwind CSS.

## Features

- Analyze a video URL with yt-dlp.
- Show title, platform, thumbnail, duration, and available formats.
- Create a background download task.
- Track download progress from the browser.
- Download the completed local file.
- Keep advanced platform-limit strategies opt-in through environment variables.

## Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

## Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`.


## Platform-limit configuration

Some YouTube videos may return title and thumbnail but no selectable formats when
YouTube asks yt-dlp to sign in, confirm the client is not a bot, or provide a PO
Token. The MVP now keeps this complexity on the server side instead of asking end
users to paste cookies.

### Public deployment strategy

For a public website, do not rely on each user providing cookies. Use these layers
instead:

1. Default mode: let yt-dlp parse public videos without credentials.
2. PO Token Provider mode: run the bundled `bgutil-ytdlp-pot-provider` service so
   yt-dlp can request YouTube PO Tokens automatically. Full YouTube extraction
   also requires a supported JavaScript runtime; current yt-dlp releases require
   Node.js 22 or newer.
3. Operator enhanced mode: for channels/videos that still trigger account-level
   login checks, configure a dedicated deployment account through
   `YT_DLP_COOKIES_FILE` on the server. This is an operator credential, not a user
   input field, and should be isolated from personal accounts.
4. Network mode: route traffic through a clean regional proxy when the server IP
   is flagged or geo-restricted.

```powershell
# Optional: custom PO Token Provider URL. Defaults to local port 4416 when running.
$env:YT_DLP_YOUTUBE_POT_PROVIDER_URL="http://127.0.0.1:4416"

# Optional: disable backend autostart of the bundled provider.
$env:YT_DLP_YOUTUBE_POT_PROVIDER_AUTOSTART="0"

# Optional: deployment-level Netscape cookies.txt from a dedicated service account.
$env:YT_DLP_COOKIES_FILE="D:\path\to\cookies.txt"

# Optional: proxy for region/network restricted platforms.
$env:YT_DLP_PROXY="http://127.0.0.1:7890"

# Optional: YouTube clients and static PO Token, comma separated.
# Prefer the Provider service above; static tokens can expire or be video-bound.
$env:YT_DLP_YOUTUBE_PLAYER_CLIENTS="mweb,web"
$env:YT_DLP_YOUTUBE_PO_TOKEN="mweb.gvs+YOUR_BASE64URL_TOKEN"
```

### Douyin multi-quality strategy

The Douyin web detail endpoint currently requires fresh challenge cookies and may
return an empty response even for public videos. The backend therefore uses two
cookie-free application paths:

1. Query a configurable public metadata service for the native `video.bit_rate`
   ladder. This exposes the original 1080P, 720P, and 480P-class streams when the
   platform returns them.
2. Fall back to the anonymous Douyin share page when the metadata service is
   unavailable. Missing lower quality cards are generated locally with FFmpeg.

Only the public video id is sent to the metadata service. No browser cookie,
account token, or login session is read from the end user.

```powershell
# Optional: self-host the open-source metadata API and override the default demo.
$env:YT_DLP_DOUYIN_METADATA_API_URL="https://your-service.example/api/douyin/web/fetch_one_video"

# Optional: disable the metadata API. The anonymous share-page source remains
# available, and FFmpeg generates its missing lower quality versions.
$env:YT_DLP_DOUYIN_METADATA_API_URL=""

# Optional: Douyin-only server-side cookies for videos that no longer expose
# metadata to anonymous share pages. Keep these out of frontend code and logs.
$env:YT_DLP_DOUYIN_COOKIES_FILE="D:\path\to\douyin-cookies.txt"
$env:YT_DLP_DOUYIN_COOKIE="sessionid=...; ttwid=..."
```

The backend retries all CDN candidates because individual Douyin media URLs can
return TLS errors or non-video 403 payloads. Generated qualities require FFmpeg.

### Bilibili high-quality strategy

Bilibili commonly returns only low resolutions such as 360P/480P to anonymous
requests. 1080P, 1080P+, 2K, and 4K depend on both the uploaded source quality
and the permission level of the account used to access the video. For a public
site, do not ask end users to paste cookies in the browser. Configure a dedicated
server-side Bilibili service account instead:

```powershell
# Optional: Bilibili-only Netscape cookies.txt from a dedicated deployment account.
$env:YT_DLP_BILIBILI_COOKIES_FILE="D:\\path\\to\\bilibili-cookies.txt"

# Optional: Bilibili Cookie header from a dedicated deployment account.
# Keep this out of source control, logs, analytics, and frontend code.
$env:YT_DLP_BILIBILI_COOKIE="SESSDATA=...; bili_jct=...; DedeUserID=..."
```

When these variables are configured, the backend passes them to yt-dlp only for
Bilibili/Bilibili CDN requests. If the video source and account support higher
quality, the frontend format list will show 1080P, 2K, or 4K options and the
automatic recommendation will select the highest broadly compatible video+audio
format.


Restart the backend after changing environment variables. PO Token Provider helps
with many YouTube PO-token/403 cases, but it cannot guarantee bypassing every
login or bot check. If YouTube requires an authenticated account, use a dedicated
server-side account and keep credentials out of logs, databases, and analytics.
## Tests

```powershell
cd backend
pytest
```

## Notes

- Only download videos that you have the right to save.
- DRM or paywall bypass is intentionally unsupported.
- Cookie, proxy, browser-cookie import, PO Token, and platform-specific overrides
  are supported as explicit environment-variable configuration and stay disabled
  unless configured.
- FFmpeg is recommended for best-quality audio/video merging.





