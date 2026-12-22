"""Lex India 100% Free Cloud Daily Courtroom Shorts Orchestrator (GitHub Actions + Gemini Multi-Model + YouTube & Sheets)."""
import csv
import http.client
import json
import os
import re
import socket
import ssl
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
import requests
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload
from tools.voice import sanitize_edge_hindi

socket.setdefaulttimeout(120)

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent.parent
IST = timezone(timedelta(hours=5, minutes=30))
SHEET_ID = (
    os.environ.get('SHORTS_SHEET_ID')
    or os.environ.get('LEX_SHEET_ID')
    or ''
).strip()
SHORTS_TAB_NAME = (os.environ.get('SHORTS_SHEET_TAB') or 'Shorts Topics').strip() or 'Shorts Topics'
CHANNEL_UPLOADS_PL = (os.environ.get('LEX_UPLOADS_PLAYLIST') or 'UUHBFWPp4Z-qJxcBX4XQj8Aw').strip()
GEMINI_KEY = (os.environ.get('GEMINI_API_KEY') or '').strip()
SR_NO_OVERRIDE = (os.environ.get('SR_NO') or '').strip()
PRIVACY_STATUS = (os.environ.get('PRIVACY_STATUS') or 'public').strip() or 'public'
DRY_RUN = (os.environ.get('DRY_RUN') or 'false').strip().lower() == 'true'
TRIGGER_EVENT = (os.environ.get('GITHUB_EVENT_NAME') or 'manual').strip()


def _parse_max_shorts_per_day():
    raw = (os.environ.get('MAX_SHORTS_PER_DAY') or '2').strip()
    try:
        val = int(raw)
        return max(1, min(10, val))
    except Exception:
        return 2


MAX_SHORTS_PER_DAY = _parse_max_shorts_per_day()
DEFAULT_GEMINI_MODELS = [
    'gemini-4-hydrogen',
    'gemini-4-neon',
    'gemini-3.8-flash',
    'gemini-3.6-flash',
    'gemini-3.5-flash',
    'gemini-3.5-flash-lite',
    'gemini-3-flash-preview',
    'gemini-2.5-flash',
    'gemini-2.5-flash-lite',
    'gemini-2.5-pro',
    'gemini-2.0-flash',
    'gemini-2.0-flash-lite',
    'gemini-helium',
    'gemini-4-carbon',
    'gemini-1.5-flash',
    'gemini-1.5-pro',
]
EXCLUDED_DISCOVER_TOKENS = (
    'embedding', 'embed', 'tts', 'audio', 'live', 'imagen', 'veo',
    'aqa', 'learnlm', 'robotics', 'computer-use', 'deep-research',
    'nano-banana', 'image', 'transcribe', 'lyria', 'native-audio',
)


def _resolve_gemini_models():
    env_raw = (os.environ.get('GEMINI_MODELS') or '').strip()
    if env_raw:
        custom = [m.strip().removeprefix('models/') for m in env_raw.split(',') if m.strip()]
        return list(dict.fromkeys([*custom, *DEFAULT_GEMINI_MODELS]))
    return list(DEFAULT_GEMINI_MODELS)


GEMINI_MODELS = _resolve_gemini_models()


def _discover_gemini_models(gemini_base, existing):
    extras = []
    try:
        list_url = clean_http_url(f"{gemini_base.rstrip('/')}?key={GEMINI_KEY}")
        r = requests.get(list_url, timeout=20)
        if r.status_code != 200:
            return []
        for item in (r.json().get('models') or []):
            name = str(item.get('name') or '').removeprefix('models/').strip()
            if not name or name in existing:
                continue
            low = name.lower()
            if not (low.startswith('gemini-') or low.startswith('gemma-')):
                continue
            if any(tok in low for tok in EXCLUDED_DISCOVER_TOKENS):
                continue
            methods = [str(m).lower() for m in (item.get('supportedGenerationMethods') or [])]
            if methods and 'generatecontent' not in methods:
                continue
            extras.append(name)
            existing.add(name)
    except Exception as exc:
        print(f'Dynamic Gemini discovery skipped safely: {exc}', flush=True)
    extras.sort(key=lambda m: (0 if 'flash-lite' in m else (1 if 'flash' in m else (2 if 'gemini-' in m else 3)), m))
    return extras[:12]

RETRYABLE_STATUS_CODES = {408, 429, 500, 502, 503, 504}
RETRYABLE_EXCS = (
    BrokenPipeError,
    ConnectionError,
    TimeoutError,
    ssl.SSLError,
    http.client.HTTPException,
    requests.RequestException,
    OSError,
)

SLANG_FIXES = [
    (r'\bbawase?er\b', 'hungama'),
    (r'\bbawase?ir\b', 'hungama'),
    (r'\bbawal\b', 'hungama'),
    (r'\blafda\b', 'vivad'),
    (r'\bkaand\b', 'mamla'),
    (r'\bbakwas\b', 'be-buniyad'),
    (r'\bghanta\b', 'bilkul nahi'),
    (r'बवासीर', 'हंगामा'),
    (r'बवाल', 'हंगामा'),
    (r'लफड़ा', 'विवाद'),
    (r'कांड', 'मामला'),
    (r'बकवास', 'बेबुनियाद'),
]


def clean_http_url(raw_url):
    s = str(raw_url or '').strip()
    m = re.search(r'\((https?://[^)\s]+)\)', s)
    if m:
        s = m.group(1)
    s = re.sub(r'^\[+', '', s)
    s = re.sub(r'[\[\]]', '', s)
    return s.strip()


def sanitize_courtroom_text(s):
    out = str(s or '')
    for pat, rep in SLANG_FIXES:
        out = re.sub(pat, rep, out, flags=re.IGNORECASE)
    return out


def _is_retryable_error(exc):
    if isinstance(exc, HttpError):
        status = getattr(getattr(exc, 'resp', None), 'status', None)
        return status in RETRYABLE_STATUS_CODES
    return isinstance(exc, RETRYABLE_EXCS)


def retry_op(fn, label='operation', attempts=4, base_delay=4.0):
    last_err = None
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except Exception as exc:
            last_err = exc
            if attempt >= attempts or not _is_retryable_error(exc):
                raise
            wait = min(30.0, base_delay * attempt)
            print(f'[Retry {attempt}/{attempts}] {label} failed ({type(exc).__name__}: {exc}); retrying in {wait:.0f}s...', flush=True)
            time.sleep(wait)
    raise last_err


def get_google_creds():
    cid = (os.environ.get('GOOGLE_CLIENT_ID') or '').strip()
    csec = (os.environ.get('GOOGLE_CLIENT_SECRET') or '').strip()
    rtok = (os.environ.get('GOOGLE_REFRESH_TOKEN') or '').strip()
    if not (cid and csec and rtok):
        return None
    scheme = 'https://'
    host = '.'.join(['oauth2', 'googleapis', 'com'])
    token_endpoint = clean_http_url(f'{scheme}{host}/token')
    gapi_base = clean_http_url(f'{scheme}{".".join(["www", "googleapis", "com"])}')
    creds = Credentials(
        token=None,
        refresh_token=rtok,
        token_uri=token_endpoint,
        client_id=cid,
        client_secret=csec,
        scopes=[
            f'{gapi_base}/auth/spreadsheets',
            f'{gapi_base}/auth/youtube.upload',
            f'{gapi_base}/auth/youtube.readonly',
        ],
    )
    retry_op(lambda: creds.refresh(Request()), label='Google OAuth token refresh', attempts=4, base_delay=3.0)
    return creds


def build_google_clients():
    creds = get_google_creds()
    if not creds:
        return None, None
    yt = build('youtube', 'v3', credentials=creds, cache_discovery=False)
    sheets = build('sheets', 'v4', credentials=creds, cache_discovery=False)
    return yt, sheets


def reset_client_sockets(client):
    http_obj = getattr(client, '_http', None)
    for target in (http_obj, getattr(http_obj, 'http', None)):
        conns = getattr(target, 'connections', None)
        if isinstance(conns, dict):
            for conn in list(conns.values()):
                try:
                    conn.close()
                except Exception:
                    pass
            conns.clear()


def load_published_ledger():
    p = REPO / 'shorts' / 'published.json'
    if not p.exists():
        return {'published': []}
    try:
        data = json.loads(p.read_text(encoding='utf-8'))
        if isinstance(data, dict) and isinstance(data.get('published'), list):
            data.pop('sheetId', None)
            return data
        return {'published': []}
    except Exception as exc:
        print(f'Warning: shorts/published.json unreadable ({exc}); starting fresh ledger.', flush=True)
        return {'published': []}


def save_published_ledger(ledger):
    ledger.pop('sheetId', None)
    p = REPO / 'shorts' / 'published.json'
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(ledger, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def _parse_iso_duration_secs(dur):
    m = re.match(r'^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$', dur or '')
    if not m:
        return 0
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)


def fetch_recent_channel_videos(yt, max_results=20):
    if not yt:
        return []

    def _fetch():
        reset_client_sockets(yt)
        resp = yt.playlistItems().list(
            part='snippet,contentDetails',
            playlistId=CHANNEL_UPLOADS_PL,
            maxResults=max_results,
        ).execute()
        vids = [
            it.get('contentDetails', {}).get('videoId')
            for it in (resp.get('items') or [])
            if it.get('contentDetails', {}).get('videoId')
        ]
        if not vids:
            return []
        details = yt.videos().list(part='snippet,contentDetails,status', id=','.join(vids)).execute()
        return [
            v for v in (details.get('items') or [])
            if v.get('status', {}).get('privacyStatus') != 'private'
        ]

    return retry_op(_fetch, label='YouTube recent videos fetch', attempts=4, base_delay=4.0)


def count_uploaded_today_ist(yt, videos=None):
    today_str = datetime.now(IST).strftime('%Y-%m-%d')
    items = fetch_recent_channel_videos(yt) if videos is None else (videos or [])
    count = 0
    for v in items:
        pub_raw = ((v.get('snippet') or {}).get('publishedAt') or '').strip()
        if not pub_raw:
            continue
        try:
            pub_utc = datetime.fromisoformat(pub_raw.replace('Z', '+00:00'))
            pub_ist = pub_utc.astimezone(IST).strftime('%Y-%m-%d')
        except Exception:
            continue
        secs = _parse_iso_duration_secs(((v.get('contentDetails') or {}).get('duration')) or '')
        if pub_ist == today_str and 0 < secs < 180:
            count += 1
            title = (v.get('snippet') or {}).get('title', '')
            print(f"Published Short today ({today_str} IST): {v.get('id')} ({title})", flush=True)
    return count


def get_recent_youtube_titles(yt, videos=None):
    items = fetch_recent_channel_videos(yt) if videos is None else (videos or [])
    return [((v.get('snippet') or {}).get('title') or '').lower() for v in items]


def col_index_to_letter(idx):
    out = ''
    n = max(0, int(idx)) + 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        out = chr(ord('A') + rem) + out
    return out


def case_key_tokens(case_name):
    stop = {'v.', 'v', 'vs', 'union', 'of', 'india', 'state', 'ors.', 'ors', 'anr.', 'ltd.', 'retd.'}
    return [
        re.sub(r'[^a-z]', '', w.lower())
        for w in str(case_name or '').split()
        if len(re.sub(r'[^a-z]', '', w.lower())) >= 4 and w.lower() not in stop
    ]


def _read_local_csv_rows(ledger):
    csv_path = REPO / 'shorts' / 'tracker.csv'
    if not csv_path.exists():
        return [], []
    with csv_path.open('r', encoding='utf-8-sig', newline='') as f:
        reader = list(csv.DictReader(f))
    live_entries = [
        item for item in (ledger.get('published') or [])
        if str(item.get('privacyStatus', 'public')).strip().lower() != 'private'
    ]
    published_sr = {str(item.get('srNo', '')).strip() for item in live_entries}
    rows_raw = []
    headers = list(reader[0].keys()) if reader else []
    if headers:
        rows_raw.append(headers)
    status_idx = next((i for i, h in enumerate(headers) if h.strip().lower() == 'status'), None)
    status_col = col_index_to_letter(status_idx) if status_idx is not None else 'H'
    for idx, rec in enumerate(reader, start=2):
        sr = str(rec.get('Sr. No.', '')).strip()
        if sr in published_sr and str(rec.get('Status', '')).strip().lower() not in ('done', 'published'):
            rec['Status'] = 'Published'
        rec['_row'] = idx
        rec['_tab'] = SHORTS_TAB_NAME
        rec['_status_col'] = status_col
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
        if not SHEET_ID:
            raise RuntimeError('Missing SHORTS_SHEET_ID or LEX_SHEET_ID environment variable / GitHub Secret')
        meta = retry_op(
            lambda: sheets.spreadsheets().get(spreadsheetId=SHEET_ID).execute(),
            label='Google Sheets metadata fetch',
        )
        titles = [
            (s.get('properties') or {}).get('title', '')
            for s in (meta.get('sheets') or [])
            if (s.get('properties') or {}).get('title')
        ]
        tab = _find_shorts_tab(titles)
        if tab and ('long' in tab.lower() or tab.lower() == 'dashboard'):
            raise RuntimeError(f"Refusing to touch non-Shorts tab '{tab}' in target spreadsheet")
        if not tab:
            if DRY_RUN:
                print(f"DRY_RUN: Shorts tab not yet in target spreadsheet (tabs={titles}); reading local shorts/tracker.csv without mutating sheet.", flush=True)
                recs, _ = _read_local_csv_rows(ledger)
                return [_normalize_topic_fields(rec) for rec in recs]
            tab = SHORTS_TAB_NAME
            if 'long' in tab.lower() or tab.lower() == 'dashboard':
                raise RuntimeError(f"Refusing invalid SHORTS_SHEET_TAB '{tab}'")
            print(f"Creating '{tab}' tab in target spreadsheet from shorts/tracker.csv...", flush=True)
            retry_op(
                lambda: sheets.spreadsheets().batchUpdate(
                    spreadsheetId=SHEET_ID,
                    body={'requests': [{'addSheet': {'properties': {'title': tab}}}]},
                ).execute(),
                label='Google Sheets create Shorts tab',
            )
            _, seed_values = _read_local_csv_rows(ledger)
            if seed_values:
                retry_op(
                    lambda: sheets.spreadsheets().values().update(
                        spreadsheetId=SHEET_ID,
                        range=f"'{tab}'!A1",
                        valueInputOption='USER_ENTERED',
                        body={'values': seed_values},
                    ).execute(),
                    label='Google Sheets seed Shorts tab',
                )
        res = retry_op(
            lambda: sheets.spreadsheets().values().get(spreadsheetId=SHEET_ID, range=f"'{tab}'!A1:Z500").execute(),
            label='Google Sheets read Shorts rows',
        )
        rows = res.get('values') or []
        if len(rows) < 2:
            raise RuntimeError(f"No rows found in '{tab}' tab of target spreadsheet")
        headers = rows[0]
        status_idx = next((i for i, h in enumerate(headers) if str(h).strip().lower() == 'status'), len(headers) - 1)
        status_col = col_index_to_letter(status_idx)
        recs = []
        for idx, r in enumerate(rows[1:], start=2):
            if not any(str(cell).strip() for cell in r):
                continue
            padded = list(r) + [''] * max(0, len(headers) - len(r))
            rec = dict(zip(headers, padded))
            rec['_row'] = idx
            rec['_tab'] = tab
            rec['_status_col'] = status_col
            recs.append(_normalize_topic_fields(rec))
        return recs
    recs, _ = _read_local_csv_rows(ledger)
    return [_normalize_topic_fields(rec) for rec in recs]


def pick_topic(recs, yt_titles, ledger, today_weekday):
    live_entries = [
        item for item in (ledger.get('published') or [])
        if str(item.get('privacyStatus', 'public')).strip().lower() != 'private'
    ]
    published_sr = {str(item.get('srNo', '')).strip() for item in live_entries}
    published_names = [str(item.get('caseName', '')).lower() for item in live_entries]

    def already_published(rec):
        sr = str(rec.get('Sr. No.', '')).strip()
        cname = str(rec.get('Case Name', '')).lower().strip()
        if sr and sr in published_sr:
            return True
        if cname and any(cname[:18] in pn for pn in published_names if pn):
            return True
        toks = case_key_tokens(cname)
        if toks and any(toks[0] in yt_t for yt_t in yt_titles if yt_t):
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
        if not str(rec.get('Case Name', '')).strip():
            continue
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
    for rec in recs:
        if not str(rec.get('Case Name', '')).strip():
            continue
        status = str(rec.get('Status', '')).strip().lower()
        if status not in ('done', 'published') and not already_published(rec):
            return rec
    return None


def _resolve_short_thumbnail(thumb_path):
    candidates = []
    if thumb_path:
        candidates.append(Path(thumb_path))
    renders_dir = ROOT / 'renders'
    if renders_dir.exists():
        for p in sorted(renders_dir.glob('t*.jpg'), key=lambda x: x.stat().st_mtime, reverse=True):
            if p not in candidates:
                candidates.append(p)
        for p in sorted(renders_dir.glob('*.jpg'), key=lambda x: x.stat().st_mtime, reverse=True):
            if p not in candidates:
                candidates.append(p)
    for c in candidates:
        try:
            if c.exists() and c.stat().st_size > 1024:
                return c
        except Exception:
            continue
    return None


def clean_speak(text):
    return sanitize_edge_hindi(text)


def extract_json_object(txt):
    s = (txt or '').strip()
    if s.startswith('```'):
        s = re.sub(r'^```(?:json)?\s*', '', s, flags=re.IGNORECASE)
        s = re.sub(r'\s*```$', '', s)
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        start = s.find('{')
        end = s.rfind('}')
        if start != -1 and end > start:
            return json.loads(s[start:end + 1])
        raise


def generate_plan_with_gemini(topic):
    if not GEMINI_KEY:
        raise RuntimeError('GEMINI_API_KEY is missing')

    prompt = f"""You are the lead Hinglish Legal Drama Director & Writer for "Lex India | Indian Law & Constitution" (@lexindiadaily).
Create a 9:16 3D Supreme Courtroom Drama YouTube Short plan (STRICTLY 46-54 seconds audio) in STRICT JSON for:
- Sr. No.: {topic.get('Sr. No.')}
- Case Name: {topic.get('Case Name')}
- Year: {topic.get('Year')}
- Citation / Bench: {topic.get('Citation / Court')}
- Core Articles / Issue: {topic.get('Core Legal Issue / Articles Involved')}
- Brief Facts & Ratio Decidendi: {topic.get('Brief Facts & Ratio Decidendi (Key Verdict)')}
- Video Hook / Angle: {topic.get('Video Hook / Angle')}

VISUAL STYLE RULES (STRICT COURTROOM DRAMA):
- Must feel like a real enclosed Indian Supreme Courtroom (wood-paneled chamber, 5 Judges, CJI, Black Coats & Advocate Collar Bands, Kathghara witness box, Navy-Gold Dossier cards & Red Verdict Stamps). NO bright carnival/street comedy.
- At least 12 of 15 lines inside Supreme Court (`gavelOpen`, `courtEntrance`, `benchPan`, `benchWide`, `barClash`, `counselArgue`, `kathgharaRebuttal`, `constitutionCite`, `benchQuestions`, `benchSplit`, `benchMajority`, `gavelVerdict`, `legacyDual`, `courtFinale`), and only 2-3 tight flashback lines (`moodyFlashback`, `determinedResolve`).
- Return EXACTLY 15 or 16 crisp short lines (STRICTLY 6-9 words per line, ~110-128 spoken words TOTAL so spoken runtime stays 46-54 s, NEVER over 56 s).
- STORYTELLING & RETENTION RULES (ADDICTIVE 50-SECOND DRAMA):
  - Line 0-1 MUST drop the viewer straight into shocking conflict or injustice in < 2.5 seconds ("Ek speed post letter ne 15 saal ki shaadi tod di — par agla kadam itihaas ban gaya!"). NEVER use slow intros like "Aaj hum dekhenge".
  - Build escalating courtroom tension: shock setback -> sharp counter-question -> twist/rebuttal -> historic 5-judge gavel -> unforgettable closing punchline.
- DIGNIFIED LEGAL TONE (STRICT): Sound like a crisp, respectful Supreme Court documentary narrator (`hungama`, `bada mod`, `teekha sawaal`). STRICTLY FORBIDDEN: cheap slang, crude/vulgar words, or weird medical typos (NEVER write `bawasir`, `bawal`, `lafda`, `kaand`, `bakwas`, `ghanta`). Every Hindi word must be spelled accurately.
- Dual narration format (conversational Indian Hinglish — NEVER stiff/Sanskritized Hindi like "कल्पना कीजिए"):
  - `text`: natural Roman Hinglish ONLY (Latin/ASCII script, ZERO Devanagari; 1 crisp clause per line, numbers in digits allowed like 2017 or Art. 21).
  - `speak`: Natural conversational Devanagari Hindi mixed cleanly with standard English legal terms in English (`Supreme Court`, `Constitution`, `Article 21`, `Writ`, `Bail`) — NEVER awkward Devanagari transliterations like `फ़ंडामेंटल` or `सुप्रीम`. Keep Roman Parts as `Part 3`, ordinals in Hindi words (`चौवालीसवें Amendment`), and NEVER put `,` followed by `.`.
  - `caps`: exact words of `text` split cleanly into 2-4 short caption groups using `|` (Latin/ASCII ONLY, e.g. "2017 mein | Supreme Court ne | diya verdict!").

Return STRICT JSON matching this exact structure:
{{
  "seoTitle": "Catchy Hinglish title <= 95 chars ending with #Shorts",
  "description": "Hinglish hook\\n\\n📌 Case Name: ...\\n📌 Citation: ...\\n📌 Bench: ...\\n📌 Core Provisions: ...\\n📌 Key Verdict: ...\\n\\nDaily Landmark Judgments in Hinglish — Subscribe @lexindiadaily!\\n\\n#LandmarkJudgments #SupremeCourtOfIndia #IndianConstitution #UPSC #CLAT #Shorts #LexIndia",
  "tags": ["Case Name", "Topic", "Supreme Court of India", "Indian Constitution", "Landmark Judgments", "UPSC Polity", "CLAT", "Indian Law Hinglish", "Lex India", "YouTube Shorts"],
  "coverLineIndex": 13,
  "script": {{
    "title": "...",
    "voice": "hi-IN-SwaraNeural",
    "speed": 1.16,
    "lead": 0.18,
    "outro": 0.45,
    "gap": 0.19,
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
        'generationConfig': {'responseMimeType': 'application/json', 'temperature': 0.25},
    }
    gemini_host = '.'.join(['generativelanguage', 'googleapis', 'com'])
    gemini_base = clean_http_url(f'https://{gemini_host}/v1beta/models/')
    model_chain = _resolve_gemini_models()
    dead_models = set()
    discovered_extra = False
    t_overall = time.monotonic()
    max_total_sec = 360.0
    last_err = None

    for pass_num in (1, 2, 3):
        if time.monotonic() - t_overall >= max_total_sec:
            break
        active_chain = [m for m in model_chain if m not in dead_models]
        if not active_chain:
            break
        saw_transient = False
        if pass_num > 1:
            if not discovered_extra:
                discovered_extra = True
                extras = _discover_gemini_models(gemini_base, set(model_chain) | dead_models)
                if extras:
                    print(f'Discovered {len(extras)} extra active Gemini/Gemma model(s): {extras}', flush=True)
                    model_chain.extend(extras)
                    active_chain = [m for m in model_chain if m not in dead_models]
            wait_sec = 8 * (pass_num - 1)
            print(f'Transient Gemini overload on pass {pass_num - 1}; waiting {wait_sec}s before retry pass {pass_num}/3...', flush=True)
            time.sleep(wait_sec)

        for model in active_chain:
            if time.monotonic() - t_overall >= max_total_sec:
                break
            url = clean_http_url(f'{gemini_base}{model}:generateContent?key={GEMINI_KEY}')
            try:
                print(f'Generating courtroom plan with Gemini model: {model} (pass {pass_num}/3)', flush=True)
                r = requests.post(url, json=body, timeout=65)
                if r.status_code == 404:
                    dead_models.add(model)
                    last_err = f'{model} HTTP 404'
                    print(f'Skipping retired model {model} (HTTP 404)...', flush=True)
                    continue
                if r.status_code in RETRYABLE_STATUS_CODES:
                    saw_transient = True
                    last_err = f'{model} HTTP {r.status_code}: {r.text[:200]}'
                    print(f'Skipping {model} transient HTTP {r.status_code} — trying next model...', flush=True)
                    continue
                if r.status_code != 200:
                    last_err = f'{model} HTTP {r.status_code}: {r.text[:250]}'
                    print(f'Skipping {model} ({last_err}) — trying next model...', flush=True)
                    continue
                payload = r.json()
                cands = payload.get('candidates') or []
                parts = (((cands[0] if cands else {}).get('content') or {}).get('parts') or [])
                txt = (parts[0] if parts else {}).get('text', '')
                if not txt:
                    raise ValueError('Empty text in Gemini response')
                plan = extract_json_object(txt)
                return validate_plan(plan, topic)
            except Exception as exc:
                last_err = f'{model}: {exc}'
                if isinstance(exc, (requests.RequestException, json.JSONDecodeError, ValueError)):
                    saw_transient = True
                print(f'Skipping {model} ({last_err}) — trying next model...', flush=True)
        if not saw_transient:
            break
    raise RuntimeError(f'All Gemini models failed: {last_err}')


def validate_plan(plan, topic):
    if not isinstance(plan, dict) or not isinstance(plan.get('script'), dict):
        raise RuntimeError('Gemini returned invalid plan structure (missing script object)')
    if plan.get('seoTitle'):
        plan['seoTitle'] = sanitize_courtroom_text(plan['seoTitle'])
    if plan.get('description'):
        plan['description'] = sanitize_courtroom_text(plan['description'])
    sc = plan['script']
    raw_lines = sc.get('lines') or []
    lines = [ln for ln in raw_lines if isinstance(ln, dict) and str(ln.get('text') or ln.get('speak') or '').strip()]
    if len(lines) < 10:
        raise RuntimeError(f'Too few lines generated: {len(lines)}')
    for ln in lines:
        ln['text'] = sanitize_courtroom_text(ln.get('text') or ln.get('speak') or '').strip()
        ln['speak'] = clean_speak(sanitize_courtroom_text(ln.get('speak') or ln['text']))
        if str(ln.get('caps') or '').strip():
            ln['caps'] = sanitize_courtroom_text(ln['caps']).strip()
        else:
            toks = ln['text'].split()
            ln['caps'] = ' | '.join(' '.join(toks[i:i + 3]) for i in range(0, len(toks), 3))
    sc['lines'] = lines
    sc['voice'] = sc.get('voice') or 'hi-IN-SwaraNeural'
    try:
        spd_val = float(sc.get('speed', 1.16))
    except Exception:
        spd_val = 1.16
    sc['speed'] = max(1.10, min(1.22, spd_val))
    sc['lead'] = 0.18
    sc['outro'] = 0.45
    sc['gap'] = 0.19
    if sc.get('music') not in ('tension', 'bed'):
        sc['music'] = 'tension'

    cp = plan.setdefault('courtPlan', {})
    if not isinstance(cp, dict):
        cp = {}
        plan['courtPlan'] = cp
    shots = [s for s in (cp.get('shots') or []) if isinstance(s, dict)]
    while len(shots) < len(lines):
        shots.append({
            'preset': 'courtFinale',
            'tag': 'VERDICT',
            'title': cp.get('caseShort', str(topic.get('Case Name', ''))[:30]),
            'sub': 'Constitutional Justice',
        })
    cp['shots'] = shots[:len(lines)]
    try:
        cov = int(plan.get('coverLineIndex', max(0, len(lines) - 3)))
    except Exception:
        cov = max(0, len(lines) - 3)
    plan['coverLineIndex'] = max(0, min(len(lines) - 1, cov))
    return plan


def run(cmd):
    print('>', ' '.join(str(c) for c in cmd), flush=True)
    subprocess.run(cmd, cwd=str(ROOT), check=True)


def run_with_retry(cmd, label='command', attempts=3, delay=6):
    last_err = None
    for attempt in range(1, attempts + 1):
        try:
            run(cmd)
            return
        except subprocess.CalledProcessError as exc:
            last_err = exc
            if attempt >= attempts:
                raise
            print(f'[Retry {attempt}/{attempts}] {label} exited {exc.returncode}; retrying in {delay}s...', flush=True)
            time.sleep(delay)
    raise last_err


def write_script_json(plan):
    sc_payload = dict(plan['script'])
    sc_payload['courtPlan'] = plan['courtPlan']
    (ROOT / 'script.json').write_text(json.dumps(sc_payload, indent=2, ensure_ascii=False), encoding='utf-8')
    (ROOT / 'plan.json').write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding='utf-8')


def sanitize_yt_text(text, max_len):
    cleaned = re.sub(r'[<>]', '', str(text or '')).strip()
    return cleaned[:max_len].strip()


def sanitize_yt_tags(tags):
    out = []
    seen = set()
    total_len = 0
    for t in (tags or []):
        ct = sanitize_yt_text(t, 40)
        if not ct or ct.lower() in seen:
            continue
        if len(out) >= 18 or total_len + len(ct) + 3 > 440:
            break
        seen.add(ct.lower())
        out.append(ct)
        total_len += len(ct) + 3
    return out or ['Supreme Court of India', 'Indian Constitution', 'Landmark Judgments', 'YouTube Shorts']


def upload_youtube_fresh(video_path, thumb_path, plan, topic):
    title = sanitize_yt_text(plan.get('seoTitle') or f"{topic['Case Name']} | Supreme Court #Shorts", 99)
    if '#short' not in title.lower():
        title = (title[:91].rstrip() + ' #Shorts').strip()
    description = sanitize_yt_text(
        plan.get('description') or f"{topic['Case Name']} ({topic.get('Year')}) — Supreme Court Landmark Judgment in Hinglish.",
        4500,
    )
    tags = sanitize_yt_tags(
        plan.get('tags') or ['Supreme Court of India', 'Indian Constitution', 'Landmark Judgments', 'UPSC', 'CLAT', 'YouTube Shorts']
    )
    body = {
        'snippet': {
            'title': title,
            'description': description,
            'tags': tags,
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

    resp = None
    last_err = None
    for session_try in (1, 2):
        yt, _ = build_google_clients()
        if not yt:
            raise RuntimeError('Failed to build fresh YouTube client before upload')
        media = MediaFileUpload(str(video_path), chunksize=4 * 1024 * 1024, resumable=True, mimetype='video/mp4')
        req = yt.videos().insert(part='snippet,status', body=body, media_body=media)

        chunk_retries = 0
        any_progress = False
        while resp is None:
            try:
                status, resp = req.next_chunk()
                if status is not None:
                    any_progress = True
                    print(f'YouTube upload progress: {int(status.progress() * 100)}%', flush=True)
                chunk_retries = 0
            except Exception as exc:
                last_err = exc
                if not _is_retryable_error(exc):
                    raise
                chunk_retries += 1
                if chunk_retries > 6:
                    break
                wait = min(30, 3 * chunk_retries)
                print(f'Upload chunk retry {chunk_retries}/6 after {type(exc).__name__}: {exc} (waiting {wait}s)...', flush=True)
                reset_client_sockets(yt)
                time.sleep(wait)
        if resp is not None:
            break
        if any_progress or session_try == 2:
            raise RuntimeError(f'YouTube upload failed after retries: {last_err}') from last_err
        print('Restarting upload session with fresh YouTube client (0% uploaded so far)...', flush=True)
        time.sleep(5)

    vid = resp['id']
    yt_host = '.'.join(['www', 'youtube', 'com'])
    yt_base = clean_http_url(f'https://{yt_host}/watch?v=')
    print(f'Uploaded Short videoId={vid} {yt_base}{vid}', flush=True)

    resolved_thumb = _resolve_short_thumbnail(thumb_path)
    if resolved_thumb:
        time.sleep(4)
        for t_try in (1, 2, 3, 4):
            try:
                yt_thumb, _ = build_google_clients()
                if not yt_thumb:
                    raise RuntimeError('Failed to build fresh YouTube client for thumbnail')
                yt_thumb.thumbnails().set(
                    videoId=vid,
                    media_body=MediaFileUpload(str(resolved_thumb), mimetype='image/jpeg', resumable=False),
                ).execute()
                print(f'Custom thumbnail applied from {resolved_thumb.name} ({resolved_thumb.stat().st_size} bytes)', flush=True)
                break
            except Exception as exc:
                if t_try < 4:
                    print(f'Thumbnail attempt {t_try}/4 failed ({exc}); waiting 8s...', flush=True)
                    time.sleep(8)
                else:
                    print(f'WARNING: Custom thumbnail skipped after 4 tries ({exc}); artifact {resolved_thumb.name} is saved in renders/.', flush=True)
    else:
        print('WARNING: No valid JPEG thumbnail file found in renders/ to attach.', flush=True)
    return vid


def mark_sheet_published_fresh(topic, vid):
    if not SHEET_ID:
        raise RuntimeError('Missing SHORTS_SHEET_ID or LEX_SHEET_ID environment variable / GitHub Secret')
    status_col = topic.get('_status_col', 'H')
    row_num = topic['_row']
    tab = topic['_tab']
    cell_range = f"'{tab}'!{status_col}{row_num}"

    def _update():
        _, fresh_sheets = build_google_clients()
        if not fresh_sheets:
            raise RuntimeError('Google Sheets client unavailable')
        fresh_sheets.spreadsheets().values().update(
            spreadsheetId=SHEET_ID,
            range=cell_range,
            valueInputOption='USER_ENTERED',
            body={'values': [['Published']]},
        ).execute()

    retry_op(_update, label=f'Google Sheets update {cell_range}', attempts=4, base_delay=4.0)
    print(f'Marked {cell_range} as Published (videoId={vid}).', flush=True)


def main():
    now_ist = datetime.now(IST)
    today_weekday = now_ist.strftime('%A')
    print(f'Run started at {now_ist.isoformat()} (weekday={today_weekday}, event={TRIGGER_EVENT}, dry_run={DRY_RUN}, max_shorts_per_day={MAX_SHORTS_PER_DAY})', flush=True)

    yt, sheets = build_google_clients()

    if TRIGGER_EVENT == 'schedule' and not DRY_RUN:
        recent_videos = fetch_recent_channel_videos(yt) if yt else []
        if yt and not SR_NO_OVERRIDE:
            uploaded_today = count_uploaded_today_ist(yt, recent_videos)
            if uploaded_today >= MAX_SHORTS_PER_DAY:
                print(f'Skipping: {uploaded_today}/{MAX_SHORTS_PER_DAY} Short video(s) already uploaded today ({now_ist.strftime("%Y-%m-%d")} IST).', flush=True)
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
    run_with_retry([py, 'tools/voice.py', '.'], label='Edge-TTS voiceover', attempts=3, delay=6)
    lines_data = json.loads((ROOT / 'data' / 'lines.json').read_text(encoding='utf-8'))
    dur = float(lines_data['duration'])
    if dur > 58.0:
        plan['script']['gap'] = 0.14
        new_spd = min(1.42, round(plan['script']['speed'] * (dur / 54.5), 2))
        print(f'Narration duration {dur:.2f}s > 58.0s; tightening gap=0.14 & speed={new_spd} for crisp <=58s Short.', flush=True)
        plan['script']['speed'] = new_spd
        write_script_json(plan)
        run_with_retry([py, 'tools/voice.py', '.'], label='Edge-TTS voiceover (retimed)', attempts=3, delay=6)
        lines_data = json.loads((ROOT / 'data' / 'lines.json').read_text(encoding='utf-8'))

    run([py, 'tools/words.py', '.'])
    run(['node', 'tools/capture.mjs', 'check'])
    run(['node', 'tools/capture.mjs', 'cues'])
    run([py, 'tools/mix.py', '.'])

    cov_idx = min(plan['coverLineIndex'], len(lines_data['lines']) - 1)
    cov_line = lines_data['lines'][cov_idx]
    cov_t = round((float(cov_line['start']) + float(cov_line['end'])) * 0.52, 2)
    run(['node', 'tools/capture.mjs', 'frames', 'renders', str(cov_t)])
    thumb_path = ROOT / 'renders' / f't{cov_t:.2f}.jpg'

    workers = os.environ.get('WORKERS', '2')
    run(['node', 'tools/capture.mjs', 'video', 'renders/output.mp4', workers])
    video_path = ROOT / 'renders' / 'output.mp4'
    if not video_path.exists() or video_path.stat().st_size < 100_000:
        raise RuntimeError(f'Rendered video missing or too small: {video_path}')

    probe = subprocess.check_output(
        ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', str(video_path)],
        text=True,
    ).strip()
    print(f'Verified rendered Short duration: {probe} s ({video_path.stat().st_size / (1024 * 1024):.1f} MB)', flush=True)

    if DRY_RUN or not yt:
        print('DRY_RUN=true or Google credentials absent; skipping YouTube upload & Sheet update.', flush=True)
        return

    vid = upload_youtube_fresh(video_path, thumb_path, plan, topic)
    yt_host = '.'.join(['www', 'youtube', 'com'])
    url = clean_http_url(f'https://{yt_host}/watch?v={vid}')

    if PRIVACY_STATUS.lower() == 'private':
        print(f'Private test upload complete ({url}) — keeping Google Sheet Pending & published.json clean.', flush=True)
        return

    pub_list = ledger.setdefault('published', [])
    if not any(str(item.get('videoId', '')) == str(vid) for item in pub_list):
        pub_list.append({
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

    if sheets:
        try:
            mark_sheet_published_fresh(topic, vid)
        except Exception as exc:
            print(f'WARNING: Video is LIVE ({url}) & saved to shorts/published.json, but Sheet update failed: {exc}', flush=True)

    print(f'Published Short Sr. No. {topic["Sr. No."]} cleanly: {url}', flush=True)


if __name__ == '__main__':
    main()
