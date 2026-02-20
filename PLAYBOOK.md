# YouTube Shorts Uploader — Playbook

## What This Does

Automatically uploads YouTube Shorts to multiple channels. Reads video files from per-channel folders, respects YouTube's daily upload limits, and posts at scheduled times (11am and 5pm EST by default).

---

## How It Works

```
config.json (account list)
    ↓
upload.py reads per-channel content_folder
    ↓
Checks how many uploads happened today (≤ max_uploads_per_day)
    ↓
For each unwatched video: uploads via YouTube Data API v3
    ↓
Marks file as uploaded (moves or flags it)
    ↓
Schedules publish time at next available slot (11am / 5pm EST)
```

---

## File Map

| File | Purpose |
|------|---------|
| `upload.py` | Main script — reads config, iterates accounts, uploads videos |
| `auth.py` | Handles per-account OAuth2 flow, generates `token.pickle` files |
| `daily_upload.sh` | Shell wrapper — run this via cron or manually |
| `config.json` | Your account config (copy from `config.example.json`) |
| `config.example.json` | Template — shows all required fields |
| `requirements.txt` | Python deps — google-auth, google-api-python-client |
| `.gitignore` | Excludes `token.pickle`, `client_secrets.json`, `.env` |

---

## Setup From Scratch

### Step 1: Google Cloud — Enable API

1. Go to [console.cloud.google.com](https://console.cloud.google.com)
2. Create a new project (or select existing)
3. **APIs & Services → Library** → search "YouTube Data API v3" → Enable
4. **APIs & Services → Credentials** → Create Credentials → **OAuth 2.0 Client ID**
5. Application type: **Desktop app**
6. Download the JSON → save as `client_secrets.json` in the repo root
7. **Do NOT commit this file** (it's in `.gitignore`)

### Step 2: Configure Accounts

```bash
cp config.example.json config.json
```

Edit `config.json`:

```json
{
  "max_uploads_per_day": 6,
  "schedule_times_est": [[11, 0], [17, 0]],
  "accounts": [
    {
      "id": "channel-slug",
      "name": "My Channel Name",
      "content_folder": "/absolute/path/to/videos/channel-slug",
      "tags": ["Shorts", "Tech"]
    }
  ]
}
```

- `id` — internal slug, used for the token pickle filename (`token_channel-slug.pickle`)
- `content_folder` — absolute path to folder containing `.mp4` files to upload
- `tags` — added to every video from this channel

### Step 3: Authenticate Each Account

Run once per account — opens browser for Google OAuth:

```bash
pip install -r requirements.txt
python auth.py --account channel-slug
```

This creates `token_channel-slug.pickle`. Repeat for every account in config.json.

### Step 4: Create Content Folders

Create the folders defined as `content_folder` in config.json and drop `.mp4` files in them.

### Step 5: Run

```bash
bash daily_upload.sh
# or directly:
python upload.py
```

### Step 6: Automate (optional)

Add to crontab to run daily:

```bash
crontab -e
# Add:
0 10 * * * /path/to/repo/daily_upload.sh >> /path/to/repo/upload.log 2>&1
```

---

## Daily Usage

1. Drop new `.mp4` files into each channel's `content_folder`
2. Script picks them up automatically on next run
3. Max 6 uploads/day per channel (configurable)
4. Posts are scheduled at 11am and 5pm EST

---

## Key Learnings & Gotchas

### Authentication
- `client_secrets.json` is the app credential — one file covers all channels
- `token_*.pickle` is the per-account OAuth token — generated once, auto-refreshed
- First run per account **requires browser** (interactive OAuth) — can't be headless
- If a token expires and can't refresh, delete the `.pickle` file and re-run `auth.py`

### API Quotas
- YouTube Data API v3 has a **10,000 unit/day quota** by default
- Each video upload costs ~1,600 units
- 6 uploads/day ≈ 9,600 units — leaves a small buffer
- To increase quota: Google Cloud Console → APIs → YouTube Data API v3 → Quotas → Request increase

### Video Requirements for Shorts
- Must be **vertical** (9:16 aspect ratio, 1080×1920)
- Must be **≤ 60 seconds** to be classified as a Short
- Format: MP4

### Paths
- All paths in `config.json` must be **absolute paths**
- `upload.py` uses `Path(__file__).parent` for its own files — portable
- The `content_folder` paths are machine-specific — update them when moving to a new machine

### Common Errors
| Error | Fix |
|-------|-----|
| `client_secrets.json not found` | Download from Google Cloud Console and place in repo root |
| `Token has been expired or revoked` | Delete the `.pickle` file, re-run `auth.py --account <id>` |
| `Quota exceeded` | Wait until midnight Pacific time for quota reset |
| `Video not eligible for Shorts` | Check aspect ratio and duration — must be 9:16 and ≤60s |

---

## When Replicating on a New Machine

1. Clone the repo
2. `pip install -r requirements.txt`
3. Copy `client_secrets.json` from old machine (or download fresh from Google Cloud)
4. Update `content_folder` paths in `config.json` to new machine's paths
5. Re-run `python auth.py --account <id>` for each account (new tokens needed per machine)
6. Copy video files to new `content_folder` locations
