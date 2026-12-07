# Lex India Long-Form Video Automation Pipeline

This workspace builds and uploads 16:9 (`1920x1080`, 24 fps) Hinglish Constitutional & Legal explainer videos for **Lex India | Indian Law & Constitution** (`@lexindiadaily`, ID `UCHBFWPp4Z-qJxcBX4XQj8Aw`), tracked in Google Sheet:
`YOUR_GOOGLE_SHEET_ID` (*Lex India - Long-Form Legal Videos Automation Tracker*).

## Verified Non-Retry Execution Rules
- **TTS & Word Alignment** (`voice.py` / `words.py`): Use `%USERPROFILE%\.faceless-shorts\venv\Scripts\python.exe` with `BypassSandbox: true`.
- **Headless Chrome Capture** (`tools/capture.mjs`): Launches Chrome + loopback server; run with `BypassSandbox: true`.
- **Audio Mixing** (`tools/mix.py`): Use `%USERPROFILE%\.faceless-shorts\venv\Scripts\python.exe` with `BypassSandbox: true`.
- **Google Sheets** (`gsheets`): Read with `gsheets readonly read-all`, write status with `gsheets mutate write`.
- **Temp Host Upload**: Use `curl.exe` (`BypassSandbox: true`) against `https://litterbox.catbox.moe/resources/internals/api.php` (`time=1h`, supports up to 1 GB) and verify HTTP 200 via `curl.exe -sSI <url>`.

## Automated Run Steps (Wed & Sun 6:45 PM IST, +45 Min Grace Window, 1 Video/Day)
1. **Schedule & Single-Video Gate:**
   Run `node longform/check_schedule_gate.mjs check`.
   - If output starts with `SKIP:`, stop immediately.
   - Also check `youtube_find_video` (`channel_id: "UCHBFWPp4Z-qJxcBX4XQj8Aw"`, `order: "date"`, `max_results: 10`): if any long-form video (> 3 min) was already published on today's IST date, stop immediately.
2. **Pick Today's Single Topic:**
   Run `gsheets readonly read-all YOUR_GOOGLE_SHEET_ID --json`.
   Select the **first** row whose `Publish Day` matches today (`Wednesday` or `Sunday`) and whose `Status` is `Ready for Review` (prioritize already-rendered video) OR `Pending`.
3. **Build Video & Thumbnail (if `Pending` or files missing):**
   - Scaffold: `node longform/new_longform.mjs <slug>`
   - Write `longform/<slug>/script.json` (`voice: "hm_omega"`, `speed: 1.15`, `lead: 0.4`, `outro: 1.0`, `gap: 0.24`, Devanagari `"speak"` + Hinglish `"text"` + `"caps"`).
   - Generate audio & timings (`BypassSandbox: true`):
     `& "%USERPROFILE%\.faceless-shorts\venv\Scripts\python.exe" "faceless-shorts\scripts\voice.py" "longform\<slug>"`
     `& "%USERPROFILE%\.faceless-shorts\venv\Scripts\python.exe" "faceless-shorts\scripts\words.py" "longform\<slug>"`
   - Author `longform/<slug>/src/shots.js`, update `CHAPTERS` in `src/hud.js` and `renderThumbnail` in `src/visuals.js`.
   - Syntax-check: `node --check longform/<slug>/src/shots.js`
   - Check & cues & thumbnail (`BypassSandbox: true`):
     `node "longform\<slug>\tools\capture.mjs" check`
     `node "longform\<slug>\tools\capture.mjs" cues`
     `node "longform\<slug>\tools\capture.mjs" thumb "renders\thumbnail.png"`
   - Mix audio (`BypassSandbox: true`):
     `& "%USERPROFILE%\.faceless-shorts\venv\Scripts\python.exe" "longform\<slug>\tools\mix.py" "longform\<slug>"`
   - Render 1080p MP4 with 6 parallel workers (`BypassSandbox: true`):
     `node "longform\<slug>\tools\capture.mjs" video "renders\<slug>.mp4" 6`
   - Extract and inspect QA frames via `read_file`.
4. **Upload to YouTube via Zapier (Strictly 1 Video):**
   - Upload `renders/<slug>.mp4` and `renders/thumbnail.png` to `https://litterbox.catbox.moe/resources/internals/api.php` (`reqtype=fileupload`, `time=1h`) using `curl.exe` (`BypassSandbox: true`) and verify both URLs with `curl.exe -sSI`.
   - Execute Zapier `youtube_upload_video` (`selected_api: "YouTubeV4CLIAPI"`, `action: "upload_video"`, `category_id: "27"`, `privacy_status: "public"`, `made_for_kids: false`, `embeddable: true`, `notify_subscribers: true`, `default_language: "en"`).
   - If thumbnail wasn't attached directly, run `youtube_update_video_thumbnail`.
5. **Update Tracker & Lock Log:**
   - Update the topic's Status cell (`K<row>`) to `Published` via `gsheets mutate write`.
   - Run `node longform/check_schedule_gate.mjs mark-done <srNo> <slug> <videoId> <url>`.
