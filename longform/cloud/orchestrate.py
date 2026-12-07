"""Lex India 100% Free Cloud Orchestrator (GitHub Actions + Gemini Free Tier + YouTube & Sheets APIs)."""
import json, os, re, subprocess, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
import requests
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from tools.voice import sanitize_edge_hindi

ROOT = Path(__file__).resolve().parent
IST = timezone(timedelta(hours=5, minutes=30))
SHEET_ID = os.environ.get('LEX_SHEET_ID', 'YOUR_GOOGLE_SHEET_ID')
CHANNEL_UPLOADS_PL = os.environ.get('LEX_UPLOADS_PLAYLIST', 'UUHBFWPp4Z-qJxcBX4XQj8Aw')
GEMINI_KEY = os.environ.get('GEMINI_API_KEY', '').strip()
SR_NO_OVERRIDE = os.environ.get('SR_NO', '').strip()
PRIVACY_STATUS = os.environ.get('PRIVACY_STATUS', 'public').strip() or 'public'
DRY_RUN = os.environ.get('DRY_RUN', 'false').lower() == 'true'
TRIGGER_EVENT = os.environ.get('GITHUB_EVENT_NAME', 'manual')
GEMINI_MODELS = ['gemini-2.5-flash', 'gemini-3.5-flash', 'gemini-3.5-flash-lite', 'gemini-3.0-flash']


def get_google_creds():
    cid = os.environ['GOOGLE_CLIENT_ID']
    csec = os.environ['GOOGLE_CLIENT_SECRET']
    rtok = os.environ['GOOGLE_REFRESH_TOKEN']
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


def already_uploaded_today_ist(yt):
    now_ist = datetime.now(IST)
    today_str = now_ist.strftime('%Y-%m-%d')
    resp = yt.playlistItems().list(part='snippet,contentDetails', playlistId=CHANNEL_UPLOADS_PL, maxResults=10).execute()
    vids = [it['contentDetails']['videoId'] for it in resp.get('items', [])]
    if not vids:
        return False
    details = yt.videos().list(part='snippet,contentDetails', id=','.join(vids)).execute()
    for v in details.get('items', []):
        pub_utc = datetime.fromisoformat(v['snippet']['publishedAt'].replace('Z', '+00:00'))
        pub_ist = pub_utc.astimezone(IST).strftime('%Y-%m-%d')
        dur = v['contentDetails'].get('duration', '')
        # Check if any long-form video (>=3 min, i.e., contains M with >=3 or H) was published today IST
        m = re.match(r'^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$', dur)
        secs = (int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)) if m else 0
        if pub_ist == today_str and secs >= 180:
            print(f"Already published long-form video today ({today_str} IST): {v['id']} ({v['snippet']['title']})")
            return True
    return False


def pick_topic(sheets, today_weekday):
    res = sheets.spreadsheets().values().get(spreadsheetId=SHEET_ID, range="'Long-Form Topics'!A1:K100").execute()
    rows = res.get('values', [])
    if len(rows) < 2:
        raise RuntimeError('No rows found in Long-Form Topics')
    headers = rows[0]
    candidates = []
    for idx, row in enumerate(rows[1:], start=2):
        padded = row + [''] * (len(headers) - len(row))
        rec = dict(zip(headers, padded))
        rec['_row'] = idx
        if SR_NO_OVERRIDE:
            if str(rec.get('Sr. No.', '')).strip() == SR_NO_OVERRIDE:
                return rec
        elif rec.get('Status', '').strip() in ('Ready for Review', 'Pending'):
            if rec.get('Publish Day', '').strip().lower() == today_weekday.lower():
                candidates.append(rec)
    if SR_NO_OVERRIDE:
        raise RuntimeError(f'Sr. No. {SR_NO_OVERRIDE} not found in sheet')
    if not candidates:
        # Fallback when manually triggered on a non-Wed/Sun day: pick first Ready/Pending row
        if TRIGGER_EVENT == 'workflow_dispatch':
            for idx, row in enumerate(rows[1:], start=2):
                padded = row + [''] * (len(headers) - len(row))
                rec = dict(zip(headers, padded))
                rec['_row'] = idx
                if rec.get('Status', '').strip() in ('Ready for Review', 'Pending'):
                    return rec
        return None
    # Prefer Ready for Review first if any, else lowest Pending row
    ready = [c for c in candidates if c.get('Status', '').strip() == 'Ready for Review']
    return ready[0] if ready else candidates[0]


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
1. **COLD-OPEN IN MEDIA RES (Lines 0–5):** NEVER start with "Welcome", "Aaj hum dekhenge", "Chaliye samajhte hain", or "Socho ek din...". Drop the viewer straight into a high-stakes Indian crisis, shock paradox, or ticking clock within 3 seconds! Example: "Raat ke 2 baje... police bina warrant aapka darwaza tod deti hai." -> "99% Indians wahi ghabra kar phone de dete hain — par ek 4-line ka kanoon usi pal police ka haath rok sakta hai!"
2. **CONFLICT -> WEAPON -> TWIST -> OPEN LOOP IN EVERY CHAPTER:**
   - Do NOT read Articles like an NCERT textbook list! Anchor EVERY concept to a dramatic real Indian Supreme Court clash, an everyday trap ("Agar aapka private boss aapko chup karaaye, toh kya Article 19 bachayega? GALAT!"), and an exam trap ("UPSC/CLAT mein 80% log yahi galti karte hain...").
   - NEVER announce "Chapter Two shuru karte hain." Close every chapter with a **cliffhanger open loop** that pulls the viewer straight into the next chapter ("Par agar Police ke saath khud Parliament hi aapka haq chheen le toh? Yahi sawaal Bharat ke sabse bade Constitutional clash ki shuruat bana...").
3. **DYNAMIC RHYTHM (NO MONOTONE LECTURE!):**
   - Alternate ultra-short 4–7 word punch lines ("Aur wahi sab palat gaya!", "Par rukiye — asli twist abhi baaki hai.", "Ek signature... aur sab khatam.") with crisp 11–14 word narrative sentences. NEVER write 3 long sentences in a row!
   - Use per-line `"gap": 0.20` after punch lines and `"gap": 0.28`–`0.32` after big twists (never mash two separate sentences together with < 0.20 s gap).
4. **VISUAL DOPAMINE:** Generate **24 to 30 distinct scenes** (`scenes` array) so the screen refreshes every ~12–18 seconds with `chapterSplash`, `articleSplit`, `pillarFlow`, `comparisonMatrix`, `sixRights`, `writsDeck`, and ending on `outroCard`.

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
        'generationConfig': {'responseMimeType': 'application/json', 'temperature': 0.4},
    }
    last_err = None
    for model in GEMINI_MODELS:
        url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_KEY}'
        try:
            print(f'Generating long-form plan with Gemini model: {model}', flush=True)
            r = requests.post(url, json=body, timeout=180)
            if r.status_code != 200:
                last_err = f'{model} HTTP {r.status_code}: {r.text[:250]}'
                print(f'Skipping {model} ({last_err}) — trying next model...', flush=True)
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
    lines = plan['script']['lines']
    n = len(lines)
    if n < 20:
        raise RuntimeError(f'Too few lines generated: {n}')
    dev_warn = 0
    for ln in lines:
        ln['text'] = str(ln.get('text', '')).replace('।', '.').strip()
        if not ln['text'].endswith(('.', '?', '!')):
            ln['text'] += '.'
        if ln.get('caps'):
            ln['caps'] = str(ln['caps']).replace('।', '.').strip()
        if re.search(r'[\u0900-\u097f]', ln['text']):
            dev_warn += 1
        ln['speak'] = sanitize_edge_hindi(ln.get('speak') or ln['text'])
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


def upload_youtube(yt, video_path, thumb_path, plan, topic):
    body = {
        'snippet': {
            'title': (plan.get('seoTitle') or topic['SEO YouTube Title'])[:100],
            'description': plan.get('description') or f"{topic['Topic / Subject']} — Complete Legal Breakdown by Lex India (@lexindiadaily).",
            'tags': plan.get('tags') or ['Lex India', 'Indian Constitution', 'UPSC', 'Indian Law'],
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
        status, resp = req.next_chunk()
        if status:
            print(f'Upload progress: {int(status.progress() * 100)}%', flush=True)
    vid = resp['id']
    print(f'Uploaded YouTube video: https://www.youtube.com/watch?v={vid}')
    if thumb_path.exists():
        try:
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(thumb_path), mimetype='image/png')).execute()
            print('Custom thumbnail attached.')
        except Exception as e:
            print(f'Thumbnail attach warning (non-fatal): {e}')
    return vid


def main():
    now_ist = datetime.now(IST)
    today_weekday = now_ist.strftime('%A')
    print(f'Run started at {now_ist.isoformat()} (weekday={today_weekday}, event={TRIGGER_EVENT}, dry_run={DRY_RUN})')

    creds = get_google_creds()
    sheets = build('sheets', 'v4', credentials=creds)
    yt = build('youtube', 'v3', credentials=creds)

    if TRIGGER_EVENT == 'schedule' and not DRY_RUN:
        if today_weekday not in ('Wednesday', 'Sunday'):
            print(f'Skipping: today is {today_weekday}, not Wednesday/Sunday.')
            return
        if already_uploaded_today_ist(yt):
            print('Skipping: 1 long-form video already uploaded today (IST).')
            return

    topic = pick_topic(sheets, today_weekday)
    if not topic:
        print('No pending/ready topic matching today. Done.')
        return
    print(f"Selected topic Sr. {topic.get('Sr. No.')}: {topic.get('Topic / Subject')} (Status={topic.get('Status')})")

    plan = generate_plan_with_gemini(topic)
    (ROOT / 'plan.json').write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding='utf-8')
    (ROOT / 'script.json').write_text(json.dumps(plan['script'], indent=2, ensure_ascii=False), encoding='utf-8')

    py = sys.executable
    run([py, 'tools/voice.py', '.'])
    lines_data = json.loads((ROOT / 'data' / 'lines.json').read_text(encoding='utf-8'))
    plan['description'] = inject_real_chapter_timestamps(plan.get('description', ''), plan.get('chapters', []), lines_data)
    (ROOT / 'plan.json').write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding='utf-8')
    run([py, 'tools/words.py', '.'])
    run(['node', 'tools/capture.mjs', 'check'])
    run(['node', 'tools/capture.mjs', 'cues'])
    run(['node', 'tools/capture.mjs', 'thumb', 'renders/thumbnail.png'])
    run([py, 'tools/mix.py', '.'])
    run(['node', 'tools/capture.mjs', 'video', 'renders/output.mp4', os.environ.get('WORKERS', '4')])

    if DRY_RUN:
        print('DRY_RUN=true: skipping YouTube upload and Sheet Published update.')
        return

    vid = upload_youtube(yt, ROOT / 'renders/output.mp4', ROOT / 'renders/thumbnail.png', plan, topic)
    row_num = topic['_row']
    sheets.spreadsheets().values().update(
        spreadsheetId=SHEET_ID,
        range=f"'Long-Form Topics'!K{row_num}",
        valueInputOption='USER_ENTERED',
        body={'values': [['Published']]},
    ).execute()
    print(f'Marked Long-Form Topics!K{row_num} as Published (videoId={vid}).')


if __name__ == '__main__':
    main()
