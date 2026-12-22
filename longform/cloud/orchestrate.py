"""Lex India 100% Free Cloud Orchestrator (GitHub Actions + Gemini Free Tier + YouTube & Sheets APIs)."""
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
IST = timezone(timedelta(hours=5, minutes=30))
SHEET_ID = (os.environ.get('LEX_SHEET_ID') or '').strip()
CHANNEL_UPLOADS_PL = os.environ.get('LEX_UPLOADS_PLAYLIST', 'UUHBFWPp4Z-qJxcBX4XQj8Aw').strip()
GEMINI_KEY = os.environ.get('GEMINI_API_KEY', '').strip()
SR_NO_OVERRIDE = os.environ.get('SR_NO', '').strip()
PRIVACY_STATUS = os.environ.get('PRIVACY_STATUS', 'public').strip() or 'public'
DRY_RUN = os.environ.get('DRY_RUN', 'false').lower() == 'true'
TRIGGER_EVENT = os.environ.get('GITHUB_EVENT_NAME', 'manual')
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
    if '](' in s and s.endswith(')'):
        s = s.split('](', 1)[1][:-1].strip()
    s = s.lstrip('<').rstrip('>')
    return s.strip()


def sanitize_legal_text(s):
    out = str(s or '')
    for pat, rep in SLANG_FIXES:
        out = re.sub(pat, rep, out, flags=re.IGNORECASE)
    return out


def _sanitize_nested(obj):
    if isinstance(obj, str):
        return sanitize_legal_text(obj)
    if isinstance(obj, list):
        return [_sanitize_nested(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _sanitize_nested(v) for k, v in obj.items()}
    return obj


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
    cid = os.environ['GOOGLE_CLIENT_ID'].strip()
    csec = os.environ['GOOGLE_CLIENT_SECRET'].strip()
    rtok = os.environ['GOOGLE_REFRESH_TOKEN'].strip()
    oauth_host = '.'.join(['oauth2', 'googleapis', 'com'])
    gapi_host = '.'.join(['www', 'googleapis', 'com'])
    token_uri = clean_http_url(f'https://{oauth_host}/token')
    gapi_base = clean_http_url(f'https://{gapi_host}')
    creds = Credentials(
        token=None,
        refresh_token=rtok,
        token_uri=token_uri,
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


def col_index_to_letter(idx):
    out = ''
    n = idx + 1
    while n > 0:
        n, rem = divmod(n - 1, 26)
        out = chr(ord('A') + rem) + out
    return out


def already_uploaded_today_ist(yt):
    now_ist = datetime.now(IST)
    today_str = now_ist.strftime('%Y-%m-%d')

    def _fetch():
        reset_client_sockets(yt)
        resp = yt.playlistItems().list(part='snippet,contentDetails', playlistId=CHANNEL_UPLOADS_PL, maxResults=15).execute()
        vids = [it['contentDetails']['videoId'] for it in resp.get('items', [])]
        if not vids:
            return []
        details = yt.videos().list(part='snippet,contentDetails,status', id=','.join(vids)).execute()
        return details.get('items', [])

    items = retry_op(_fetch, label='YouTube recent uploads check', attempts=4, base_delay=4.0)
    for v in items:
        if v.get('status', {}).get('privacyStatus') == 'private':
            continue
        pub_utc = datetime.fromisoformat(v['snippet']['publishedAt'].replace('Z', '+00:00'))
        pub_ist = pub_utc.astimezone(IST).strftime('%Y-%m-%d')
        dur = v['contentDetails'].get('duration', '')
        m = re.match(r'^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$', dur)
        secs = (int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)) if m else 0
        if pub_ist == today_str and secs >= 180:
            print(f"Already published long-form video today ({today_str} IST): {v['id']} ({v['snippet']['title']})", flush=True)
            return True
    return False


def pick_topic(sheets, today_weekday):
    if not SHEET_ID:
        raise RuntimeError('Missing LEX_SHEET_ID environment variable / GitHub Secret')
    res = retry_op(
        lambda: sheets.spreadsheets().values().get(spreadsheetId=SHEET_ID, range="'Long-Form Topics'!A1:Z500").execute(),
        label='Google Sheets read Long-Form Topics',
        attempts=4,
        base_delay=4.0,
    )
    rows = res.get('values', [])
    if len(rows) < 2:
        raise RuntimeError('No rows found in Long-Form Topics')
    headers = rows[0]
    status_idx = next((i for i, h in enumerate(headers) if h.strip().lower() == 'status'), 10)
    status_col = col_index_to_letter(status_idx)

    day_candidates = []
    any_candidates = []
    for idx, row in enumerate(rows[1:], start=2):
        if not any(str(cell).strip() for cell in row):
            continue
        padded = row + [''] * max(0, len(headers) - len(row))
        rec = dict(zip(headers, padded))
        rec['_row'] = idx
        rec['_status_col'] = status_col
        if SR_NO_OVERRIDE:
            if str(rec.get('Sr. No.', '')).strip() == SR_NO_OVERRIDE:
                return rec
            continue
        if not str(rec.get('Topic / Subject', '')).strip():
            continue
        status = rec.get('Status', '').strip().lower()
        if status in ('ready for review', 'pending'):
            any_candidates.append(rec)
            pday = rec.get('Publish Day', '').strip().lower()
            if not pday or pday == today_weekday.lower():
                day_candidates.append(rec)

    if SR_NO_OVERRIDE:
        raise RuntimeError(f'Sr. No. {SR_NO_OVERRIDE} not found in sheet')

    pool = day_candidates if day_candidates else (any_candidates if TRIGGER_EVENT == 'workflow_dispatch' else [])
    if not pool:
        return None
    ready = [c for c in pool if c.get('Status', '').strip().lower() == 'ready for review']
    return ready[0] if ready else pool[0]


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

    prompt = f"""You are a veteran Indian documentary screenwriter and master legal storyteller (think Vox / Johnny Harris / Nitish Rajput) writing for "Lex India | Indian Law & Constitution" (@lexindiadaily).
Create an addictive, un-skippable 16:9 Hinglish explainer video plan in STRICT JSON for:
- Sr. No.: {topic.get('Sr. No.')}
- Topic: {topic.get('Topic / Subject')}
- Category: {topic.get('Category')}
- Target Duration: {topic.get('Target Duration')} (target ~78 to 96 spoken lines, ~1,150-1,400 words total, fast rhythmic pacing)
- SEO YouTube Title: {topic.get('SEO YouTube Title')}
- Core Sections / Articles: {topic.get('Core Sections / Articles Covered')}
- Hook & 5-Step Chapter Outline: {topic.get('Video Hook & 5-Step Chapter Outline')}
- Thumbnail Text Idea: {topic.get('Thumbnail Text Idea')}
- Related Short to Link: {topic.get('Related Short to Link')}

MASTER STORYTELLER & RETENTION BLUEPRINT (MANDATORY):
1. **COLD-OPEN IN MEDIA RES (Lines 0-5):** NEVER start with "Welcome", "Aaj hum dekhenge", "Chaliye samajhte hain", or "Socho ek din...". Drop the viewer straight into a high-stakes Indian crisis, shock paradox, or ticking clock within 3 seconds! Example: "Raat ke 2 baje... police bina warrant aapka darwaza khatkhatati hai." -> "99% Indians wahi ghabra kar phone de dete hain — par ek 4-line ka kanoon usi pal police ka haath rok sakta hai!"
2. **CONFLICT -> WEAPON -> TWIST -> OPEN LOOP IN EVERY CHAPTER:**
  - Do NOT read Articles like an NCERT textbook list! Anchor EVERY concept to a dramatic real Indian Supreme Court clash, an everyday trap ("Agar aapka private boss aapko chup karaaye, toh kya Article 19 bachayega? GALAT!"), and an exam trap ("UPSC/CLAT mein 80% log yahi galti karte hain...").
  - NEVER announce "Chapter Two shuru karte hain." Close every chapter with a **cliffhanger open loop** that pulls the viewer straight into the next chapter ("Par agar Police ke saath khud Parliament hi aapka haq chheen le toh? Yahi sawaal Bharat ke sabse bade Constitutional clash ki shuruat bana...").
3. **DYNAMIC RHYTHM (NO MONOTONE LECTURE!):**
  - Alternate ultra-short 4-7 word punch lines ("Aur wahi sab palat gaya!", "Par rukiye — asli twist abhi baaki hai.", "Ek signature... aur sab khatam.") with crisp 11-14 word narrative sentences. NEVER write 3 long sentences in a row!
  - Use per-line `"gap": 0.20` after punch lines and `"gap": 0.28`-`0.32` after big twists (never mash two separate sentences together with < 0.20 s gap).
4. **VISUAL DOPAMINE:** Generate **24 to 30 distinct scenes** (`scenes` array) so the screen refreshes every ~12-18 seconds with `chapterSplash`, `articleSplit`, `pillarFlow`, `comparisonMatrix`, `sixRights`, `writsDeck`, and ending on `outroCard`.
5. **DIGNIFIED LEGAL TONE (STRICT):** Sound like a sharp, respectful Indian legal documentary narrator (`hungama`, `bada mod`, `teekha sawaal`). STRICTLY FORBIDDEN: cheap slang, crude/vulgar words, or weird medical typos (NEVER write `bawasir`, `bawal`, `lafda`, `kaand`, `bakwas`, `ghanta`). Every Hindi word must be spelled accurately.

Return a single JSON object with EXACTLY these top-level keys:
{{
  "seoTitle": "...",
  "description": "Compelling 2-line Hinglish hook + summary + related short mention",
  "tags": ["tag1", "tag2", ... 8 tags],
  "thumbnail": {{
    "kicker": "LEX INDIA • ...",
    "line1": "SHORT BOLD LINE 1 (max 18 chars)",
    "line2": "SHORT LINE 2 (max 16 chars)",
    "pill": "YELLOW PILL TEXT (max 24 chars)",
    "sub1": "KEY TAGS • SUMMARY",
    "sub2": "CITIZENS & UPSC",
    "shieldLabel": "32"
  }},
  "chapters": [
    {{"id": "intro", "label": "Intro", "startLine": 0}},
    {{"id": "ch1", "label": "1. ...", "startLine": 8}},
    {{"id": "ch2", "label": "2. ...", "startLine": 22}},
    {{"id": "ch3", "label": "3. ...", "startLine": 40}},
    {{"id": "ch4", "label": "4. ...", "startLine": 56}},
    {{"id": "ch5", "label": "5. ...", "startLine": 70}}
  ],
  "script": {{
    "title": "{topic.get('SEO YouTube Title')}",
    "voice": "hi-IN-SwaraNeural",
    "speed": 1.13,
    "lead": 0.22,
    "outro": 0.60,
    "gap": 0.25,
    "music": "bed",
    "sources": ["Constitution of India...", "Landmark SC Case..."],
    "lines": [
      {{
        "text": "Raat ke 2 baje... police bina warrant aapka darwaza khatkhatati hai!",
        "speak": "रात के दो बजे, पुलिस बिना वारंट आपके घर का दरवाज़ा खटखटाती है!",
        "caps": "Raat ke *2 baje | police bina *warrant darwaza khatkhatati hai!",
        "gap": 0.22
      }},
      {{
        "text": "99% log wahi ghabra jaate hain — par Constitution ne aapko ek silent hathiyar diya hai.",
        "speak": "99 percent लोग वहीं घबरा जाते हैं, पर Indian Constitution ने आपको एक silent हथियार दिया है.",
        "caps": "*99% log ghabra jaate hain | par aapke paas *hathiyar hai.",
        "gap": 0.28
      }}
    ]
  }},
  "scenes": [
    {{
      "id": "S01",
      "startLine": 0,
      "tag": "HOOK",
      "layout": "titleHero",
      "props": {{"kicker": "...", "headline": "...", "subline": "...", "chips": ["...", "..."], "prop": "book"}}
    }}
  ]
}}

STRICT HINGLISH & DUAL-SCRIPT RULES (CRITICAL — DO NOT VIOLATE):
1. Conversational Indian Hinglish style ONLY: vivid, dramatic, crisp everyday Hinglish. NEVER write stiff Sanskritized/translated Hindi ("कल्पना कीजिए", "तत्पश्चात", "अधिनियमित", "उपबंध").
2. `text`, `caps`, `seoTitle`, `thumbnail`, `chapters[].label`, and ALL `scenes[].props` MUST be in Roman Hinglish / English (Latin/ASCII script ONLY — ZERO Devanagari characters on screen).
3. `speak` MUST be natural conversational Devanagari Hindi mixed seamlessly with clean standard English legal/everyday words kept in English (e.g., `Constitution`, `Fundamental Rights`, `Supreme Court`, `Article 21`, `Emergency`, `Parliament`, `Warrant`, `Bail`). NEVER force awkward phonetic Devanagari spellings like `कॉन्स्टिट्यूशन` or `फ़ंडामेंटल`, NEVER use `,.` together, and write Roman numerals as Arabic digits (`Part 3`, not `Part III`) and Hindi numbers/ordinals cleanly (`चौवालीसवें Amendment`).
  - WRONG `speak`: "इंडियन कॉन्स्टिट्यूशन के पार्ट थ्री में चौबीस आर्टिकल कवच है,."
  - RIGHT `speak`: "Indian Constitution के Part 3 में एक ऐसा 24-Article कवच है,"
4. Keep word order aligned between `text` and `speak` so live caption highlights land on the exact spoken phrase.

Allowed scene `layout` values and their exact `props`:
1. `titleHero`: `{{"kicker", "headline", "subline", "chips": [..], "prop": "book|scales|court|shield"}}`
2. `chapterSplash`: `{{"chapterNum": "CHAPTER 1", "title": "...", "subtitle": "..."}}`
3. `pillarFlow`: `{{"kicker", "title", "mode": "grid|pipeline", "nodes": [{{"tag", "heading", "body", "color": "navy|cyan|crimson|emerald|saffron"}}], "verdict": {{"bg": "navy|crimson|emerald", "text": "..."}}}}` (2-4 nodes in grid, 3 in pipeline)
4. `sixRights`: `{{"kicker", "title", "items": [{{"articles", "name", "desc", "color"}}], "cycleActive": true}}` (4 or 6 items)
5. `articleSplit`: `{{"kicker", "articleBadge", "title", "accent": "navy|cyan|crimson|emerald|saffron", "rightVisual": "scales|goldenTriangle|freedom6|arrest24|child14|religion|court", "visualTitle", "visualSub", "points": [{{"tag", "heading", "body", "alert": false}}], "caseBox": {{"title", "note"}}}}` (max 3 points)
6. `comparisonMatrix`: `{{"kicker", "title", "leftTitle", "leftColor": "emerald|navy", "leftItems": [{{"art", "desc"}}], "rightTitle", "rightColor": "cyan|crimson", "rightItems": [{{"art", "desc"}}], "footer"}}` (4-5 rows per side)
7. `writsDeck`: `{{"kicker", "title", "writs": [{{"name", "latin", "meaning", "color"}}], "footer"}}` (5 items)
8. `outroCard`: `{{"title", "relatedShort", "nextTeaser"}}`

Make 24-30 scenes covering startLine 0 through the final lines with fast visual momentum, starting each major section with `chapterSplash` and ending with `outroCard`. Every legal fact must be 100% accurate under current Indian law (BNS/BNSS/BSA/Constitution)."""

    body = {
        'contents': [{'parts': [{'text': prompt}]}],
        'generationConfig': {'responseMimeType': 'application/json', 'temperature': 0.3},
    }
    gemini_host = '.'.join(['generativelanguage', 'googleapis', 'com'])
    gemini_base = clean_http_url(f'https://{gemini_host}/v1beta/models/')
    model_chain = _resolve_gemini_models()
    dead_models = set()
    discovered_extra = False
    t_overall = time.monotonic()
    max_total_sec = 420.0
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
                print(f'Generating long-form plan with Gemini model: {model} (pass {pass_num}/3)', flush=True)
                r = requests.post(url, json=body, timeout=110)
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
                txt = payload['candidates'][0]['content']['parts'][0]['text']
                plan = extract_json_object(txt)
                return validate_plan(plan, topic)
            except Exception as exc:
                last_err = f'{model}: {exc}'
                if isinstance(exc, (requests.RequestException, json.JSONDecodeError)):
                    saw_transient = True
                print(f'Skipping {model} ({last_err}) — trying next model...', flush=True)
        if not saw_transient:
            break
    raise RuntimeError(f'All Gemini models failed: {last_err}')


def validate_plan(plan, topic):
    if not isinstance(plan, dict) or not isinstance(plan.get('script'), dict):
        raise RuntimeError('Gemini returned invalid plan structure (missing script object)')
    plan = _sanitize_nested(plan)
    raw_lines = plan['script'].get('lines') or []
    lines = [ln for ln in raw_lines if isinstance(ln, dict) and str(ln.get('text') or ln.get('speak') or '').strip()]
    n = len(lines)
    if n < 20:
        raise RuntimeError(f'Too few lines generated: {n}')
    dev_warn = 0
    for ln in lines:
        ln['text'] = str(ln.get('text') or ln.get('speak') or '').replace('।', '.').strip()
        if not ln['text'].endswith(('.', '?', '!')):
            ln['text'] += '.'
        if ln.get('caps'):
            ln['caps'] = str(ln['caps']).replace('।', '.').strip()
        if re.search(r'[\u0900-\u097f]', ln['text']):
            dev_warn += 1
        ln['speak'] = sanitize_edge_hindi(ln.get('speak') or ln['text'])
    plan['script']['lines'] = lines
    if dev_warn:
        print(f'Warning: {dev_warn} line(s) had Devanagari in text; Ubuntu Noto fallback enabled.', flush=True)
    for ch in plan.get('chapters', []):
        ch['startLine'] = max(0, min(n - 1, int(ch.get('startLine', 0))))
    prev = 0
    for i, sc in enumerate(plan.get('scenes', [])):
        sl = max(prev, min(n - 1, int(sc.get('startLine', 0))))
        if i == 0:
            sl = 0
        sc['startLine'] = sl
        prev = sl
    sc_cfg = plan['script']
    sc_cfg['voice'] = sc_cfg.get('voice') or 'hi-IN-SwaraNeural'
    sc_cfg['speed'] = max(1.06, min(1.18, float(sc_cfg.get('speed', 1.13))))
    sc_cfg['lead'] = float(sc_cfg.get('lead', 0.22))
    sc_cfg['outro'] = float(sc_cfg.get('outro', 0.60))
    sc_cfg['gap'] = max(0.20, min(0.32, float(sc_cfg.get('gap', 0.25))))
    sc_cfg.setdefault('music', 'bed')
    plan.setdefault('seoTitle', topic.get('SEO YouTube Title'))
    return plan


def inject_real_chapter_timestamps(description, chapters, lines_data):
    """Replace guessed timestamps in YouTube description with actual start times from data/lines.json."""
    lines = lines_data.get('lines', [])
    if not chapters or not lines:
        return description
    ts_lines = ['Chapters:']
    for idx, ch in enumerate(chapters):
        s_idx = max(0, min(len(lines) - 1, int(ch.get('startLine', 0))))
        sec = 0.0 if idx == 0 else float(lines[s_idx].get('start', 0.0))
        mm, ss = divmod(int(round(sec)), 60)
        ts_lines.append(f'{mm}:{ss:02d} - {ch.get("label", f"Part {idx + 1}")}')
    block = '\n'.join(ts_lines)
    cleaned = re.sub(
        r'(?is)(?:\n+)?(?:timestamps|chapters)\s*:\s*(?:\n\s*\d{1,2}:\d{2}[^\n]*)+',
        '',
        description or '',
    ).strip()
    return f'{cleaned}\n\n{block}'.strip()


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
    return out or ['Lex India', 'Indian Constitution', 'UPSC', 'Indian Law']


def upload_youtube_fresh(video_path, thumb_path, plan, topic):
    title = sanitize_yt_text(plan.get('seoTitle') or topic.get('SEO YouTube Title') or topic.get('Topic / Subject'), 100)
    description = sanitize_yt_text(
        plan.get('description') or f"{topic['Topic / Subject']} — Complete Legal Breakdown by Lex India (@lexindiadaily).",
        4800,
    )
    tags = sanitize_yt_tags(plan.get('tags') or ['Lex India', 'Indian Constitution', 'UPSC', 'Indian Law'])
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
        media = MediaFileUpload(str(video_path), chunksize=4 * 1024 * 1024, resumable=True, mimetype='video/mp4')
        req = yt.videos().insert(part='snippet,status', body=body, media_body=media)

        chunk_retries = 0
        any_progress = False
        while resp is None:
            try:
                status, resp = req.next_chunk()
                if status is not None:
                    any_progress = True
                    print(f'Upload progress: {int(status.progress() * 100)}%', flush=True)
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
    print(f'Uploaded YouTube video: {yt_base}{vid}', flush=True)
    if thumb_path.exists():
        for t_try in (1, 2, 3):
            try:
                yt_thumb, _ = build_google_clients()
                yt_thumb.thumbnails().set(
                    videoId=vid,
                    media_body=MediaFileUpload(str(thumb_path), mimetype='image/png'),
                ).execute()
                print('Custom thumbnail attached.', flush=True)
                break
            except Exception as exc:
                if t_try < 3:
                    print(f'Thumbnail attempt {t_try}/3 failed ({exc}); waiting 6s...', flush=True)
                    time.sleep(6)
                else:
                    print(f'Thumbnail attach warning (non-fatal): {exc}', flush=True)
    return vid


def mark_sheet_published_fresh(topic, vid):
    if not SHEET_ID:
        raise RuntimeError('Missing LEX_SHEET_ID environment variable / GitHub Secret')
    row_num = topic['_row']
    status_col = topic.get('_status_col', 'K')
    cell_range = f"'Long-Form Topics'!{status_col}{row_num}"

    def _update():
        _, fresh_sheets = build_google_clients()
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
    print(f'Run started at {now_ist.isoformat()} (weekday={today_weekday}, event={TRIGGER_EVENT}, dry_run={DRY_RUN})', flush=True)

    yt, sheets = build_google_clients()

    if TRIGGER_EVENT == 'schedule' and not DRY_RUN:
        if today_weekday not in ('Wednesday', 'Sunday'):
            print(f'Skipping: today is {today_weekday}, not Wednesday/Sunday.', flush=True)
            return
        if already_uploaded_today_ist(yt):
            print('Skipping: 1 long-form video already uploaded today (IST).', flush=True)
            return

    topic = pick_topic(sheets, today_weekday)
    if not topic:
        print('No pending/ready topic matching today. Done.', flush=True)
        return
    print(f"Selected topic Sr. {topic.get('Sr. No.')}: {topic.get('Topic / Subject')} (Status={topic.get('Status')})", flush=True)

    plan = generate_plan_with_gemini(topic)
    (ROOT / 'plan.json').write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding='utf-8')
    (ROOT / 'script.json').write_text(json.dumps(plan['script'], indent=2, ensure_ascii=False), encoding='utf-8')

    py = sys.executable
    run_with_retry([py, 'tools/voice.py', '.'], label='Edge-TTS voiceover', attempts=3, delay=6)
    lines_data = json.loads((ROOT / 'data' / 'lines.json').read_text(encoding='utf-8'))
    plan['description'] = inject_real_chapter_timestamps(plan.get('description', ''), plan.get('chapters', []), lines_data)
    (ROOT / 'plan.json').write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding='utf-8')
    run([py, 'tools/words.py', '.'])
    run(['node', 'tools/capture.mjs', 'check'])
    run(['node', 'tools/capture.mjs', 'cues'])
    run(['node', 'tools/capture.mjs', 'thumb', 'renders/thumbnail.png'])
    run([py, 'tools/mix.py', '.'])
    run(['node', 'tools/capture.mjs', 'video', 'renders/output.mp4', os.environ.get('WORKERS', '2')])

    video_path = ROOT / 'renders' / 'output.mp4'
    if not video_path.exists() or video_path.stat().st_size < 100_000:
        raise RuntimeError(f'Rendered video missing or too small: {video_path}')

    if DRY_RUN:
        print('DRY_RUN=true: skipping YouTube upload and Sheet Published update.', flush=True)
        return

    vid = upload_youtube_fresh(video_path, ROOT / 'renders' / 'thumbnail.png', plan, topic)
    yt_host = '.'.join(['www', 'youtube', 'com'])
    url = clean_http_url(f'https://{yt_host}/watch?v={vid}')

    if PRIVACY_STATUS.lower() == 'private':
        print(f'Private test upload complete ({url}) — keeping Google Sheet Pending.', flush=True)
        return

    try:
        mark_sheet_published_fresh(topic, vid)
    except Exception as exc:
        print(f'WARNING: Video is LIVE ({url}), but Sheet update failed: {exc}', flush=True)


if __name__ == '__main__':
    main()
