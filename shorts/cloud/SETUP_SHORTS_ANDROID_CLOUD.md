# Lex India 100% Free Cloud + Android 1-Tap Courtroom Shorts Setup

Yeh pipeline aapka **enclosed Supreme Courtroom Drama Shorts** automation poori tarah **$0 / ₹0** par GitHub Cloud par chalati hai — laptop OFF ho tab bhi, aur aap apne **Android phone se 1 tap** mein kabhi bhi nayi video banवाkar upload karwa sakte hain.

## Same 5 Secrets (Long-Form Aur Shorts Dono Ek Hi Repo Mein!)
Agar aapne `longform/cloud/SETUP_ANDROID_CLOUD.md` ke 5 secrets already add kar diye hain:
- `GEMINI_API_KEY` (Multi-model fallback: `gemini-2.5-flash` -> `gemini-3.5-flash` -> `gemini-3.5-flash-lite` -> `gemini-3.0-flash` — kabhi `Model unavailable` par nahi atakta!)
- `GOOGLE_CLIENT_ID`
- `GOOGLE_CLIENT_SECRET`
- `GOOGLE_REFRESH_TOKEN`
- `LEX_SHEET_ID` (ya optional separate `SHORTS_SHEET_ID`)

Bas unhi secrets par `.github/workflows/lex-india-shorts.yml` bhi chal jayega! *(Note: Repo Settings -> Actions -> General -> Workflow permissions mein **Read and write permissions** ON rakhein taaki `shorts/published.json` auto-commit ho sake, aur configured `LEX_SHEET_ID` (or `SHORTS_SHEET_ID`) sheet mein `Shorts Topics` tab auto-create/sync ho jata hai.)*

## Android Phone Se Kaise Trigger Karein? (2 Super Easy Tarike)

### Option 1: GitHub Android App (Zero Setup)
1. Phone mein **GitHub** app (ya Chrome) kholkar apna private repo open karein.
2. **Actions** -> **Lex India Cloud Shorts Automation** -> **Run workflow** tap karein.
3. Optional inputs (`sr_no`, `privacy_status`, `dry_run`) choose karke **Run workflow** dabate hi cloud mein video bankar `@lexindiadaily` par publish ho jayegi!

### Option 2: Android Home-Screen Par Direct 1-Tap Widget Button (HTTP Shortcuts App)
Agar aap bina GitHub app khole phone ki home screen par ek button chahte hain:
1. GitHub -> **Settings -> Developer settings -> Personal access tokens -> Fine-grained token** banayein (sirf is private repo par **Actions: Read and write** permission ke saath).
2. Android Play Store se free **HTTP Shortcuts** (ya **MacroDroid**) install karein aur ek POST shortcut banayein:
   - **URL:** `https://api.github.com/repos/premmishrapr/lex-india-cloud/actions/workflows/lex-india-shorts.yml/dispatches`
   - **Method:** `POST`
   - **Headers:**
     - `Authorization`: `Bearer <YOUR_GITHUB_TOKEN>`
     - `Accept`: `application/vnd.github+json`
   - **Body (JSON):** `{"ref":"main","inputs":{"privacy_status":"public","dry_run":"false"}}`
3. Android Home Screen par shortcut pin karein — **1 tap par aapki video cloud mein render + upload shuru!**

## Automatic Schedule
- **Mon, Tue, Thu, Fri, Sat 6:45 PM IST (`13:15 UTC`):** Courtroom Drama Short auto-publish.
- **Wed & Sun 6:45 PM IST:** Long-Form video (`lex-india-cloud.yml`).
