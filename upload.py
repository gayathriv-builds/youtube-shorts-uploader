#!/usr/bin/env python3
"""
YouTube Shorts Uploader - Multi-Account
Uploads videos with scheduled publish times, respecting daily quota limits.

Usage:
    python upload.py --account channel-1 --yes
    python upload.py --account channel-2
    python upload.py --account channel-1 --start-date 2026-03-01
"""

import os
import sys
import json
import pickle
import argparse
import pytz
from datetime import datetime, timedelta
from pathlib import Path
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = ['https://www.googleapis.com/auth/youtube.upload']
BASE_DIR = Path(__file__).parent

# Load config
CONFIG_FILE = BASE_DIR / 'config.json'
if not CONFIG_FILE.exists():
    print("❌ config.json not found. Copy config.example.json to config.json and fill it in.")
    sys.exit(1)

with open(CONFIG_FILE) as f:
    config = json.load(f)

ACCOUNTS = {acc['id']: acc for acc in config['accounts']}
MAX_UPLOADS_PER_DAY = config.get('max_uploads_per_day', 6)
TIMES_EST = [tuple(t) for t in config.get('schedule_times_est', [[11, 0], [17, 0]])]
EST = pytz.timezone('US/Eastern')
UTC = pytz.UTC


def get_account_paths(account_id):
    account_dir = BASE_DIR / 'accounts' / account_id
    account_dir.mkdir(parents=True, exist_ok=True)
    return {
        'secrets': account_dir / 'client_secrets.json',
        'token': account_dir / 'token.pickle',
        'progress': account_dir / 'upload_progress.json',
        'content': Path(ACCOUNTS[account_id]['content_folder'])
    }


def load_progress(progress_file):
    if progress_file.exists():
        with open(progress_file, 'r') as f:
            return json.load(f)
    return {'uploaded': [], 'failed': [], 'video_ids': {}, 'start_date': None}


def save_progress(progress, progress_file):
    with open(progress_file, 'w') as f:
        json.dump(progress, f, indent=2)


def get_authenticated_service(paths):
    credentials = None

    if paths['token'].exists():
        with open(paths['token'], 'rb') as token:
            credentials = pickle.load(token)

    if not credentials or not credentials.valid:
        if credentials and credentials.expired and credentials.refresh_token:
            credentials.refresh(Request())
        else:
            if not paths['secrets'].exists():
                print(f"❌ client_secrets.json not found at {paths['secrets']}")
                print("Download it from Google Cloud Console and place it there.")
                sys.exit(1)
            flow = InstalledAppFlow.from_client_secrets_file(str(paths['secrets']), SCOPES)
            credentials = flow.run_local_server(port=8080)

        with open(paths['token'], 'wb') as token:
            pickle.dump(credentials, token)

    return build('youtube', 'v3', credentials=credentials)


def sanitize_description(text):
    text = text.replace('<', '').replace('>', '')
    return text[:4900] + '...' if len(text) > 4900 else text


def parse_captions_file(captions_path):
    """
    Parse captions.txt with sections:
        YOUTUBE TITLE
        ==================
        Your title here

        YOUTUBE DESCRIPTION
        ==================
        Your description here

        INSTAGRAM CAPTION
        ==================
        Your caption here
    """
    with open(captions_path, 'r', encoding='utf-8') as f:
        content = f.read()

    lines = content.strip().split('\n')
    current_section = None
    title_lines = []
    description_lines = []

    for line in lines:
        stripped = line.strip()
        if stripped == 'YOUTUBE TITLE':
            current_section = 'title'
        elif stripped == 'YOUTUBE DESCRIPTION':
            current_section = 'description'
        elif stripped == 'INSTAGRAM CAPTION':
            current_section = 'instagram'
        elif stripped.startswith('=' * 10):
            continue
        elif current_section == 'title' and stripped:
            title_lines.append(stripped)
        elif current_section == 'description':
            description_lines.append(line)

    title = ' '.join(title_lines) if title_lines else 'Video'
    description = sanitize_description('\n'.join(description_lines).strip())
    return title, description


def get_video_folders(content_path):
    folders = []
    for folder in sorted(content_path.iterdir()):
        if not folder.is_dir():
            continue
        video_file = next((f for f in folder.iterdir() if f.suffix == '.mp4'), None)
        captions_file = folder / 'captions.txt'
        if video_file and captions_file.exists():
            folders.append({
                'name': folder.name,
                'video_path': str(video_file),
                'captions_path': str(captions_file)
            })
    return folders


def generate_schedule(num_videos, start_index=0, start_date=None):
    if start_date is None:
        start_date = datetime.now(EST).date()
    elif isinstance(start_date, str):
        start_date = datetime.strptime(start_date, '%Y-%m-%d').date()

    days_to_skip = start_index // len(TIMES_EST)
    slot_in_day = start_index % len(TIMES_EST)
    current_date = start_date + timedelta(days=days_to_skip)
    min_schedule_time = datetime.now(EST) + timedelta(hours=1)

    schedule = []
    video_index = 0
    start_slot = slot_in_day

    while video_index < num_videos:
        for i, (hour, minute) in enumerate(TIMES_EST):
            if video_index >= num_videos:
                break
            if i < start_slot:
                continue
            est_time = EST.localize(datetime(current_date.year, current_date.month, current_date.day, hour, minute))
            if est_time >= min_schedule_time:
                schedule.append(est_time.astimezone(UTC))
                video_index += 1
        current_date += timedelta(days=1)
        start_slot = 0

    return schedule


def upload_video(youtube, video_path, title, description, scheduled_time, tags):
    body = {
        'snippet': {
            'title': title[:100],
            'description': description[:5000],
            'tags': tags,
            'categoryId': '28'
        },
        'status': {
            'privacyStatus': 'private',
            'publishAt': scheduled_time.strftime('%Y-%m-%dT%H:%M:%S.000Z'),
            'selfDeclaredMadeForKids': False
        }
    }

    media = MediaFileUpload(video_path, mimetype='video/mp4', resumable=True, chunksize=1024 * 1024)
    request = youtube.videos().insert(part='snippet,status', body=body, media_body=media)

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"    Uploading... {int(status.progress() * 100)}%")
    return response


def main():
    parser = argparse.ArgumentParser(description='YouTube Shorts Uploader')
    parser.add_argument('--account', required=True, choices=ACCOUNTS.keys(), help='Account ID from config.json')
    parser.add_argument('--yes', action='store_true', help='Skip confirmation prompt')
    parser.add_argument('--start-date', type=str, help='Schedule start date (YYYY-MM-DD)')
    args = parser.parse_args()

    account = ACCOUNTS[args.account]
    paths = get_account_paths(args.account)

    print(f"YouTube Shorts Uploader — {account['name']}")
    print("=" * 50)

    progress = load_progress(paths['progress'])
    uploaded_count = len(progress['uploaded'])

    if args.start_date:
        progress['start_date'] = args.start_date
        save_progress(progress, paths['progress'])
    start_date = progress.get('start_date') or datetime.now(EST).strftime('%Y-%m-%d')

    print(f"\nUploaded so far: {uploaded_count}")
    print(f"Schedule start:  {start_date}")

    if not paths['content'].exists():
        print(f"❌ Content folder not found: {paths['content']}")
        print("Check the content_folder path in config.json")
        sys.exit(1)

    all_folders = get_video_folders(paths['content'])
    remaining = [f for f in all_folders if f['name'] not in progress['uploaded']]

    print(f"Total videos:    {len(all_folders)}")
    print(f"Remaining:       {len(remaining)}")

    if not remaining:
        print("\n✅ All videos uploaded!")
        return

    to_upload = remaining[:MAX_UPLOADS_PER_DAY]
    schedule = generate_schedule(len(to_upload), start_index=uploaded_count, start_date=start_date)

    print(f"\n{'=' * 50}")
    print("TODAY'S UPLOADS")
    print('=' * 50)
    for i, (folder, sched_time) in enumerate(zip(to_upload, schedule)):
        title, _ = parse_captions_file(folder['captions_path'])
        est_time = sched_time.astimezone(EST)
        print(f"{i + 1}. {title[:50]}...")
        print(f"   Publish: {est_time.strftime('%Y-%m-%d %I:%M %p EST')}\n")

    videos_left = len(remaining) - len(to_upload)
    days_left = (videos_left + MAX_UPLOADS_PER_DAY - 1) // MAX_UPLOADS_PER_DAY if videos_left > 0 else 0
    print(f"After today: {videos_left} remaining (~{days_left} more days)")

    print(f"\n{'=' * 50}")
    confirm = 'yes' if args.yes else input("Proceed with upload? (yes/no): ").strip().lower()
    if confirm != 'yes':
        print("Cancelled.")
        return

    print("\nAuthenticating...")
    youtube = get_authenticated_service(paths)
    print("✅ Authenticated\n")

    successful = failed = 0
    for i, (folder, sched_time) in enumerate(zip(to_upload, schedule)):
        try:
            title, description = parse_captions_file(folder['captions_path'])
            est_time = sched_time.astimezone(EST)
            print(f"[{i + 1}/{len(to_upload)}] {folder['name']}")
            print(f"  Title:   {title[:50]}...")
            print(f"  Publish: {est_time.strftime('%Y-%m-%d %I:%M %p EST')}")

            response = upload_video(youtube, folder['video_path'], title, description, sched_time, account['tags'])
            video_id = response.get('id')
            print(f"  ✅ https://youtube.com/shorts/{video_id}\n")

            progress['uploaded'].append(folder['name'])
            progress['video_ids'][folder['name']] = video_id
            save_progress(progress, paths['progress'])
            successful += 1

        except Exception as e:
            error_msg = str(e)
            print(f"  ❌ {error_msg}\n")
            if 'quotaExceeded' in error_msg:
                print("Quota exceeded — run again tomorrow after quota resets (midnight PT / 1:30 PM IST)")
                break
            progress['failed'].append({'name': folder['name'], 'error': error_msg})
            save_progress(progress, paths['progress'])
            failed += 1

    print('=' * 50)
    print(f"Uploaded: {successful}  |  Failed: {failed}  |  Total: {len(progress['uploaded'])}/{len(all_folders)}")
    if len(progress['uploaded']) < len(all_folders):
        print(f"\nRun again tomorrow:  python upload.py --account {args.account} --yes")


if __name__ == '__main__':
    main()
