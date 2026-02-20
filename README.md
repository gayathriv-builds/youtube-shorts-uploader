# YouTube Shorts Uploader

Automates uploading YouTube Shorts across multiple channels with scheduled publish times. Respects YouTube's daily API quota limits and tracks upload progress so you can run it daily without re-uploading.

## Features

- Multi-channel support (unlimited accounts via config)
- Scheduled publish times (set your preferred times in config)
- Daily quota management (caps uploads per day automatically)
- Progress tracking (resumes where it left off)
- Reads title, description, and tags from a simple `captions.txt` per video

---

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure your accounts

```bash
cp config.example.json config.json
```

Edit `config.json` with your channel details:

```json
{
  "max_uploads_per_day": 6,
  "schedule_times_est": [[11, 0], [17, 0]],
  "accounts": [
    {
      "id": "my-channel",
      "name": "My Channel Name",
      "content_folder": "/path/to/your/videos",
      "tags": ["Shorts", "Tech"]
    }
  ]
}
```

### 3. Add Google OAuth credentials

For each account:

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a project → Enable **YouTube Data API v3**
3. Create **OAuth 2.0 credentials** (Desktop app type)
4. Download as `client_secrets.json`
5. Place it at `accounts/<account-id>/client_secrets.json`

### 4. Authenticate (one-time per account)

```bash
python auth.py --account my-channel
# or all at once:
python auth.py --all
```

A browser window will open — log into the correct YouTube account.

---

## Usage

### Upload today's batch

```bash
python upload.py --account my-channel
```

Add `--yes` to skip the confirmation prompt:

```bash
python upload.py --account my-channel --yes
```

Set a custom schedule start date:

```bash
python upload.py --account my-channel --start-date 2026-03-01 --yes
```

### Automate with a shell script

```bash
./daily_upload.sh my-channel
```

Run this daily after YouTube's quota resets (midnight Pacific Time).

---

## Video folder structure

Each video needs its own folder inside your `content_folder`:

```
content_folder/
├── video-name-1/
│   ├── video.mp4
│   └── captions.txt
├── video-name-2/
│   ├── video.mp4
│   └── captions.txt
```

### captions.txt format

```
YOUTUBE TITLE
==========
Your video title here

YOUTUBE DESCRIPTION
==========
Your description here.

#hashtag1 #hashtag2

INSTAGRAM CAPTION
==========
Caption for Instagram (ignored by this script)
```

---

## Quota limits

YouTube allows **~6 video uploads per day** per Google Cloud project (10,000 units/day, ~1,600 per upload). The script enforces this limit automatically.

Quota resets at **midnight Pacific Time** (1:30 PM IST).

---

## Project structure

```
youtube-uploader/
├── upload.py              ← main upload script
├── auth.py                ← one-time auth per account
├── daily_upload.sh        ← shell script for daily automation
├── config.json            ← your config (gitignored)
├── config.example.json    ← template
├── requirements.txt
└── accounts/
    └── <account-id>/
        ├── client_secrets.json   ← from Google Cloud (gitignored)
        ├── token.pickle          ← auto-generated auth token (gitignored)
        └── upload_progress.json  ← tracks what's uploaded (gitignored)
```
