"""One-time helper to get a free Google OAuth Refresh Token for YouTube Upload + Google Sheets.
1. Create a Desktop App OAuth Client ID in Google Cloud Console (enable YouTube Data API v3 + Google Sheets API).
2. Download client_secret.json and run:
   python longform/cloud/get_google_oauth_token.py path/to/client_secret.json
3. Copy the printed GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REFRESH_TOKEN into GitHub Repo Secrets.
"""
import json, sys
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    'https://www.googleapis.com/auth/spreadsheets',
    'https://www.googleapis.com/auth/youtube.upload',
    'https://www.googleapis.com/auth/youtube.readonly',
]

if len(sys.argv) < 2:
    print('Usage: python get_google_oauth_token.py <client_secret.json>')
    sys.exit(1)

flow = InstalledAppFlow.from_client_secrets_file(sys.argv[1], SCOPES)
creds = flow.run_local_server(port=0, access_type='offline', prompt='consent')
data = json.load(open(sys.argv[1], encoding='utf-8'))
cfg = data.get('installed') or data.get('web')
print('\n--- ADD THESE TO GITHUB SECRETS ---')
print('GOOGLE_CLIENT_ID     =', cfg['client_id'])
print('GOOGLE_CLIENT_SECRET =', cfg['client_secret'])
print('GOOGLE_REFRESH_TOKEN =', creds.refresh_token)
