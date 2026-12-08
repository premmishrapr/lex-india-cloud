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
    or 'YOUR_GOOGLE_SHEET_ID'
).strip()
SHORTS_TAB_NAME = os.environ.get('SHORTS_SHEET_TAB', 'Shorts Topics').strip() or 'Shorts Topics'
CHANNEL_UPLOADS_PL = os.environ.get('LEX_UPLOADS_PLAYLIST', 'UUHBFWPp4Z-qJxcBX4XQj8Aw').strip()
GEMINI_KEY = os.environ.get('GEMINI_API_KEY', '').strip()
SR_NO_OVERRIDE = os.environ.get('SR_NO', '').strip()
PRIVACY_STATUS = os.environ.get('PRIVACY_STATUS', 'public').strip() or 'public'
DRY_RUN = os.environ.get('DRY_RUN', 'false').lower() == 'true'
TRIGGER_EVENT = os.environ.get('GITHUB_EVENT_NAME', 'manual')
MAX_SHORTS_PER_DAY = int(os.environ.get('MAX_SHORTS_PER_DAY', '2').strip() or '2')
GEMINI_MODELS = ['gemini-2.5-flash', 'gemini-3.5-flash', 'gemini-3.5-flash-lite', 'gemini-3.0-flash']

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
    s = re.sub(r'^\[+', '', s) s = re.sub(r'[\[\]]', '', s)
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
    cid = os.environ.get('GOOGLE_CLIENT_ID', '').strip()
    csec = os.environ.get('GOOGLE_CLIENT_SECRET', '').strip()
    rtok = os.environ.get('GOOGLE_REFRESH_TOKEN', '').strip()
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
        return {'sheetId': SHEET_ID, 'published': []}
    try:
        data = json.loads(p.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {'sheetId': SHEET_ID, 'published': []}
    except Exception as exc:
        print(f'Warning: shorts/published.json unreadable ({exc}); starting fresh ledger.', flush=True)
        return {'sheetId': SHEET_ID, 'published': []}


def save_published_ledger(ledger):
    ledger['sheetId'] = SHEET_ID
    p = REPO / 'shorts' / 'published.json'
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(ledger, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def _parse_iso_duration_secs(dur):
    m = re.match(r'^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$', dur or '')
    if not m:
        return 0
    return int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)


def fetch_recent_channel_videos(yt, max_results=15):
    def _fetch():
        reset_client_sockets(yt)
        resp = yt.playlistItems().list(part='snippet,contentDetails', playlistId=CHANNEL_UPLOADS_PL, maxResults=max_results).execute()
        vids = [it['contentDetails']['videoId'] for it in resp.get('items', [])]
        if not vids:
            return []
        details = yt.videos().list(part='snippet,contentDetails,status', id=','.join(vids)).execute()
        return [
            v for v in details.get('items', [])
            if v.get('status', {}).get('privacyStatus') != 'private'
        ]

    return retry_op(_fetch, label='YouTube recent videos fetch', attempts=4, base_delay=4.0)


def count_uploaded_today_ist(yt, videos=None):
    today_str = datetime.now(IST).strftime('%Y-%m-%d')
    items = fetch_recent_channel_videos(yt) if videos is None else videos
    count = 0
    for v in items:
        pub_utc = datetime.fromisoformat(v['snippet']['publishedAt'].replace('Z', '+00:00'))
        pub_ist = pub_utc.astimezone(IST).strftime('%Y-%m-%d')
        secs = _parse_iso_duration_secs(v['contentDetails'].get('duration', ''))
        if pub_ist == today_str and 0 < secs < 180:
            count += 1
            print(f"Published Short today ({today_str} IST): {v['id']} ({v['snippet']['title']})", flush=True)
    return count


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
    live_entries = [
        item for item in ledger.get('published', [])
        if str(item.get('privacyStatus', 'public')).strip().lower() != 'private'
    ]
    published_sr = {str(item.get('srNo', '')).strip() for item in live_entries}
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
        meta = retry_op(
            lambda: sheets.spreadsheets().get(spreadsheetId=SHEET_ID).execute(),
            label='Google Sheets metadata fetch',
        )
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
        rows = res.get('values', [])
        if len(rows) < 2:
            raise RuntimeError(f"No rows found in '{tab}' tab of spreadsheet {SHEET_ID}")
        headers = rows[0]
        status_idx = next((i for i, h in enumerate(headers) if h.strip().lower() == 'status'), len(headers) - 1)
        status_col = col_index_to_letter(status_idx)
        recs = []
        for idx, r in enumerate(rows[1:], start=2):
            if not any(str(cell).strip() for cell in r):
                continue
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
    live_entries = [
        item for item in ledger.get('published', [])
        if str(item.get('privacyStatus', 'public')).strip().lower() != 'private'
    ]
    published_sr = {str(item.get('srNo', '')).strip() for item in live_entries}
    published_names = [str(item.get('caseName', '')).lower() for item in live_entries]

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
        for p in sorted(renders_dir.glob('t*.jpg'), key=
