#!/usr/bin/env bash
set -euo pipefail
echo "Create a Google Sheet named Job Application Tracker."
echo "Create a tab named Applications and paste this header row into A1:"
echo "Created At,Recruiter Email,Original Subject,Category,Company,Role,Thread ID,Message ID,Status,Last Follow-up At,Notes"
echo "Then set GOOGLE_SHEET_ID to the spreadsheet ID from its URL."
