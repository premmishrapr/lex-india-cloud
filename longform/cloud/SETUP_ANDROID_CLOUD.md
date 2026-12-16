# Lex India 100% Free Cloud Automation (Android Phone + GitHub Actions)

Sab kuch **$0 / ₹0** par chalta hai bina PC ON kiye:
- **GitHub Actions (Free Tier, Private Repo):** 2,000 Linux minutes/month free (~8 videos/month ko sirf ~120-160 min chahiye).
- **Gemini API Free Tier (`ai.google.dev`):** $0, bina credit card ke `gemini-2.5-flash`.
- **Google Sheets API & YouTube Data API v3:** $0 free quota.

## 3-Step One-Time Setup

### Step 1: Private GitHub Repository Banayein
1. GitHub par ek **Private** repository banayein (e.g. `lex-india-cloud`).
2. Is workspace ke `.github/workflows/lex-india-cloud.yml`, `.gitignore`, aur `longform/cloud/` folder ko us repo mein push/upload karein (ya Git install karke `git push` karein).

### Step 2: Free API Keys & Google OAuth Token Nikalein
1. **Gemini API Key (Free):** `https://aistudio.google.com/apikey` se free API key banayein (`GEMINI_API_KEY`).
2. **Google OAuth Secrets (YouTube + Sheets):**
   - `https://console.cloud.google.com/` par ek free project banayein.
   - **YouTube Data API v3** aur **Google Sheets API** enable karein.
   - **OAuth consent screen** (External, Testing mode, apna Gmail `<YOUR_GMAIL_ADDRESS>` Test User add karein).
   - **Credentials -> Create OAuth Client ID -> Desktop App** -> `client_secret.json` download karein.
   - PC par ek baar run karein:
     `& "$env:USERPROFILE\.faceless-shorts\venv\Scripts\python.exe" -m pip install google-api-python-client google-auth-oauthlib requests`
     `& "$env:USERPROFILE\.faceless-shorts\venv\Scripts\python.exe" longform\cloud\get_google_oauth_token.py path\to\client_secret.json`

### Step 3: GitHub Repository Secrets Add Karein
Repo -> **Settings -> Secrets and variables -> Actions -> New repository secret** mein ye 5 secrets add karein:
- `GEMINI_API_KEY`
- `GOOGLE_CLIENT_ID`
- `GOOGLE_CLIENT_SECRET`
- `GOOGLE_REFRESH_TOKEN`
- `LEX_SHEET_ID` (aapke Google Sheet URL `/d/<SHEET_ID>/edit` wala ID)

## Android Phone Se Kaise Chalayein?
- **Automatic Schedule:** Har **Wednesday aur Sunday shaam 6:45 PM IST** (`13:15 UTC`) ko GitHub khud chalega aur strictly **1 video** build + upload karega (agar us din pehle hi video upload ho chuka hai toh skip karega).
- **1-Tap Phone Trigger:** Android par **GitHub Mobile App** ya mobile browser kholein -> **Actions** tab -> **Lex India Cloud Long-Form Automation** -> **Run workflow** tap karein!
