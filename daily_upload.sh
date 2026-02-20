#!/bin/bash
# Run this daily after YouTube quota resets (midnight PT / 1:30 PM IST)
# Usage: ./daily_upload.sh channel-1

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ACCOUNT="${1:-channel-1}"

cd "$SCRIPT_DIR"
python3 upload.py --account "$ACCOUNT" --yes >> upload_log.txt 2>&1
echo "------- $(date) -------" >> upload_log.txt
