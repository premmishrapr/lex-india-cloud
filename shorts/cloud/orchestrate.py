"""Lex India 100% Free Cloud Daily Courtroom Shorts Orchestrator (GitHub Actions + Gemini Multi-Model + YouTube & Sheets)."""
import csv
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
import requests
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from tools.voice import sanitize_edge_hindi

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent.parent
IST = timezone(timedelta(hours=5, minutes=30))
SHEET_ID = (
    os.environ.get('SHORTS_SHEET_ID')
    or os.environ.get('LEX_SHEET_ID')
    or 'YOUR_GOOGLE_SHEET_ID'
).strip()
SHORTS_TAB_NAME = os.environ.get('SHORTS_SHEET_TAB', 'Shorts Topics').strip() or 'Shorts Topics'
CHANNEL_UPLOADS_PL = os.environ.get('LEX_UPLOADS_PLAYLIST', 'UUHBFWPp4Z-qJxcBX4XQj8Aw')
GEMINI_KEY = os.environ.get('GEMINI_API_KEY', '').strip()
SR_NO_OVERRIDE = os.environ.get('SR_NO', '').strip()
PRIVACY_STATUS = os.environ.get('PRIVACY_STATUS', 'public').strip() or 'public'
DRY_RUN = os.environ.get('DRY_RUN', 'false').lower() == 'true'
TRIGGER_EVENT = os.environ.get('GITHUB_EVENT_NAME', 'manual')
SHORTS_PUBLISH_DAYS = ('Monday', 'Tuesday', 'Thursday', 'Friday', 'Saturday')
GEMINI_MODELS = ['gemini-2.5-flash', 'gemini-3.5-flash', 'gemini-3.5-flash-lite', 'gemini-3.0-flash']


def get_google_creds():
    cid = os.environ.get('GOOGLE_CLIENT_ID', '').strip()
    csec = os.environ.get('GOOGLE_CLIENT_SECRET', '').strip()
    rtok = os.environ.get('GOOGLE_REFRESH_TOKEN', '').strip()
    if not (cid and csec and rtok):
        return None
    creds = Credentials(
        token=None,
        refresh_token=rtok,
        token_uri='https://oauth2.googleapis.com/token',
        client_id=cid,
        client_secret=csec,
        scopes=[
            'https://www.googleapis.com/auth/spreadsheets',
            'https://www.googleapis.com/auth/youtube.upload',
            'https://www.googleapis.com/auth/youtube.readonly',
        ],
    )
    creds.refresh(Request())
    return creds


def load_published_ledger():
    p = REPO / 'shorts' / 'published.json'
    if not p.exists():
        return {'sheetId': SHEET_ID, 'published': []}
    return json.loads(p.read_text(encoding='utf-8'))


def save_published_ledger(ledger):
    ledger['sheetId'] = SHEET_ID
    p = REPO / 'shorts' / 'published.json'
    p.write_text(json.dumps(ledger, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def _parse_iso_duration_secs(dur):
    m = re.match(r'^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$', dur or '')
    if not m:
        return 0
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)


def fetch_recent_channel_videos(yt, max_results=15):
    resp = yt.playlistItems().list(part='snippet,contentDetails', playlistId=CHANNEL_UPLOADS_PL, maxResults=max_results).execute()
    vids = [it['contentDetails']['videoId'] for it in resp.get('items', [])]
    if not vids:
        return []
    details = yt.videos().list(part='snippet,contentDetails', id=','.join(vids)).execute()
    return details.get('items', [])


def already_uploaded_today_ist(yt, videos=None):
    today_str = datetime.now(IST).strftime('%Y-%m-%d')
    items = fetch_recent_channel_videos(yt) if videos is None else videos
    for v in items:
        pub_utc = datetime.fromisoformat(v['snippet']['publishedAt'].replace('Z', '+00:00'))
        pub_ist = pub_utc.astimezone(IST).strftime('%Y-%m-%d')
        secs = _parse_iso_duration_secs(v['contentDetails'].get('duration', ''))
        # Any video under 3 min (180s) published today IST is treated as a Short (Long-Form is >= 180s)
        if pub_ist == today_str and 0 < secs < 180:
            print(f"Already published Short today ({today_str} IST): {v['id']} ({v['snippet']['title']})", flush=True)
            return True
    return False


def get_recent_youtube_titles(yt, videos=None):
    items = fetch_recent_channel_videos(yt) if videos is None else videos
    return [v['snippet']['title'].lower() for v in items]


def col_index_to_letter(idx):
    out = ''
    n = idx + 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        out = chr(ord('A') + rem) + out
    return out


def case_key_tokens(case_name):
    stop = {'v.', 'v', 'vs', 'union', 'of', 'india', 'state', 'ors.', 'ors', 'anr.', 'ltd.', 'retd.'}
    return [re.sub(r'[^a-z]', '', w.lower()) for w in case_name.split() if len(re.sub(r'[^a-z]', '', w.lower())) >= 4 and w.lower() not in stop]


def _read_local_csv_rows(ledger):
    csv_path = REPO / 'shorts' / 'tracker.csv'
    with csv_path.open('r', encoding='utf-8-sig', newline='') as f:
        reader = list(csv.DictReader(f))
    published_sr = {str(item.get('srNo', '')).strip() for item in ledger.get('published', [])}
    rows_raw = []
    headers = list(reader[0].keys()) if reader else []
    if headers:
        rows_raw.append(headers)
    for idx, rec in enumerate(reader, start=2):
        sr = str(rec.get('Sr. No.', '')).strip()
        if sr in published_sr and str(rec.get('Status', '')).strip().lower() not in ('done', 'published'):
            rec['Status'] = 'Published'
        rec['_row'] = idx
        rec['_tab'] = SHORTS_TAB_NAME
        rec['_status_col'] = col_index_to_letter(headers.index('Status')) if 'Status' in headers else 'H'
        rows_raw.append([rec.get(h, '') for h in headers])
    return reader, rows_raw


def _find_shorts_tab(sheet_titles):
    lower_map = {t.lower(): t for t in sheet_titles}
    if SHORTS_TAB_NAME.lower() in lower_map:
        return lower_map[SHORTS_TAB_NAME.lower()]
    for t in sheet_titles:
        tl = t.lower()
        if 'short' in tl and 'long' not in tl:
            return t
    if 'landmark judgments' in lower_map:
        return lower_map['landmark judgments']
    return None


def _normalize_topic_fields(rec):
    if not rec.get('Case Name') and rec.get('Topic / Subject'):
        rec['Case Name'] = rec['Topic / Subject']
    if not rec.get('Core Legal Issue / Articles Involved') and rec.get('Core Sections / Articles Covered'):
        rec['Core Legal Issue / Articles Involved'] = rec['Core Sections / Articles Covered']
    if not rec.get('Video Hook / Angle') and rec.get('Video Hook & 5-Step Chapter Outline'):
        rec['Video Hook / Angle'] = rec['Video Hook & 5-Step Chapter Outline']
    if not rec.get('Brief Facts & Ratio Decidendi (Key Verdict)'):
        rec['Brief Facts & Ratio Decidendi (Key Verdict)'] = rec.get('SEO YouTube Title') or rec.get('Video Hook / Angle', '')
    return rec


def load_rows_from_sheet_or_csv(sheets, ledger):
    if sheets is not None:
        meta = sheets.spreadsheets().get(spreadsheetId=SHEET_ID).execute()
        titles = [s['properties']['title'] for s in meta.get('sheets', [])]
        tab = _find_shorts_tab(titles)
        if tab and ('long' in tab.lower() or tab.lower() == 'dashboard'):
            raise RuntimeError(f"Refusing to touch non-Shorts tab '{tab}' in spreadsheet {SHEET_ID}")
        if not tab:
            if DRY_RUN:
                print(f"DRY_RUN: Shorts tab not yet in {SHEET_ID} (tabs={titles}); reading local shorts/tracker.csv without mutating sheet.", flush=True)
                recs, _ = _read_local_csv_rows(ledger)
                return [_normalize_topic_fields(rec) for rec in recs]
            tab = SHORTS_TAB_NAME
            if 'long' in tab.lower() or tab.lower() == 'dashboard':
                raise RuntimeError(f"Refusing invalid SHORTS_SHEET_TAB '{tab}'")
            print(f"Creating '{tab}' tab in spreadsheet {SHEET_ID} from shorts/tracker.csv...", flush=True)
            sheets.spreadsheets().batchUpdate(
                spreadsheetId=SHEET_ID,
                body={'requests': [{'addSheet': {'properties': {'title': tab}}}]},
            ).execute()
            _, seed_values = _read_local_csv_rows(ledger)
            if seed_values:
                sheets.spreadsheets().values().update(
                    spreadsheetId=SHEET_ID,
                    range=f"'{tab}'!A1",
                    valueInputOption='USER_ENTERED',
                    body={'values': seed_values},
                ).execute()
        res = sheets.spreadsheets().values().get(spreadsheetId=SHEET_ID, range=f"'{tab}'!A1:Z200").execute()
        rows = res.get('values', [])
        if len(rows) < 2:
            raise RuntimeError(f"No rows found in '{tab}' tab of spreadsheet {SHEET_ID}")
        headers = rows[0]
        status_idx = next((i for i, h in enumerate(headers) if h.strip().lower() == 'status'), len(headers) - 1)
        status_col = col_index_to_letter(status_idx)
        recs = []
        for idx, r in enumerate(rows[1:], start=2):
            padded = r + [''] * max(0, len(headers) - len(r))
            rec = dict(zip(headers, padded))
            rec['_row'] = idx
            rec['_tab'] = tab
            rec['_status_col'] = status_col
            recs.append(_normalize_topic_fields(rec))
        return recs
    recs, _ = _read_local_csv_rows(ledger)
    return [_normalize_topic_fields(rec) for rec in recs]


def pick_topic(recs, yt_titles, ledger, today_weekday):
    published_sr = {str(item.get('srNo', '')).strip() for item in ledger.get('published', [])}
    published_names = [str(item.get('caseName', '')).lower() for item in ledger.get('published', [])]

    def already_published(rec):
        sr = str(rec.get('Sr. No.', '')).strip()
        cname = str(rec.get('Case Name', '')).lower()
        if sr in published_sr:
            return True
        if any(cname[:18] in pn for pn in published_names if cname):
            return True
        toks = case_key_tokens(cname)
        if toks and any(toks[0] in yt_t for yt_t in yt_titles):
            return True
        return False

    if SR_NO_OVERRIDE:
        for rec in recs:
            if str(rec.get('Sr. No.', '')).strip() == SR_NO_OVERRIDE:
                return rec
        raise RuntimeError(f'Sr. No. {SR_NO_OVERRIDE} not found in sheet')

    ready_candidates = []
    pending_candidates = []
    for rec in recs:
        status = str(rec.get('Status', '')).strip().lower()
        if status in ('done', 'published'):
            continue
        if already_published(rec):
            continue
        pday = str(rec.get('Publish Day', '')).strip().lower()
        if TRIGGER_EVENT == 'schedule' and pday and pday != today_weekday.lower():
            continue
        if status == 'ready for review':
            ready_candidates.append(rec)
        else:
            pending_candidates.append(rec)
    if ready_candidates:
        return ready_candidates[0]
    if pending_candidates:
        return pending_candidates[0]
    # Fallback on manual dispatch if Publish Day filtered out everything
    if TRIGGER_EVENT != 'schedule':
        for rec in recs:
            status = str(rec.get('Status', '')).strip().lower()
            if status not in ('done', 'published') and not already_published(rec):
                return rec
    return None


def clean_speak(text):
    return sanitize_edge_hindi(text)


def generate_plan_with_gemini(topic):
    if not GEMINI_KEY:
        raise RuntimeError('GEMINI_API_KEY is missing')

    prompt = f"""You are the lead Hinglish Legal Drama Director & Writer for "Lex India | Indian Law & Constitution" (@lexindiadaily).
Create a 9:16 3D Supreme Courtroom Drama YouTube Short plan (target 50-56 seconds audio) in STRICT JSON for:
- Sr. No.: {topic.get('Sr. No.')}
- Case Name: {topic.get('Case Name')}
- Year: {topic.get('Year')}
- Citation / Bench: {topic.get('Citation / Court')}
- Core Articles / Issue: {topic.get('Core Legal Issue / Articles Involved')}
- Brief Facts & Ratio Decidendi: {topic.get('Brief Facts & Ratio Decidendi (Key Verdict)')}
- Video Hook / Angle: {topic.get('Video Hook / Angle')}

VISUAL STYLE RULES (STRICT COURTROOM DRAMA):
- Must feel like a real enclosed Indian Supreme Courtroom (wood-paneled chamber, 5 Judges, CJI, Black Coats & Advocate Collar Bands, Kathghara witness box, Navy-Gold Dossier cards & Red Verdict Stamps). NO bright carnival/street comedy.
- At least 14 of 18 lines inside Supreme Court (`gavelOpen`, `courtEntrance`, `benchPan`, `benchWide`, `barClash`, `counselArgue`, `kathgharaRebuttal`, `constitutionCite`, `benchQuestions`, `benchSplit`, `benchMajority`, `gavelVerdict`, `legacyDual`, `courtFinale`), and only 2-3 tight flashback lines (`moodyFlashback`, `determinedResolve`).
- Return EXACTLY 18 or 19 short lines (~120-135 spoken words total so spoken runtime stays 50-56 s, NEVER over 58 s).
- STORYTELLING & RETENTION RULES (ADDICTIVE 50-SECOND DRAMA):
  * Line 0–1 MUST drop the viewer straight into shocking conflict or injustice in < 2.5 seconds ("Ek speed post letter ne 15 saal ki shaadi teen shabdon mein tod di — par us aurat ka agla kadam itihaas ban gaya!"). NEVER use slow intros like "Aaj hum dekhenge".
  * Build escalating courtroom tension: shock setback -> sharp counter-question -> twist/rebuttal -> historic 5-judge gavel -> unforgettable closing punchline.
- Dual narration format (conversational Indian Hinglish — NEVER stiff/Sanskritized Hindi like "कल्पना कीजिए"):
  * `text`: natural Roman Hinglish ONLY (Latin/ASCII script, ZERO Devanagari; 1 crisp clause per line, numbers in digits allowed like 2017 or Art. 21).
  * `speak`: Natural conversational Devanagari Hindi mixed cleanly with standard English legal terms in English (`Supreme Court`, `Constitution`, `Article 21`, `Writ`, `Bail`) — NEVER awkward Devanagari transliterations like `फ़ंडामेंटल` or `सुप्रीम`. Keep Roman Parts as `Part 3`, ordinals in Hindi words (`चौवालीसवें Amendment`), and NEVER put `,` followed by `.`.
  * `caps`: exact words of `text` split cleanly into 3-4 short caption groups using `|` (Latin/ASCII ONLY, e.g. "2017 mein | Supreme Court ne | diya verdict!").

Return STRICT JSON matching this exact structure:
{{
  "seoTitle": "Catchy Hinglish title <= 95 chars ending with #Shorts",
  "description": "Hinglish hook\\n\\n📌 Case Name: ...\\n📌 Citation: ...\\n📌 Bench: ...\\n📌 Core Provisions: ...\\n📌 Key Verdict: ...\\n\\nDaily Landmark Judgments in Hinglish — Subscribe @lexindiadaily!\\n\\n#LandmarkJudgments #SupremeCourtOfIndia #IndianConstitution #UPSC #CLAT #Shorts #LexIndia",
  "tags": ["Case Name", "Topic", "Supreme Court of India", "Indian Constitution", "Landmark Judgments", "UPSC Polity", "CLAT", "Indian Law Hinglish", "Lex India", "YouTube Shorts"],
  "coverLineIndex": 15,
  "script": {{
    "title": "...",
    "voice": "hi-IN-SwaraNeural",
    "speed": 1.15,
    "lead": 0.18,
    "outro": 0.48,
    "gap": 0.21,
    "music": "tension",
    "sources": ["{topic.get('Case Name')}, {topic.get('Citation / Court')}"],
    "lines": [
      {{"text": "...", "speak": "...", "caps": "... | ..."}}
    ]
  }},
  "courtPlan": {{
    "petitionerGender": "male",
    "cjiTurban": false,
    "caseShort": "SHORT CASE TITLE",
    "shots": [
      {{
        "preset": "gavelOpen",
        "triggerWord": "firstSignificantRomanWordInLine",
        "triggerWord2": "secondWordIfDualCard",
        "tag": "TOP GOLD TAG",
        "title": "MAIN DOSSIER HEADING",
        "sub": "Short sub-line context",
        "stamp": "UNCONSTITUTIONAL!",
        "theme": "navy",
        "leftProp": {{"type": "petition", "label": "WRIT"}},
        "rightProp": {{"type": "book", "label": "CONST."}},
        "leftCite": {{"code": "ARTICLE 14", "title": "EQUALITY", "detail": "Short detail"}},
        "rightCite": {{"code": "ARTICLE 21", "title": "DIGNITY", "detail": "Short detail"}}
      }}
    ]
  }}
}}

Allowed `preset` values: gavelOpen, moodyFlashback, determinedResolve, courtEntrance, benchPan, benchWide, barClash, counselArgue, kathgharaRebuttal, constitutionCite, benchQuestions, benchSplit, benchMajority, gavelVerdict, legacyDual, courtFinale.
Allowed prop `type` values: petition, letter, book, openBook, scroll, scales, gavel.
Make `courtPlan.shots` length EQUAL to `script.lines` length, starting with `gavelOpen` and ending with `courtFinale` and placing `gavelVerdict` at `coverLineIndex`."""

    body = {
        'contents': [{'parts': [{'text': prompt}]}],
        'generationConfig': {'responseMimeType': 'application/json', 'temperature': 0.35},
    }
    last_err = None
    for model in GEMINI_MODELS:
        url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_KEY}'
        try:
            print(f'Generating courtroom plan with Gemini model: {model}', flush=True)
            r = requests.post(url, json=body, timeout=120)
            if r.status_code != 200:
                last_err = f'{model} HTTP {r.status_code}: {r.text[:250]}'
                print(f'Skipping {model} ({last_err}) — switching immediately to next model...', flush=True)
                continue
            txt = r.json()['candidates'][0]['content']['parts'][0]['text']
            plan = json.loads(txt)
            return validate_plan(plan, topic)
        except Exception as exc:
            last_err = f'{model}: {exc}'
            print(f'Skipping {model} ({last_err}) — trying next model...', flush=True)
            continue
    raise RuntimeError(f'All Gemini models failed: {last_err}')


def validate_plan(plan, topic):
    sc = plan['script']
    lines = sc['lines']
    if len(lines) < 10:
        raise RuntimeError(f'Too few lines generated: {len(lines)}')
    for ln in lines:
        ln['text'] = ln['text'].strip()
        ln['speak'] = clean_speak(ln.get('speak') or ln['text'])
        if not ln.get('caps'):
            toks = ln['text'].split()
            ln['caps'] = ' | '.join(' '.join(toks[i:i + 3]) for i in range(0, len(toks), 3))
    sc['voice'] = sc.get('voice') or 'hi-IN-SwaraNeural'
    sc['speed'] = max(1.08, min(1.20, float(sc.get('speed', 1.15))))
    sc['lead'] = 0.18
    sc['outro'] = 0.48
    sc['gap'] = 0.21
    if sc.get('music') not in ('tension', 'bed'):
        sc['music'] = 'tension'

    cp = plan.setdefault('courtPlan', {})
    shots = cp.get('shots', [])
    while len(shots) < len(lines):
        shots.append({'preset': 'courtFinale', 'tag': 'VERDICT', 'title': cp.get('caseShort', topic.get('Case Name', '')[:30]), 'sub': 'Constitutional Justice'})
    cp['shots'] = shots[:len(lines)]
    cov = int(plan.get('coverLineIndex', max(0, len(lines) - 3)))
    plan['coverLineIndex'] = max(0, min(len(lines) - 1, cov))
    return plan


def run(cmd):
    print('>', ' '.join(str(c) for c in cmd), flush=True)
    subprocess.run(cmd, cwd=str(ROOT), check=True)


def write_script_json(plan):
    sc_payload = dict(plan['script'])
    sc_payload['courtPlan'] = plan['courtPlan']
    (ROOT / 'script.json').write_text(json.dumps(sc_payload, indent=2, ensure_ascii=False), encoding='utf-8')
    (ROOT / 'plan.json').write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding='utf-8')


def upload_youtube(yt, video_path, thumb_path, plan, topic):
    title = (plan.get('seoTitle') or f"{topic['Case Name']} | Supreme Court #Shorts")[:99]
    if '#short' not in title.lower():
        title = (title[:91] + ' #Shorts').strip()
    body = {
        'snippet': {
            'title': title,
            'description': plan.get('description') or f"{topic['Case Name']} ({topic.get('Year')}) — Supreme Court Landmark Judgment in Hinglish.",
            'tags': (plan.get('tags') or ['Supreme Court of India', 'Indian Constitution', 'Landmark Judgments', 'UPSC', 'CLAT', 'YouTube Shorts'])[:20],
            'categoryId': '27',
            'defaultLanguage': 'hi',
            'defaultAudioLanguage': 'hi',
        },
        'status': {
            'privacyStatus': PRIVACY_STATUS,
            'selfDeclaredMadeForKids': False,
            'embeddable': True,
        },
    }
    media = MediaFileUpload(str(video_path), chunksize=8 * 1024 * 1024, resumable=True, mimetype='video/mp4')
    req = yt.videos().insert(part='snippet,status', body=body, media_body=media)
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    vid = resp['id']
    print(f'Uploaded Short videoId={vid} https://www.youtube.com/watch?v={vid}', flush=True)

    if thumb_path and thumb_path.exists():
        try:
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(thumb_path), mimetype='image/jpeg')).execute()
            print(f'Custom thumbnail applied from {thumb_path.name}', flush=True)
        except Exception as exc:
            print(f'Immediate thumbnail failed ({exc}); waiting 6s once then setting thumbnail...', flush=True)
            time.sleep(6)
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(thumb_path), mimetype='image/jpeg')).execute()
    return vid


def main():
    now_ist = datetime.now(IST)
    today_weekday = now_ist.strftime('%A')
    print(f'Run started at {now_ist.isoformat()} (weekday={today_weekday}, event={TRIGGER_EVENT}, dry_run={DRY_RUN})')

    creds = get_google_creds()
    yt = build('youtube', 'v3', credentials=creds) if creds else None
    sheets = build('sheets', 'v4', credentials=creds) if creds else None

    if TRIGGER_EVENT == 'schedule' and not DRY_RUN:
        if today_weekday not in SHORTS_PUBLISH_DAYS:
            print(f'Skipping: today is {today_weekday}, not Monday/Tuesday/Thursday/Friday/Saturday.', flush=True)
            return
        recent_videos = fetch_recent_channel_videos(yt) if yt else []
        if yt and not SR_NO_OVERRIDE and already_uploaded_today_ist(yt, recent_videos):
            print('Skipping: 1 Short video already uploaded today (IST).', flush=True)
            return
    else:
        recent_videos = fetch_recent_channel_videos(yt) if yt else []

    yt_titles = get_recent_youtube_titles(yt, recent_videos) if yt else []
    ledger = load_published_ledger()
    recs = load_rows_from_sheet_or_csv(sheets, ledger)
    topic = pick_topic(recs, yt_titles, ledger, today_weekday)
    if not topic:
        print('No pending unpublished topics remaining in tracker.', flush=True)
        return

    print(f"Selected Sr. No. {topic['Sr. No.']}: {topic['Case Name']} ({topic.get('Year')})", flush=True)
    plan = generate_plan_with_gemini(topic)
    write_script_json(plan)

    py = sys.executable
    run([py, 'tools/voice.py', '.'])
    lines_data = json.loads((ROOT / 'data' / 'lines.json').read_text(encoding='utf-8'))
    dur = float(lines_data['duration'])
    if dur > 58.5:
        new_spd = min(1.36, round(plan['script']['speed'] * (dur / 55.8), 2))
        print(f'Narration duration {dur:.2f}s > 58.5s; speeding once to {new_spd} for guaranteed <=60s Short.', flush=True)
        plan['script']['speed'] = new_spd
        write_script_json(plan)
        run([py, 'tools/voice.py', '.'])
        lines_data = json.loads((ROOT / 'data' / 'lines.json').read_text(encoding='utf-8'))

    run([py, 'tools/words.py', '.'])
    run(['node', 'tools/capture.mjs', 'check'])
    run(['node', 'tools/capture.mjs', 'cues'])
    run([py, 'tools/mix.py', '.'])

    cov_idx = plan['coverLineIndex']
    cov_line = lines_data['lines'][cov_idx]
    cov_t = round((float(cov_line['start']) + float(cov_line['end'])) * 0.52, 2)
    run(['node', 'tools/capture.mjs', 'frames', 'renders', str(cov_t)])
    thumb_path = ROOT / 'renders' / f't{cov_t:.2f}.jpg'

    workers = os.environ.get('WORKERS', '4')
    run(['node', 'tools/capture.mjs', 'video', 'renders/output.mp4', workers])
    video_path = ROOT / 'renders' / 'output.mp4'

    probe = subprocess.check_output(
        ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', str(video_path)],
        text=True,
    ).strip()
    print(f'Verified rendered Short duration: {probe} s', flush=True)

    if DRY_RUN or not yt:
        print('DRY_RUN=true or Google credentials absent; skipping YouTube upload & Sheet update.', flush=True)
        return

    vid = upload_youtube(yt, video_path, thumb_path, plan, topic)
    url = f'https://www.youtube.com/watch?v={vid}'

    if sheets:
        status_col = topic.get('_status_col', 'H')
        row_num = topic['_row']
        sheets.spreadsheets().values().update(
            spreadsheetId=SHEET_ID,
            range=f"'{topic['_tab']}'!{status_col}{row_num}",
            valueInputOption='USER_ENTERED',
            body={'values': [['Published']]},
        ).execute()
        print(f"Marked {topic['_tab']}!{status_col}{row_num} as Published (videoId={vid}).", flush=True)

    ledger.setdefault('published', []).append({
        'srNo': str(topic['Sr. No.']),
        'caseName': topic['Case Name'],
        'year': str(topic.get('Year', '')),
        'slug': re.sub(r'[^a-z0-9]+', '-', topic['Case Name'].lower()).strip('-')[:40],
        'videoId': vid,
        'url': url,
        'privacyStatus': PRIVACY_STATUS,
        'uploadedAt': datetime.now(IST).isoformat(timespec='seconds'),
    })
    save_published_ledger(ledger)
    print(f'Published Short Sr. No. {topic["Sr. No."]} cleanly: {url}', flush=True)


if __name__ == '__main__':
    main()
