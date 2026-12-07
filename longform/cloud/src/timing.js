// Timing clock from voice.py (data/lines.json) + words.py (data/words.json).
export const T = { dur: 0, lines: [], words: [] };
const norm = (w) => String(w).toLowerCase().replace(/[^a-z0-9'\u0900-\u097f]+/g, '');

export async function loadTiming() {
  const get = async (f) => {
    const r = await fetch(f, { cache: 'no-store' });
    if (!r.ok) throw new Error(`missing ${f}`);
    return r.json();
  };
  const lines = await get('data/lines.json');
  const words = await get('data/words.json');
  T.lines = lines.lines;
  T.words = words;
  T.dur = lines.duration;
  return T;
}

export const L = (i) => {
  const l = T.lines[i];
  if (!l) throw new Error(`no line ${i}`);
  return l.start;
};

export const Le = (i) => {
  const l = T.lines[i];
  if (!l) throw new Error(`no line ${i}`);
  return l.end;
};

export function Wd(word, line, which = 's') {
  const n = norm(word);
  const hit = T.words.find((w) => (line == null || w.line === line) && norm(w.w).startsWith(n));
  if (!hit) {
    if (line != null && T.lines[line]) return T.lines[line].start;
    throw new Error(`word "${word}" not found${line != null ? ` in line ${line}` : ''}`);
  }
  return hit[which];
}

export const lineWords = (i) => T.words.filter((w) => w.line === i);
