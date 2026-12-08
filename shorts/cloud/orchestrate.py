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
CHANNEL_UPLOADS_PL = os.environ.get('LEX_UPLOADS_PLAYLIST', 'UUHBFWPp4Z-qJxcBX4XQj8Aw')
GEMINI_KEY = os.environ.get('GEMINI_API_KEY', '').strip()
SR_NO_OVERRIDE = os.environ.get('SR_NO', '').strip()
PRIVACY_STATUS = os.environ.get('PRIVACY_STATUS', 'public').strip() or 'public'
DRY_RUN = os.environ.get('DRY_RUN', 'false').lower() == 'true'
TRIGGER_EVENT = os.environ.get('GITHUB_EVENT_NAME', 'manual')
SHORTS_PUBLISH_DAYS = ('Monday', 'Tuesday', 'Thursday', 'Friday', 'Saturday')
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
    creds = Credentials(
        token=None,
        refresh_token=rtok,
        token_uri='[https://oauth2.googleapis.com/token](https://oauth2.googleapis.com/token)',
        client_id=cid,
        client_secret=csec,
        scopes=[
            '[https://www.googleapis.com/auth/spreadsheets](https://www.googleapis.com/auth/spreadsheets)',
            '[https://www.googleapis.com/auth/youtube.upload](https://www.googleapis.com/auth/youtube.upload)',
            '[https://www.googleapis.com/auth/youtube.readonly](https://www.googleapis.com/auth/youtube.readonly)',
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
    conns = getattr(http_obj, 'connections', None)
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
        return json.loads(p.read_text(encoding='utf-8'))
    except Exception as exc:
        print(f'Warning: shorts/published.json unreadable ({exc}); starting fresh ledger.', flush=True)
        return {'sheetId': SHEET_ID, 'published': []}


def save_published_ledger(ledger):
    ledger['sheetId'] = SHEET_ID
    p = REPO / 'shorts' / 'published.json'
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(ledger, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def _parse_iso_duration_secs(dur):
    m
