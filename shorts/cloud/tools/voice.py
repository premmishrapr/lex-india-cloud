"""Cloud Narration for $0: Microsoft Edge Neural TTS (hi-IN-SwaraNeural / hi-IN-MadhurNeural) primary + Kokoro-82M fallback.

  python tools/voice.py <project>          script.json -> data/narration.wav + data/lines.json (exact line times)
  python tools/voice.py --list             supported voices
  python tools/voice.py --download         pre-download Kokoro fallback model files (~340 MB, once)
"""
import argparse, asyncio, json, os, re, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
import numpy as np
from scipy.io import wavfile

HOME = Path(os.environ.get('FACELESS_HOME', Path.home() / '.faceless-shorts'))
KDIR = HOME / 'kokoro'
FILES = {
    'kokoro-v1.0.onnx': 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx',
    'voices-v1.0.bin': 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin',
}
GOOD = {
    'hi-IN-SwaraNeural': 'Indian Hindi/Hinglish female, clearest & most natural (Edge Neural default)',
    'hi-IN-MadhurNeural': 'Indian Hindi/Hinglish male, warm newsreader (Edge Neural)',
    'hm_omega': 'Hindi/Hinglish male -> maps to hi-IN-MadhurNeural (Kokoro fallback hm_omega)',
    'hm_psi': 'Hindi/Hinglish male -> maps to hi-IN-MadhurNeural (Kokoro fallback hm_psi)',
    'hf_alpha': 'Hindi/Hinglish female -> maps to hi-IN-SwaraNeural (Kokoro fallback hf_alpha)',
    'hf_beta': 'Hindi/Hinglish female -> maps to hi-IN-SwaraNeural (Kokoro fallback hf_beta)',
    'am_michael': 'US male -> maps to en-US-AndrewNeural',
    'af_heart': 'US female -> maps to en-US-AriaNeural',
    'bm_george': 'UK male -> maps to en-GB-RyanNeural',
    'bf_emma': 'UK female -> maps to en-GB-SoniaNeural',
}
EDGE_MAP = {
    'hm_omega': 'hi-IN-MadhurNeural',
    'hm_psi': 'hi-IN-MadhurNeural',
    'hf_alpha': 'hi-IN-SwaraNeural',
    'hf_beta': 'hi-IN-SwaraNeural',
    'am_michael': 'en-US-AndrewNeural',
    'am_puck': 'en-US-GuyNeural',
    'am_fenrir': 'en-US-ChristopherNeural',
    'am_onyx': 'en-US-EricNeural',
    'af_heart': 'en-US-AriaNeural',
    'af_bella': 'en-US-AvaNeural',
    'af_nicole': 'en-US-JennyNeural',
    'bm_george': 'en-GB-RyanNeural',
    'bm_fable': 'en-GB-ThomasNeural',
    'bf_emma': 'en-GB-SoniaNeural',
}
KOKORO_MAP = {
    'hi-IN-MadhurNeural': 'hm_omega',
    'hi-IN-SwaraNeural': 'hf_alpha',
    'hi-IN-PrabhatNeural': 'hm_omega',
    'en-IN-PrabhatNeural': 'hm_omega',
    'en-IN-NeerjaNeural': 'hf_alpha',
    'en-US-AndrewNeural': 'am_michael',
    'en-US-AriaNeural': 'af_heart',
    'en-GB-RyanNeural': 'bm_george',
    'en-GB-SoniaNeural': 'bf_emma',
}
SR = 24000

_HI_0_99 = [
    'शून्य', 'एक', 'दो', 'तीन', 'चार', 'पाँच', 'छह', 'सात', 'आठ', 'नौ',
    'दस', 'ग्यारह', 'बारह', 'तेरह', 'चौदह', 'पंद्रह', 'सोलह', 'सत्रह', 'अठारह', 'उन्नीस',
    'बीस', 'इक्कीस', 'बाईस', 'तेईस', 'चौबीस', 'पच्चीस', 'छब्बीस', 'सत्ताईस', 'अट्ठाईस', 'उनतीस',
    'तीस', 'इकतीस', 'बत्तीस', 'तैंतीस', 'चौंतीस', 'पैंतीस', 'छत्तीस', 'सैंतीस', 'अड़तीस', 'उनतालीस',
    'चालीस', 'इकतालीस', 'बयालीस', 'तैंतालीस', 'चवालीस', 'पैंतालीस', 'छियालीस', 'सैंतालीस', 'अड़तालीस', 'उनचास',
    'पचास', 'इक्यावन', 'बावन', 'तिरेपन', 'चौवन', 'पचपन', 'छप्पन', 'सत्तावन', 'अट्ठावन', 'उनसठ',
    'साठ', 'इकसठ', 'बासठ', 'तिरेसठ', 'चौंसठ', 'पैंसठ', 'छियासठ', 'सड़सठ', 'अड़सठ', 'उनहत्तर',
    'सत्तर', 'इकहत्तर', 'बहत्तर', 'तिहत्तर', 'चौहत्तर', 'पचहत्तर', 'छिहत्तर', 'सतहत्तर', 'अठहत्तर', 'उनासी',
    'अस्सी', 'इक्यासी', 'बयासी', 'तिरासी', 'चौरासी', 'पचासी', 'छियासी', 'सत्तासी', 'अट्ठासी', 'नवासी',
    'नब्बे', 'इक्यानवे', 'बानवे', 'तिरानवे', 'चौरानवे', 'पचानवे', 'छियानवे', 'सत्तानवे', 'अट्ठानवे', 'निन्यानवे',
]

_ABBREV_MAP = [
    (r'\barticles\b', 'आर्टिकल्स'),
    (r'\barticle\b|\barts?\.', 'आर्टिकल'),
    (r'\bsections\b', 'सेक्शन्स'),
    (r'\bsection\b|\bsecs?\.', 'सेक्शन'),
    (r'\bdr\.', 'डॉक्टर'),
    (r'\bmr\.', 'मिस्टर'),
    (r'\bmrs\.', 'मिसेज़'),
    (r'\bcr\.?p\.?c\.?\b', 'सी आर पी सी'),
    (r'\bpart\s+iii\b', 'पार्ट थ्री'),
    (r'\bpart\s+iv\b', 'पार्ट फ़ोर'),
    (r'\bpart\s+ii\b', 'पार्ट टू'),
    (r'\bpart\s+i\b', 'पार्ट वन'),
    (r'\bu/s\b', 'अंडर सेक्शन'),
    (r'\br/w\b', 'रेड विद'),
    (r'\bvs\.?\b|\bv\.', 'वर्सेस'),
    (r'\bsc\b', 'सुप्रीम कोर्ट'),
    (r'\bhc\b', 'हाई कोर्ट'),
    (r'\bpil\b', 'पी आई एल'),
    (r'\bfir\b', 'एफ़ आई आर'),
    (r'\brti\b', 'आर टी आई'),
    (r'\bbnss\b', 'बी एन एस एस'),
    (r'\bbns\b', 'बी एन एस'),
    (r'\bbsa\b', 'बी एस ए'),
    (r'\bipc\b', 'आई पी सी'),
    (r'\bcrpc\b', 'सी आर पी सी'),
    (r'\bposh\b', 'पॉश'),
    (r'\bupsc\b', 'यू पी एस सी'),
    (r'\bclat\b', 'क्लैट'),
    (r'\bcji\b', 'सी जे आई'),
    (r'\bews\b', 'ई डब्ल्यू एस'),
    (r'\bobc\b', 'ओ बी सी'),
    (r'\bngo\b', 'एन जी ओ'),
    (r'\bnjac\b', 'एन जे ए सी'),
    (r'\bit\s+act\b', 'आई टी ऐक्ट'),
    (r'\bicc\b', 'आई सी सी'),
    (r'\bpucl\b', 'पी यू सी एल'),
    (r'\bscc\b', 'एस सी सी'),
    (r'\blgbtq\+?', 'एल जी बी टी क्यू'),
]

_WORD_MAP = {
    'article': 'आर्टिकल', 'articles': 'आर्टिकल्स', 'constitution': 'कॉन्स्टिट्यूशन',
    'constitutional': 'कॉन्स्टिट्यूशनल', 'fundamental': 'फ़ंडामेंटल', 'rights': 'राइट्स',
    'right': 'राइट', 'supreme': 'सुप्रीम', 'court': 'कोर्ट', 'high': 'हाई',
    'state': 'स्टेट', 'states': 'स्टेट्स', 'union': 'यूनियन', 'india': 'इंडिया',
    'indian': 'इंडियन', 'equality': 'इक्वालिटी', 'freedom': 'फ़्रीडम', 'liberty': 'लिबर्टी',
    'life': 'लाइफ़', 'privacy': 'प्राइवेसी', 'dignity': 'डिग्निटी', 'justice': 'जस्टिस',
    'law': 'लॉ', 'laws': 'लॉज़', 'legal': 'लीगल', 'act': 'ऐक्ट', 'section': 'सेक्शन',
    'sections': 'सेक्शन्स', 'police': 'पुलिस', 'arrest': 'अरेस्ट', 'bail': 'बेल',
    'jail': 'जेल', 'writ': 'रिट', 'writs': 'रिट्स', 'petition': 'पिटीशन',
    'bench': 'बेंच', 'judge': 'जज', 'judges': 'जजेस', 'judgment': 'जजमेंट',
    'verdict': 'वर्डीक्ट', 'property': 'प्रॉपर्टी', 'parliament': 'पार्लियामेंट',
    'amendment': 'अमेंडमेंट', 'citizen': 'सिटिज़न', 'citizens': 'सिटिज़न्स',
    'government': 'गवर्नमेंट', 'govt': 'गवर्नमेंट', 'democracy': 'डेमोक्रेसी',
    'speech': 'स्पीच', 'expression': 'एक्सप्रेशन', 'education': 'एजुकेशन',
    'religion': 'रिलीजन', 'religious': 'रिलीजियस', 'exploitation': 'एक्सप्लॉइटेशन',
    'remedies': 'रेमेडीज़', 'remedy': 'रेमेडी', 'magistrate': 'मजिस्ट्रेट',
    'warrant': 'वारंट', 'chapter': 'चैप्टर', 'part': 'पार्ट', 'power': 'पावर',
    'powers': 'पावर्स', 'rule': 'रूल', 'rules': 'रूल्स', 'order': 'ऑर्डर',
    'habeas': 'हेबियस', 'corpus': 'कॉर्पस', 'mandamus': 'मैंडमस',
    'prohibition': 'प्रोहिबिशन', 'certiorari': 'सर्शियोरारी', 'quo': 'क्वो',
    'warranto': 'वारंटो', 'reasonable': 'रीज़नेबल', 'restrictions': 'रिस्ट्रिक्शन्स',
    'basic': 'बेसिक', 'structure': 'स्ट्रक्चर', 'doctrine': 'डॉक्ट्रिन',
    'minority': 'माइनॉरिटी', 'minorities': 'माइनॉरिटीज़', 'secular': 'सेक्युलर',
    'secularism': 'सेक्युलरिज़्म', 'case': 'केस', 'cases': 'केसेज़',
    'one': 'वन', 'two': 'टू', 'three': 'थ्री', 'four': 'फ़ोर', 'five': 'फ़ाइव',
    'six': 'सिक्स', 'seven': 'सेवन', 'eight': 'एट', 'nine': 'नाइन', 'ten': 'टेन',
    'and': 'एंड', 'or': 'ऑर', 'of': 'ऑफ़', 'in': 'इन', 'to': 'टू', 'for': 'फ़ॉर',
    'with': 'विद', 'under': 'अंडर', 'by': 'बाय', 'the': 'द', 'on': 'ऑन', 'from': 'फ़्रॉम',
    'puttaswamy': 'पुट्टास्वामी', 'kesavananda': 'केशवानंद', 'bharati': 'भारती',
    'maneka': 'मेनका', 'gandhi': 'गांधी', 'vishaka': 'विशाखा', 'shayara': 'शायरा',
    'bano': 'बानो', 'ambedkar': 'आंबेडकर', 'navtej': 'नवतेज', 'johar': 'जौहर',
    'indira': 'इंदिरा', 'sawhney': 'साहनी', 'shreya': 'श्रेया', 'singhal': 'सिंघल',
    'jabalpur': 'जबलपुर', 'basu': 'बसु', 'lalita': 'ललिता', 'kumari': 'कुमारी',
    'ke': 'के', 'ki': 'की', 'ka': 'का', 'ko': 'को', 'se': 'से', 'ne': 'ने',
    'mein': 'में', 'par': 'पर', 'tak': 'तक', 'aur': 'और', 'ya': 'या',
    'hai': 'है', 'hain': 'हैं', 'nahi': 'नहीं', 'bhi': 'भी', 'sirf': 'सिर्फ़',
    'kya': 'क्या', 'kyun': 'क्यूँ', 'jab': 'जब', 'tab': 'तब', 'yeh': 'यह', 'woh': 'वह',
    'jo': 'जो', 'ek': 'एक', 'kar': 'कर', 'diya': 'दिया', 'liya': 'लिया',
    'hua': 'हुआ', 'hui': 'हुई', 'hue': 'हुए', 'banaya': 'बनाया', 'sarkar': 'सरकार',
    'kanoon': 'क़ानून', 'aap': 'आप', 'aapke': 'आपके', 'aapko': 'आपको', 'aapki': 'आपकी',
}

_LETTER_HI = {
    'a': 'ए', 'b': 'बी', 'c': 'सी', 'd': 'डी', 'e': 'ई', 'f': 'एफ़', 'g': 'जी',
    'h': 'एच', 'i': 'आई', 'j': 'जे', 'k': 'के', 'l': 'एल', 'm': 'एम', 'n': 'एन',
    'o': 'ओ', 'p': 'पी', 'q': 'क्यू', 'r': 'आर', 's': 'एस', 't': 'टी', 'u': 'यू',
    'v': 'वी', 'w': 'डब्ल्यू', 'x': 'एक्स', 'y': 'वाई', 'z': 'ज़ेड',
}


def num_to_hindi(n: int) -> str:
    """Convert non-negative integer into natural spoken Hindi words."""
    if n < 0:
        return 'माइनस ' + num_to_hindi(-n)
    if n < 100:
        return _HI_0_99[n]
    if n < 1000:
        h, r = divmod(n, 100)
        base = f'{_HI_0_99[h]} सौ'
        return f'{base} {_HI_0_99[r]}' if r else base
    if 1100 <= n <= 1999:
        c, r = divmod(n, 100)
        base = f'{_HI_0_99[c]} सौ'
        return f'{base} {_HI_0_99[r]}' if r else base
    if n < 100000:
        th, r = divmod(n, 1000)
        base = f'{num_to_hindi(th)} हज़ार'
        return f'{base} {num_to_hindi(r)}' if r else base
    return ' '.join(_HI_0_99[int(d)] for d in str(n))


def _ascii_token_to_hi(tok: str) -> str:
    low = tok.lower()
    if low in _WORD_MAP:
        return _WORD_MAP[low]
    if len(low) <= 4 and tok.isupper():
        return ' '.join(_LETTER_HI[c] for c in low if c in _LETTER_HI)
    rules = [
        ('tion', 'शन'), ('sion', 'ज़न'), ('ment', 'मेंट'), ('ness', 'नेस'), ('ight', 'ाइट'),
        ('ch', 'च'), ('sh', 'श'), ('th', 'थ'), ('ph', 'फ़'), ('kh', 'ख'), ('gh', 'घ'),
        ('ee', 'ई'), ('oo', 'ऊ'), ('ai', 'ऐ'), ('au', 'औ'), ('ou', 'आउ'),
    ]
    chars = {
        'a': 'अ', 'b': 'ब', 'c': 'क', 'd': 'ड', 'e': 'ए', 'f': 'फ़', 'g': 'ग', 'h': 'ह',
        'i': 'इ', 'j': 'ज', 'k': 'क', 'l': 'ल', 'm': 'म', 'n': 'न', 'o': 'ओ', 'p': 'प',
        'q': 'क', 'r': 'र', 's': 'स', 't': 'ट', 'u': 'उ', 'v': 'व', 'w': 'व', 'x': 'क्स',
        'y': 'य', 'z': 'ज़',
    }
    out, i = [], 0
    while i < len(low):
        matched = False
        for pat, rep in rules:
            if low.startswith(pat, i):
                out.append(rep)
                i += len(pat)
                matched = True
                break
        if not matched:
            out.append(chars.get(low[i], ''))
            i += 1
    return ''.join(out)


_ORDINAL_IRREG = {1: 'पहले', 2: 'दूसरे', 3: 'तीसरे', 4: 'चौथे', 5: 'पाँचवें', 6: 'छठे'}

_EDGE_REPLACEMENTS = [
    (r'\bpart\s+iii\b', 'Part 3'),
    (r'\bpart\s+iv\b', 'Part 4'),
    (r'\bpart\s+ii\b', 'Part 2'),
    (r'\bpart\s+i\b', 'Part 1'),
    (r'\barts?\.', 'Article'),
    (r'\bsecs?\.', 'Section'),
    (r'\bdr\.', 'Doctor'),
    (r'\bmr\.', 'Mister'),
    (r'\bmrs\.', 'Misses'),
    (r'\bcr\.?p\.?c\.?\b', 'C R P C'),
    (r'\bu/s\b', 'under section'),
    (r'\br/w\b', 'read with'),
    (r'\bvs\.?\b|\bv\.', 'versus'),
    (r'\bsc\b', 'Supreme Court'),
    (r'\bhc\b', 'High Court'),
    (r'\bpil\b', 'P I L'),
    (r'\bfir\b', 'F I R'),
    (r'\brti\b', 'R T I'),
    (r'\bbnss\b', 'B N S S'),
    (r'\bbns\b', 'B N S'),
    (r'\bbsa\b', 'B S A'),
    (r'\bipc\b', 'I P C'),
    (r'\bcji\b', 'C J I'),
    (r'\badm\b', 'A D M'),
    (r'\bpm\b', 'P M'),
    (r'\bcm\b', 'C M'),
    (r'\bmla\b', 'M L A'),
    (r'\bews\b', 'E W S'),
    (r'\bobc\b', 'O B C'),
    (r'\bngo\b', 'N G O'),
    (r'\bnjac\b', 'N J A C'),
    (r'\bicc\b', 'I C C'),
    (r'\bpucl\b', 'P U C L'),
    (r'\bscc\b', 'S C C'),
    (r'\blgbtq\+', 'L G B T Q plus'),
    (r'\blgbtq\b', 'L G B T Q'),
]


def _ordinal_hindi(n: int) -> str:
    return _ORDINAL_IRREG.get(n) or (num_to_hindi(n) + 'वें')


def _clean_punct(s: str, default_end: str = '.') -> str:
    s = re.sub(r'\s*([,;:])\s*[.।]+', r'\1', s)
    s = re.sub(r'([.?!।])\s*[,;:]+', r'\1', s)
    s = re.sub(r'\s+([,.?!।;:])', r'\1', s)
    s = re.sub(r'\s+', ' ', s).strip()
    if s and not re.search(r'[.?!।,;:\-]["\')]*$', s):
        s += default_end
    return s


def sanitize_edge_hindi(text: str) -> str:
    """Clean Hinglish/Hindi for Edge Neural TTS: preserves natural mixed English words, fixes ordinals & pauses."""
    s = str(text or '').strip().replace('।', '.')
    s = s.replace('—', ', ').replace('–', ', ').replace('…', ', ')
    s = s.replace('&', ' और ').replace('%', ' percent ').replace('+', ' plus ')
    s = re.sub(r'(\d+)\s*\(\s*([0-9]+)\s*\)\s*\(\s*([A-Za-z])\s*\)', r'\1 sub-clause \2 \3', s)
    s = re.sub(r'(\d+)\s*\(\s*([0-9]+)\s*\)', r'\1 sub-clause \2', s)
    s = re.sub(r'(\d+)\s*[-]\s*(\d+)', lambda m: f"{m.group(1)} {m.group(2)}" if int(m.group(1)) > 1800 else f"{m.group(1)} से {m.group(2)}", s)
    s = re.sub(r'(\d+)(st|nd|rd|th)\b', lambda m: _ordinal_hindi(int(m.group(1))), s, flags=re.IGNORECASE)
    for pat, rep in _EDGE_REPLACEMENTS:
        s = re.sub(pat, rep, s, flags=re.IGNORECASE)
    return _clean_punct(s, '.')


def sanitize_hindi_speak(text: str) -> str:
    """Normalize numbers, symbols, abbreviations, and stray ASCII into clean spoken Devanagari (Kokoro fallback)."""
    s = str(text or '').strip().replace('।', '.')
    s = s.replace('—', ', ').replace('–', ', ').replace('…', ', ')
    s = s.replace('&', ' और ').replace('%', ' परसेंट ').replace('+', ' प्लस ')
    s = re.sub(r'(\d+)\s*[-–:]\s*(\d+)', r'\1 \2', s)
    s = re.sub(r'(\d+)\s*\(\s*([0-9]+)\s*\)\s*\(\s*([A-Za-z])\s*\)',
               lambda m: f"{num_to_hindi(int(m.group(1)))} {num_to_hindi(int(m.group(2)))} {_LETTER_HI.get(m.group(3).lower(), '')}", s)
    s = re.sub(r'(\d+)\s*\(\s*([0-9]+)\s*\)',
               lambda m: f"{num_to_hindi(int(m.group(1)))} {num_to_hindi(int(m.group(2)))}", s)
    s = re.sub(r'[()\[\]]', ' ', s)
    for pat, rep in _ABBREV_MAP:
        s = re.sub(pat, rep, s, flags=re.IGNORECASE)
    s = re.sub(r'(\d+)(st|nd|rd|th)\b', lambda m: _ordinal_hindi(int(m.group(1))), s, flags=re.IGNORECASE)
    s = re.sub(r'(\d+)([A-Za-z])\b', lambda m: f"{num_to_hindi(int(m.group(1)))} {_LETTER_HI.get(m.group(2).lower(), '')}", s)
    s = re.sub(r'\d+', lambda m: num_to_hindi(int(m.group(0))), s)
    s = re.sub(r'[A-Za-z]+', lambda m: _ascii_token_to_hi(m.group(0)), s)
    return _clean_punct(s, '.')


def ensure_models():
    KDIR.mkdir(parents=True, exist_ok=True)
    for name, url in FILES.items():
        p = KDIR / name
        if p.exists() and p.stat().st_size > 1_000_000:
            continue
        last_err = None
        for attempt in range(1, 4):
            tmp = p.with_suffix('.part')
            try:
                print(f'downloading {name} (attempt {attempt}/3)...', flush=True)
                req = urllib.request.Request(url, headers={'User-Agent': 'LexIndiaCloud/1.0'})
                with urllib.request.urlopen(req, timeout=90) as resp, open(tmp, 'wb') as out_f:
                    while True:
                        chunk = resp.read(1024 * 1024)
                        if not chunk:
                            break
                        out_f.write(chunk)
                tmp.rename(p)
                last_err = None
                break
            except Exception as exc:
                last_err = exc
                if tmp.exists():
                    try:
                        tmp.unlink()
                    except OSError:
                        pass
                if attempt < 3:
                    time.sleep(3 * attempt)
        if last_err is not None:
            raise last_err


def trim(x, thr=0.008):
    """Cut leading/trailing silence smoothly without clipping soft syllable decays."""
    idx = np.where(np.abs(x) > thr)[0]
    if not len(idx):
        return x, 0.0
    a = max(0, idx[0] - int(0.012 * SR))
    b = min(len(x), idx[-1] + int(0.028 * SR))
    seg = x[a:b].copy()
    fi, fo = min(len(seg) // 4, int(0.008 * SR)), min(len(seg) // 4, int(0.012 * SR))
    if fi > 1:
        seg[:fi] *= np.linspace(0.0, 1.0, fi)
    if fo > 1:
        seg[-fo:] *= np.linspace(1.0, 0.0, fo)
    return seg, a / SR


def _remap_time(t_orig: float, excised):
    shift = 0.0
    for ca, cb in excised:
        if t_orig >= cb:
            shift += (cb - ca)
        elif t_orig > ca:
            return max(0.0, ca - shift)
        else:
            break
    return max(0.0, t_orig - shift)


def clamp_internal_pauses(x, wb=None, max_pause=0.20, keep=0.13):
    """Shorten unnatural TTS internal gaps (> max_pause) down to keep seconds and keep WordBoundary aligned."""
    hop = int(0.01 * SR)
    n = len(x) // hop
    if n < 4:
        return x, wb or []
    rms = np.sqrt(np.mean(x[:n * hop].reshape(n, hop) ** 2, axis=1))
    quiet = rms < 0.012 * (np.abs(x).max() + 1e-9)
    runs, st = [], None
    for i, q in enumerate(quiet):
        if q and st is None:
            st = i
        if (not q or i == n - 1) and st is not None:
            if (i - st) * 0.01 > max_pause:
                runs.append((st * hop, i * hop))
            st = None
    if not runs:
        return x, wb or []
    keep_half = int((keep / 2) * SR)
    fade = int(0.012 * SR)
    chunks, pos, excised = [], 0, []
    buf = x.copy()
    for a, b in runs:
        if b - a <= 2 * keep_half:
            continue
        left = min(len(buf), a + keep_half)
        right = max(left, b - keep_half)
        seg = buf[pos:left].copy()
        if len(seg) > fade:
            seg[-fade:] *= np.linspace(1.0, 0.0, fade)
        chunks.append(seg)
        if right + fade <= len(buf):
            buf[right:right + fade] *= np.linspace(0.0, 1.0, fade)
        excised.append((left / SR, right / SR))
        pos = right
    chunks.append(buf[pos:])
    out_x = np.concatenate(chunks)
    if not wb:
        return out_x, []
    out_wb = [(_remap_time(s, excised), _remap_time(e, excised), w) for s, e, w in wb]
    return out_x, out_wb


def silences(x, thr=0.012, min_len=0.06):
    """Pauses inside speech: [(start_s, end_s)] where 10 ms RMS stays under thr for >= min_len."""
    hop = int(0.01 * SR)
    n = len(x) // hop
    if n < 2:
        return []
    rms = np.sqrt(np.mean(x[:n * hop].reshape(n, hop) ** 2, axis=1))
    quiet = rms < thr * (np.abs(x).max() + 1e-9)
    out, st = [], None
    for f, q in enumerate(quiet):
        if q and st is None:
            st = f
        if (not q or f == n - 1) and st is not None:
            if (f - st) * 0.01 >= min_len:
                out.append((st * 0.01, f * 0.01))
            st = None
    return out


async def _edge_synth_one(text, edge_voice, rate):
    import edge_tts
    audio_bytes = bytearray()
    word_bounds = []
    comm = edge_tts.Communicate(text, edge_voice, rate=rate, boundary='WordBoundary')
    async for chunk in comm.stream():
        ctype = chunk.get('type')
        if ctype == 'audio':
            audio_bytes.extend(chunk['data'])
        elif ctype == 'WordBoundary':
            off_s = chunk.get('offset', 0) / 1e7
            dur_s = chunk.get('duration', 0) / 1e7
            word_bounds.append((off_s, off_s + dur_s, chunk.get('text', '')))
    if not audio_bytes:
        raise RuntimeError('edge-tts returned empty audio')
    return bytes(audio_bytes), word_bounds


def _decode_mp3_to_24k(mp3_bytes):
    with tempfile.NamedTemporaryFile(suffix='.mp3', delete=False) as tf:
        tf.write(mp3_bytes)
        tmp_path = tf.name
    try:
        raw = subprocess.run(
            ['ffmpeg', '-v', 'error', '-y', '-i', tmp_path, '-f', 's16le', '-ac', '1', '-ar', str(SR), '-'],
            capture_output=True, check=True,
        ).stdout
    finally:
        try:
            os.remove(tmp_path)
        except OSError:
            pass
    return np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0


def edge_say(text, edge_voice, rate):
    """Synthesize a sentence via Edge Neural TTS with timeout & retries, returning (audio, word_bounds)."""
    last_err = None
    for attempt in range(4):
        try:
            mp3_bytes, wb = asyncio.run(asyncio.wait_for(_edge_synth_one(text, edge_voice, rate), timeout=45))
            raw_audio = _decode_mp3_to_24k(mp3_bytes)
            audio, lead_cut = trim(raw_audio)
            shifted_wb = [(max(0.0, s - lead_cut), max(0.0, e - lead_cut), w) for s, e, w in wb]
            audio, shifted_wb = clamp_internal_pauses(audio, shifted_wb, max_pause=0.20, keep=0.13)
            return audio, shifted_wb
        except Exception as exc:
            last_err = exc
            if attempt < 3:
                time.sleep(1.5 * (attempt + 1))
    raise last_err


def find_group_cuts(x, sub_texts, word_bounds=None, kokoro_say=None):
    """Find cut intervals [(start_s, end_s)] between sub-lines inside a multi-line sentence."""
    n_sec = len(x) / SR
    pauses = silences(x)
    cuts = [0.0]

    sub_word_counts = [max(1, len(t.split())) for t in sub_texts]
    if word_bounds and len(word_bounds) >= sum(sub_word_counts) and len(word_bounds) <= sum(sub_word_counts) + len(sub_texts):
        cum = 0
        for wc in sub_word_counts[:-1]:
            cum += wc
            idx = min(len(word_bounds) - 1, cum - 1)
            nxt = min(len(word_bounds) - 1, idx + 1)
            est = 0.5 * (word_bounds[idx][1] + word_bounds[nxt][0])
            near = [p for p in pauses if abs((p[0] + p[1]) / 2 - est) < 0.35]
            cuts.append(min(near, key=lambda p: abs((p[0] + p[1]) / 2 - est)) if near else (est, est))
        return cuts

    if kokoro_say is not None:
        lens = np.array([len(kokoro_say(t)) for t in sub_texts], dtype=float)
    else:
        lens = np.array([max(1, len(re.sub(r'\s+', '', t))) for t in sub_texts], dtype=float)
    for c in np.cumsum(lens)[:-1] / lens.sum() * n_sec:
        near = [p for p in pauses if abs((p[0] + p[1]) / 2 - c) < 0.4]
        cuts.append(min(near, key=lambda p: abs((p[0] + p[1]) / 2 - c)) if near else (c, c))
    return cuts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('project', nargs='?')
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--download', action='store_true')
    ap.add_argument('--voice')
    ap.add_argument('--speed', type=float)
    ap.add_argument('--engine', choices=['auto', 'edge', 'kokoro'], default=os.environ.get('TTS_ENGINE', 'auto'))
    a = ap.parse_args()
    if a.list:
        for k, v in GOOD.items():
            print(f'{k:20s} {v}')
        return
    if a.download:
        ensure_models()
        return
    if not a.project:
        ap.error('project folder missing')

    P = Path(a.project)
    S = json.loads((P / 'script.json').read_text(encoding='utf-8'))
    voice = a.voice or S.get('voice', 'hi-IN-SwaraNeural')
    speed = float(a.speed or S.get('speed', 1.15))
    engine = S.get('tts_engine', a.engine)

    edge_voice = voice if 'Neural' in voice else EDGE_MAP.get(voice, 'hi-IN-SwaraNeural')
    pct = max(-35, min(35, round((speed - 1.0) * 100)))
    rate = f'{pct:+d}%'

    kokoro_inst = None
    k_voice = KOKORO_MAP.get(voice, voice if voice in EDGE_MAP else 'hm_omega')
    lang = S.get('lang') or ('hi' if (k_voice.startswith('h') or edge_voice.startswith('hi-')) else 'en-gb' if k_voice.startswith('b') else 'en-us')

    def init_kokoro():
        nonlocal kokoro_inst
        if kokoro_inst is None:
            ensure_models()
            from kokoro_onnx import Kokoro
            kokoro_inst = Kokoro(str(KDIR / 'kokoro-v1.0.onnx'), str(KDIR / 'voices-v1.0.bin'))
        return kokoro_inst

    def kokoro_say(text):
        k = init_kokoro()
        clean = sanitize_hindi_speak(text) if lang == 'hi' else text
        return trim(np.asarray(k.create(clean, voice=k_voice, speed=speed, lang=lang)[0], dtype=np.float64))[0]

    use_edge = engine in ('auto', 'edge')
    if use_edge:
        try:
            import edge_tts  # noqa: F401
        except ImportError:
            if engine == 'edge':
                raise
            print('[voice] edge-tts not installed; using sanitized Kokoro fallback.', flush=True)
            use_edge = False

    def speak_of(ln):
        raw_txt = ln.get('speak') or ln['text']
        if lang != 'hi':
            return raw_txt
        return sanitize_edge_hindi(raw_txt) if use_edge else sanitize_hindi_speak(raw_txt)

    groups, cur = [], []
    for i, ln in enumerate(S['lines']):
        cur.append(i)
        if (re.search(r'[.?!।]["\')]*$', str(ln.get('speak') or ln['text']).strip())
                or re.search(r'[.?!।]["\')]*$', ln['text'].strip())
                or ln.get('break') or i == len(S['lines']) - 1):
            groups.append(cur)
            cur = []

    out = [np.zeros(int(S.get('lead', 0.18) * SR))]
    t = len(out[0]) / SR
    lines = [None] * len(S['lines'])
    active_engine = 'edge-tts' if use_edge else 'kokoro'

    for gi, g in enumerate(groups):
        sub_texts = [speak_of(S['lines'][i]) for i in g]
        full_text = ' '.join(sub_texts)
        wb = None
        if use_edge:
            try:
                x, wb = edge_say(full_text, edge_voice, rate)
            except Exception as exc:
                if engine == 'edge' or gi > 0:
                    if engine == 'edge':
                        raise
                    print(f'[voice] edge-tts failed mid-run ({exc}); switching remaining to Kokoro.', flush=True)
                else:
                    print(f'[voice] edge-tts unavailable ({exc}); falling back to sanitized Kokoro ({k_voice}).', flush=True)
                use_edge = False
                active_engine = 'kokoro'
                sub_texts = [speak_of(S['lines'][i]) for i in g]
                x = kokoro_say(' '.join(sub_texts))
        else:
            x = kokoro_say(full_text)

        cuts = find_group_cuts(x, sub_texts, word_bounds=wb, kokoro_say=(None if use_edge else kokoro_say)) if len(g) > 1 else [0.0]
        n = len(x) / SR
        for j, i in enumerate(g):
            a_s = 0.0 if j == 0 else cuts[j][1]
            b_s = n if j == len(g) - 1 else cuts[j + 1][0]
            rec = {'i': i, 'text': S['lines'][i]['text'], 'start': round(t + a_s, 3), 'end': round(t + b_s, 3)}
            if S['lines'][i].get('speak'):
                rec['speak'] = S['lines'][i]['speak']
            lines[i] = rec
            print(f'{i:2d} {lines[i]["start"]:6.2f}-{lines[i]["end"]:6.2f}  {S["lines"][i]["text"]}', flush=True)

        last_ln = S['lines'][g[-1]]
        last_txt = str(last_ln.get('speak') or last_ln['text']).strip()
        ends_sentence = bool(re.search(r'[.?!।]["\')]*$', last_txt))
        default_gap = float(S.get('gap', 0.21))
        raw_gap = float(last_ln.get('gap', default_gap))
        gap_sec = max(0.16 if ends_sentence else 0.11, min(0.35, raw_gap))
        gap = np.zeros(int(gap_sec * SR))
        out += [x, gap]
        t += (len(x) + len(gap)) / SR

    outro = np.zeros(int(float(S.get('outro', 0.52)) * SR))
    out.append(outro)
    y = np.concatenate(out)
    y = y / (np.abs(y).max() + 1e-9) * 0.9
    (P / 'data').mkdir(exist_ok=True)
    wavfile.write(P / 'data/narration.wav', SR, (y * 32767).astype(np.int16))
    dur = len(y) / SR
    used_voice = edge_voice if active_engine == 'edge-tts' else k_voice
    (P / 'data/lines.json').write_text(
        json.dumps({'duration': round(dur, 3), 'engine': active_engine, 'voice': used_voice, 'speed': speed, 'lines': lines}, indent=1, ensure_ascii=False),
        encoding='utf-8',
    )
    print(f'data/narration.wav ({dur:.2f} s, {active_engine}:{used_voice} x{speed}) + data/lines.json. Next: words.py')


if __name__ == '__main__':
    main()
