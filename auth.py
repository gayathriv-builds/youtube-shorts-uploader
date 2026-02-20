#!/usr/bin/env python3
"""
Authenticate YouTube accounts (one-time setup per account).
Run this before using upload.py for the first time on a new machine.

Usage:
    python auth.py --account channel-1
    python auth.py --all
"""

import sys
import json
import pickle
import argparse
from pathlib import Path
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ['https://www.googleapis.com/auth/youtube.upload']
BASE_DIR = Path(__file__).parent

CONFIG_FILE = BASE_DIR / 'config.json'
if not CONFIG_FILE.exists():
    print("❌ config.json not found. Copy config.example.json to config.json and fill it in.")
    sys.exit(1)

with open(CONFIG_FILE) as f:
    config = json.load(f)

ACCOUNTS = {acc['id']: acc['name'] for acc in config['accounts']}


def authenticate(account_id):
    account_dir = BASE_DIR / 'accounts' / account_id
    account_dir.mkdir(parents=True, exist_ok=True)
    secrets_file = account_dir / 'client_secrets.json'
    token_file = account_dir / 'token.pickle'

    print(f"\nAuthenticating: {ACCOUNTS[account_id]}")
    print("=" * 50)

    if not secrets_file.exists():
        print(f"❌ client_secrets.json not found at:\n   {secrets_file}")
        print("\nTo fix: download OAuth credentials from Google Cloud Console")
        print("and place the file at the path above.")
        return False

    if token_file.exists():
        print("✅ Already authenticated (token exists).")
        return True

    print("Opening browser — log into the correct YouTube account...")
    flow = InstalledAppFlow.from_client_secrets_file(str(secrets_file), SCOPES)
    credentials = flow.run_local_server(port=8080)

    with open(token_file, 'wb') as token:
        pickle.dump(credentials, token)

    print("✅ Authentication saved.")
    return True


def main():
    parser = argparse.ArgumentParser(description='YouTube Account Authenticator')
    parser.add_argument('--account', choices=ACCOUNTS.keys(), help='Account ID from config.json')
    parser.add_argument('--all', action='store_true', help='Authenticate all accounts')
    args = parser.parse_args()

    if args.all:
        for account_id in ACCOUNTS:
            authenticate(account_id)
            input("\nPress Enter to continue to next account...")
    elif args.account:
        authenticate(args.account)
    else:
        print("Usage:")
        for account_id in ACCOUNTS:
            print(f"  python auth.py --account {account_id}")
        print("  python auth.py --all")


if __name__ == '__main__':
    main()
