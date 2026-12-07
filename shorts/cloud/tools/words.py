"""Word timings with local Whisper (faster-whisper small.en, MIT) -> data/words.json [{w, line, s, e}].

  scripts/py scripts/words.py <project>                       after voice.py (uses data/narration.wav + data/lines.json)
  scripts/py scripts/words.py <project> --audio my_vo.m4a      YOUR OWN recording: becomes data/narration.wav, and the
                                                               line times (data/lines.json) are rebuilt from what you said

The words keep the SCRIPT's spelling with the times Whisper heard. Words Whisper heard differently ("7" vs "seven")
or missed share the time between their matched neighbours, by length. Also writes data/words.txt to eyeball.

No Whisper (not installed, or its model can't download)? After voice.py the line times are exact anyway, so each
line's words are spread inside it by length, with pauses at commas and full stops (within ~0.1-0.2 s of the speech).
"""
import argparse, json, re, subprocess
from difflib import SequenceMatcher
from pathlib import Path

norm = lambda w: re.sub(r"[^a-z0-9'\u0900-\u097f]+", '', w.lower())


def acoustic_line_fallback(P, S):
    """For non-English TTS (e.g. Hindi/Hinglish Kokoro) align words to active audio energy and pauses inside each line window."""
    import numpy as np
    from scipy.io import wavfile
    L = json.loads((P / 'data/lines.json').read_text(encoding='utf-8'))['lines']
    sr, raw = wavfile.read(P / 'data/narration.wav')
    wav = raw.astype(np.float64) / (32768.0 if raw.dtype == np.int16 else 1.0)
    if wav.ndim > 1: wav = wav.mean(1)
    hop = max(1, int(0.005 * sr))
    words = []
    for i, ln in enumerate(S['lines']):
        toks = [w for w in ln['text'].split() if norm(w)]
        stoks = [w for w in ln.get('speak', '').split() if norm(w)]
        use_speak = len(stoks) == len(toks)
        lo, hi = float(L[i]['start']), float(L[i]['end'])
        seg = np.abs(wav[int(lo * sr):int(hi * sr)])
        act_lo, act_hi = lo, hi
        if len(seg) > hop * 4:
            n = len(seg) // hop
            rms = np.sqrt(np.mean(seg[:n * hop].reshape(n, hop) ** 2, axis=1))
            active = np.where(rms > 0.06 * (rms.max() + 1e-9))[0]
            if len(active):
                act_lo = max(lo, lo + active[0] * (hop / sr) - 0.01)
                act_hi = min(hi, lo + (active[-1] + 1) * (hop / sr) + 0.01)
        if act_hi <= act_lo: act_lo, act_hi = lo, hi
        wts = []
        for k, w in enumerate(toks):
            sw = stoks[k] if use_speak else w
            if not use_speak and re.search(r'\d', w):
                digits = len(re.sub(r'\D', '', w))
                letters = len(re.sub(r'[^a-zA-Z\u0900-\u097f]', '', w))
                base = (13.0 if digits >= 4 else 7.0 if digits == 2 else digits * 4.0) + letters
            else:
                base = len(norm(sw))
            pause_wt = 2.6 if w.endswith(',') else 4.2 if re.search(r'[.?!]$', w) and k < len(toks) - 1 else 0.0
            wts.append(max(2.0, base) + 2.4 + pause_wt)
        tot = sum(wts); c = act_lo
        for w, wt in zip(toks, wts):
            d = (act_hi - act_lo) * wt / tot
            speak_frac = (wt - (2.6 if w.endswith(',') else 4.2 if re.search(r'[.?!]$', w) else 0.0)) / wt
            words.append({'w': w, 'line': i, 's': round(c, 3), 'e': round(c + d * max(0.45, speak_frac * 0.92), 3)})
            c += d
    (P / 'data/words.json').write_text(json.dumps(words, indent=1, ensure_ascii=False), encoding='utf-8')
    (P / 'data/words.txt').write_text('\n'.join(f"{w['s']:7.2f} {w['e']:7.2f}  L{w['line']:<2d} {w['w']}" for w in words), encoding='utf-8')
    print(f'data/words.json: {len(words)} words (acoustic energy aligned inside exact Kokoro line times)')


def align(script_words, heard, t0, t1):
    """script_words: [str]; heard: [(word, s, e)] → [(s, e)] per script word, inside [t0, t1]"""
    a = [norm(w) for w in script_words]; b = [norm(h[0]) for h in heard]
    times = [None] * len(a)
    for blk in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(blk.size): times[blk.a + k] = (heard[blk.b + k][1], heard[blk.b + k][2])
    # fill gaps between matched neighbours, split by word length
    i = 0
    while i < len(a):
        if times[i] is not None: i += 1; continue
        j = i
        while j < len(a) and times[j] is None: j += 1
        lo = times[i - 1][1] if i > 0 else t0; hi = times[j][0] if j < len(a) else t1
        if hi <= lo: hi = lo + 0.05 * (j - i)
        L = [max(1, len(a[k])) for k in range(i, j)]; tot = sum(L); c = lo
        for k, l in zip(range(i, j), L): d = (hi - lo) * l / tot; times[k] = (c, c + d * 0.9); c += d
        i = j
    return times


def inline_fallback(P, S):
    L = json.loads((P / 'data/lines.json').read_text(encoding='utf-8'))['lines']; words = []
    for i, ln in enumerate(S['lines']):
        toks = [w for w in ln['text'].split() if norm(w)]
        wts = [len(norm(w)) + 2.5 + (2.5 if w.endswith(',') else 4.5 if re.search(r'[.?!]$', w) and k < len(toks) - 1 else 0) for k, w in enumerate(toks)]
        lo, hi = L[i]['start'], L[i]['end']; c = lo; tot = sum(wts)
        for w, wt in zip(toks, wts):
            d = (hi - lo) * wt / tot; speak = d - (hi - lo) * (wt - len(norm(w)) - 2.5) / tot
            words.append({'w': w, 'line': i, 's': round(c, 3), 'e': round(c + speak * 0.92, 3)}); c += d
    (P / 'data/words.json').write_text(json.dumps(words, indent=1, ensure_ascii=False), encoding='utf-8')
    (P / 'data/words.txt').write_text('\n'.join(f"{w['s']:7.2f} {w['e']:7.2f}  L{w['line']:<2d} {w['w']}" for w in words), encoding='utf-8')
    print(f'data/words.json: {len(words)} words (spread inside the voice line times)')


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('project'); ap.add_argument('--audio'); a = ap.parse_args()
    P = Path(a.project); S = json.loads((P / 'script.json').read_text(encoding='utf-8'))
    voice = S.get('voice', 'am_michael')
    non_en = (not a.audio) and (voice.startswith(('h', 'e', 'f', 'i', 'j', 'p', 'z')) or any(ln.get('speak') for ln in S['lines']) or str(S.get('lang', '')).startswith('hi'))
    if non_en and (P / 'data/lines.json').exists() and (P / 'data/narration.wav').exists():
        return acoustic_line_fallback(P, S)
    try:
        from faster_whisper import WhisperModel
        model = WhisperModel('small.en', device='cpu', compute_type='int8')
    except Exception as e:
        if a.audio or not (P / 'data/lines.json').exists():
            raise SystemExit(f'Whisper is needed for your own recording and could not load: {e}')
        print(f'Whisper unavailable ({type(e).__name__}); spreading words inside the exact line times instead')
        return inline_fallback(P, S)
    if a.audio:
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', a.audio, '-ac', '1', '-ar', '24000', str(P / 'data/narration.wav')], check=True)
    try:   # decode with ffmpeg ourselves (avoids PyAV version problems), 16 kHz mono float32
        import numpy as np
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(P / 'data/narration.wav'), '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], capture_output=True, check=True).stdout
        segs, _ = model.transcribe(np.frombuffer(raw, dtype=np.float32), word_timestamps=True, vad_filter=False)
        heard = [(w.word.strip(), w.start + 0.04, w.end) for s in segs for w in s.words]   # Whisper starts run a little early
    except Exception as e:
        if a.audio or not (P / 'data/lines.json').exists():
            raise SystemExit(f'Whisper could not transcribe the recording: {e}')
        print(f'Whisper failed ({type(e).__name__}: {e}); spreading words inside the exact line times instead')
        return inline_fallback(P, S)
    toks = [(w, i) for i, ln in enumerate(S['lines']) for w in ln['text'].split() if norm(w)]
    dur_audio = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(P / 'data/narration.wav')], capture_output=True, text=True).stdout)
    times = align([w for w, _ in toks], heard, 0.0, dur_audio)
    words = [{'w': w, 'line': i, 's': round(s, 3), 'e': round(e, 3)} for (w, i), (s, e) in zip(toks, times)]
    if a.audio or not (P / 'data/lines.json').exists():
        lines = []
        for i, ln in enumerate(S['lines']):
            ws = [w for w in words if w['line'] == i]; lines.append({'i': i, 'text': ln['text'], 'start': ws[0]['s'], 'end': ws[-1]['e']})
        (P / 'data/lines.json').write_text(json.dumps({'duration': round(dur_audio, 3), 'lines': lines}, indent=1, ensure_ascii=False), encoding='utf-8')
    else:   # keep every word inside its line's exact TTS window
        L = json.loads((P / 'data/lines.json').read_text(encoding='utf-8'))['lines']
        for w in words: lo, hi = L[w['line']]['start'], L[w['line']]['end']; w['s'] = round(min(max(w['s'], lo), hi), 3); w['e'] = round(min(max(w['e'], w['s']), hi), 3)
    (P / 'data/words.json').write_text(json.dumps(words, indent=1, ensure_ascii=False), encoding='utf-8')
    (P / 'data/words.txt').write_text('\n'.join(f"{w['s']:7.2f} {w['e']:7.2f}  L{w['line']:<2d} {w['w']}" for w in words), encoding='utf-8')
    print(f'data/words.json: {len(words)} words (Whisper heard {len(heard)})')


if __name__ == '__main__':
    main()
