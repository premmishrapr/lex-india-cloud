// Long-Form 16:9 Phrase Captions: readable 4-7 word subtitle chunks in a sleek bottom bar with gold keyword highlight.
import { ctx, W, rr, C, clamp, lerp, eo, seg } from './lib.js';
import { T, lineWords } from './timing.js';

let caps = [];
const norm = (w) => String(w).toLowerCase().replace(/[^a-z0-9'\u0900-\u097f]+/g, '');

export function buildCaptions(script) {
  caps = [];
  script.lines.forEach((ln, i) => {
    const ws = lineWords(i);
    if (!ws.length) return;
    if (ln.caps) {
      let from = 0;
      const chunks = ln.caps.split('|').map((c) => c.trim()).filter(Boolean);
      chunks.forEach((chunk, j) => {
        const tokens = chunk.split(/\s+/).filter(Boolean);
        const firstClean = norm(tokens[0].replace(/\*/g, ''));
        let idx = j === 0 ? 0 : ws.findIndex((w, k) => k >= from && norm(w.w).startsWith(firstClean));
        if (idx < 0) idx = Math.min(ws.length - 1, Math.floor((j * ws.length) / chunks.length));
        from = Math.min(ws.length - 1, idx + 1);
        caps.push({
          line: i,
          s: Math.max(0, ws[idx].s - 0.04),
          words: tokens.map((tok) => ({
            hi: tok.startsWith('*') || tok.endsWith('*'),
            txt: tok.replace(/\*/g, ''),
          })),
        });
      });
    } else {
      // Auto-group up to 6 words per subtitle chunk
      const maxPer = 6;
      for (let k = 0; k < ws.length; k += maxPer) {
        const slice = ws.slice(k, k + maxPer);
        const longest = slice.reduce((best, cur) => (norm(cur.w).length > norm(best.w).length ? cur : best), slice[0]);
        caps.push({
          line: i,
          s: Math.max(0, slice[0].s - 0.04),
          words: slice.map((w) => ({ hi: w === longest && norm(w.w).length >= 5, txt: w.w })),
        });
      }
    }
  });

  caps.forEach((c, k) => {
    const next = caps[k + 1];
    const lineEnd = T.lines[c.line].end;
    c.e = next ? (next.s - lineEnd > 0.7 && next.line !== c.line ? lineEnd + 0.35 : next.s) : T.dur - 0.1;
  });
  return caps;
}

export const captionList = () => caps;

export function drawCaption(t) {
  const c = caps.find((x) => t >= x.s && t < x.e);
  if (!c) return;
  const lt = t - c.s;
  const alpha = clamp(lt / 0.08);
  const scale = lt < 0.09 ? lerp(0.96, 1, eo(seg(lt, 0, 0.09))) : 1;

  ctx.save();
  ctx.font = '800 36px Inter, sans-serif';
  const spaceW = ctx.measureText(' ').width;
  const widths = c.words.map((w) => ctx.measureText(w.txt).width);
  const totalW = widths.reduce((a, b) => a + b, 0) + spaceW * Math.max(0, c.words.length - 1);
  const boxW = Math.min(1620, totalW + 64);
  const boxH = 66;
  const cx = W / 2;
  const cy = 1018;

  ctx.globalAlpha = alpha;
  ctx.translate(cx, cy);
  ctx.scale(scale, scale);

  ctx.fillStyle = 'rgba(12, 22, 40, 0.90)';
  ctx.strokeStyle = 'rgba(255, 212, 59, 0.32)';
  ctx.lineWidth = 2;
  rr(-boxW / 2, -boxH / 2, boxW, boxH, 16);
  ctx.fill();
  ctx.stroke();

  const fit = Math.min(1, (boxW - 48) / totalW);
  ctx.scale(fit, fit);
  let x = -totalW / 2;
  ctx.textAlign = 'left';
  ctx.textBaseline = 'middle';

  c.words.forEach((w, idx) => {
    ctx.fillStyle = w.hi ? C.goldBright : C.white;
    ctx.fillText(w.txt, x, 2);
    x += widths[idx] + spaceW;
  });
  ctx.restore();
}
