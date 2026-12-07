"""Broadcast Constitutional Soundtrack: studio EQ + compressed voice + cinematic documentary pulse & cues."""
import json, subprocess, sys
from pathlib import Path
import numpy as np
from scipy import signal
from scipy.io import wavfile

P = Path(sys.argv[1] if len(sys.argv) > 1 else '.')
SR = 48000
rng = np.random.default_rng(21)
cj = json.loads((P / 'data/cues.json').read_text(encoding='utf-8'))
script = json.loads((P / 'script.json').read_text(encoding='utf-8'))
DUR = float(cj['duration'])
N = int(DUR * SR) + SR // 10

def lp(x, f, o=2): b, a = signal.butter(o, min(f, SR / 2 - 100) / (SR / 2), 'low'); return signal.lfilter(b, a, x)
def hp(x, f, o=2): b, a = signal.butter(o, f / (SR / 2), 'high'); return signal.lfilter(b, a, x)
def bp(x, f0, f1, o=2): b, a = signal.butter(o, [f0 / (SR / 2), f1 / (SR / 2)], 'band'); return signal.lfilter(b, a, x)
def db(x): return 10 ** (x / 20)
def tt(d): return np.arange(int(d * SR)) / SR
def env(n, a=0.005, r=None):
    e = np.ones(n); na = max(1, int(a * SR)); e[:na] = np.linspace(0, 1, na)
    rest = n - na; e[na:] = np.exp(-np.linspace(0, r or 5, rest)) if rest > 0 else 1; return e
def sweep(f0, f1, d):
    t = tt(d); f = f0 * (f1 / f0) ** (t / d)
    return np.sin(2 * np.pi * np.cumsum(f) / SR)
def noise(d): return rng.standard_normal(int(d * SR))

def whoosh(d=0.35, **_):
    n = noise(d); lo, hi = lp(n, 480), bp(n, 700, 3200)
    k = np.sin(np.pi * np.linspace(0, 1, len(n)))
    x = (lo * (1 - k) + hi * k) * k ** 1.3
    return x / (np.abs(x).max() + 1e-9) * 0.55

def pop(**_):
    x = sweep(580, 250, 0.10) * env(int(0.10 * SR), 0.002, 6)
    return lp(x, 3200) * 0.70

def thud(**_):
    d = 0.36; t = tt(d)
    x = np.sin(2 * np.pi * (62 + 44 * np.exp(-t * 26)) * t) * env(len(t), 0.002, 6.5)
    return x * 0.90 + lp(noise(d), 240) * env(len(t), 0.001, 11) * 0.32

def stampit(**_):
    t = tt(0.20)
    x = np.sin(2 * np.pi * 88 * t) * env(len(t), 0.001, 9.5) + bp(noise(0.20), 1100, 4400) * env(len(t), 0.001, 13) * 0.55
    return np.tanh(x * 1.4) * 0.85

def ding(**_):
    t = tt(1.2)
    x = lp(sum(np.sin(2 * np.pi * f * t) * g for f, g in [(880, 1), (1318, 0.45), (1760, 0.18)]) * env(len(t), 0.003, 4.5), 4200) * 0.48
    th = thud() * 0.28
    x[:len(th)] += th
    return x

def sparkle(d=1.0, **_):
    notes = [523.3, 659.3, 784.0, 1046.5]
    x = np.zeros(int(d * SR) + SR // 2)
    for k, f in enumerate(notes):
        st = int(k * d / len(notes) * SR); n = int(0.45 * SR); t = tt(0.45)
        x[st:st + n] += (np.sin(2 * np.pi * f * t) + 0.28 * np.sin(2 * np.pi * 2 * f * t)) * env(n, 0.005, 5) * 0.26
    return lp(x, 4200)

FX = dict(whoosh=whoosh, pop=pop, thud=thud, stamp=stampit, ding=ding, sparkle=sparkle)
LEVEL = dict(whoosh=-18, pop=-16, thud=-12, stamp=-12, ding=-15, sparkle=-16)

def master_voice(v):
    """Apply zero-phase studio EQ (75 Hz HPF + gentle warmth & presence) without phase comb-filtering."""
    sos_hp = signal.butter(2, 75 / (SR / 2), 'high', output='sos')
    mono = signal.sosfiltfilt(sos_hp, v.mean(1))
    sos_warm = signal.butter(1, [115 / (SR / 2), 250 / (SR / 2)], 'band', output='sos')
    sos_pres = signal.butter(1, [2600 / (SR / 2), 5200 / (SR / 2)], 'band', output='sos')
    eq = mono + 0.14 * signal.sosfiltfilt(sos_warm, mono) + 0.14 * signal.sosfiltfilt(sos_pres, mono)
    # Slow, transparent RMS leveling so dynamics stay human with zero distortion
    win = int(0.10 * SR)
    sq = np.convolve(eq ** 2, np.ones(win) / win, mode='same')
    env_rms = np.sqrt(np.maximum(sq, 1e-12))
    thr = np.percentile(env_rms[env_rms > 1e-4], 70) if np.any(env_rms > 1e-4) else 0.05
    gain = np.where(env_rms > thr, (thr / env_rms) ** 0.25, 1.0)
    eq = eq * gain
    out = np.stack([eq, eq], 1)
    rms = np.sqrt(np.mean(out ** 2) + 1e-12)
    return out * (db(-16.0) / rms)

def documentary_bed():
    # Engaging 96 BPM investigative documentary pulse: sub-bass + rich analog pad + soft rhythmic tick & pluck
    bpm = 96; beat = 60 / bpm; bar = beat * 4
    chords = [
        [146.8, 220.0, 293.7, 349.2],  # Dm
        [174.6, 220.0, 261.6, 349.2],  # F
        [130.8, 196.0, 261.6, 329.6],  # C
        [116.5, 174.6, 233.1, 293.7],  # Bb
    ]
    x = np.zeros(N)
    nb = int(np.ceil(DUR / bar)) + 1
    for b in range(nb):
        ch = chords[b % 4]; st = int(b * bar * SR); n = int(bar * SR)
        if st >= N: break
        t = tt(bar)
        e = np.minimum(1, t / 0.35) * np.minimum(1, (bar - t) / 0.35)
        sub = np.sin(2 * np.pi * (ch[0] / 2) * t) * 0.55 * e
        pad = sum((np.sin(2 * np.pi * f * t) + 0.25 * np.sin(4 * np.pi * f * t)) * (0.36 if idx == 0 else 0.18) for idx, f in enumerate(ch)) * e * 0.12
        take = min(n, N - st)
        x[st:st + take] += (sub + pad)[:take]

        # Subtle investigative eighth-note pulse + warm marimba plucks
        for step in range(8):
            ps = st + int(step * (beat / 2) * SR)
            if ps >= N: break
            if step % 2 == 0:
                pn = int(0.42 * SR)
                if ps + pn < N:
                    pt = tt(0.42); f = ch[(step // 2) % 4] * (2 if step in (2, 6) else 1)
                    pl = (np.sin(2 * np.pi * f * pt) + 0.3 * np.sin(4 * np.pi * f * pt)) * env(pn, 0.003, 6.5) * 0.11
                    x[ps:ps + pn] += pl
            # Soft muted shaker/tick for forward drive
            tn = int(0.045 * SR)
            if ps + tn < N:
                tk = bp(noise(0.045), 1600, 3400) * env(tn, 0.001, 16) * (0.045 if step % 2 == 0 else 0.022)
                x[ps:ps + tn] += tk
    x = lp(x, 3000)
    fade = np.ones(N); fi = int(0.6 * SR); fo = int(1.6 * SR)
    fade[:fi] = np.linspace(0, 1, fi); fade[-fo:] = np.linspace(1, 0, fo)
    return x / (np.abs(x).max() + 1e-9) * fade

def load_audio(f):
    out = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(f), '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'], capture_output=True, check=True).stdout
    return np.frombuffer(out, dtype=np.float32).reshape(-1, 2).astype(np.float64)

mix = np.zeros((N, 2))
vf = P / 'data/narration.wav'
voice = None
if vf.exists():
    v = load_audio(vf)[:N]; raw_v = np.zeros((N, 2)); raw_v[:len(v)] = v
    voice = master_voice(raw_v)
    mix += voice

mus = script.get('music', 'bed')
if mus and mus != 'none':
    m = documentary_bed()
    m = np.stack([m, m], 1) * db(-27 if voice is not None else -19)
    if voice is not None:
        lev = np.abs(voice.mean(1))
        lev = signal.lfilter([1 - 0.9992], [1, -0.9992], lev)
        lev /= lev.max() + 1e-9
        m *= (1 - 0.56 * np.clip(lev * 3.0, 0, 1))[:, None]
    mix += m

for c in cj['cues']:
    fn = FX.get(c['type'])
    if not fn: continue
    x = fn(**({'d': c['dur']} if c.get('dur') else {}))
    x = lp(x, 4800) * db(LEVEL[c['type']]) * c.get('gain', 1.0) / (np.abs(x).max() + 1e-9) * 0.88
    i = int(c['t'] * SR); n = min(len(x), N - i)
    if n > 0 and i >= 0:
        pan = c.get('pan', 0.0)
        mix[i:i + n, 0] += x[:n] * (1 - max(0, pan))
        mix[i:i + n, 1] += x[:n] * (1 + min(0, pan))

# Preserve clean vocal transients without full-waveform tanh distortion
peak = np.abs(mix).max() + 1e-9
limit = db(-0.8)
if peak > limit:
    mix *= limit / peak
wavfile.write(P / 'data/mix.wav', SR, (mix * 32767).astype(np.int16))
print(f"data/mix.wav: {DUR:.2f} s · cues: {len(cj['cues'])}")
