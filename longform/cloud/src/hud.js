// Dynamic Persistent 16:9 Editorial Header Bar driven by plan.json chapters
import { ctx, W, rr, C, clamp } from './lib.js';

export function drawHUD(t, dur, lines, chapters = [], activeTag = 'LEX INDIA') {
  ctx.save();
  ctx.fillStyle = C.navy;
  ctx.fillRect(0, 0, W, 68);
  ctx.fillStyle = C.gold;
  ctx.fillRect(0, 68, W, 4);

  ctx.fillStyle = C.goldBright;
  rr(28, 13, 186, 42, 10);
  ctx.fill();
  ctx.fillStyle = C.navy;
  ctx.font = '900 22px Inter, sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText('LEX INDIA', 121, 35);

  const list = chapters.length ? chapters : [{ label: 'Full Guide', startLine: 0 }];
  const chStarts = list.map((c) => (lines[c.startLine] ? lines[c.startLine].start : dur));
  let activeIdx = 0;
  for (let i = chStarts.length - 1; i >= 0; i--) {
    if (t >= chStarts[i] - 0.1) { activeIdx = i; break; }
  }

  const stripX = 240, stripW = 1310, gap = 10;
  const segW = (stripW - gap * (list.length - 1)) / list.length;

  list.forEach((ch, i) => {
    const sx = stripX + i * (segW + gap);
    const s0 = i === 0 ? 0 : chStarts[i];
    const s1 = i < list.length - 1 ? chStarts[i + 1] : dur;
    const prog = t >= s1 ? 1 : t <= s0 ? 0 : clamp((t - s0) / Math.max(0.1, s1 - s0));

    ctx.fillStyle = i === activeIdx ? 'rgba(255,212,59,0.18)' : 'rgba(255,255,255,0.08)';
    rr(sx, 14, segW, 40, 8);
    ctx.fill();

    if (prog > 0) {
      ctx.fillStyle = i < activeIdx ? 'rgba(212,160,23,0.45)' : 'rgba(255,212,59,0.28)';
      rr(sx, 14, Math.max(12, segW * prog), 40, 8);
      ctx.fill();
    }

    if (i === activeIdx) {
      ctx.strokeStyle = C.goldBright;
      ctx.lineWidth = 2;
      rr(sx, 14, segW, 40, 8);
      ctx.stroke();
    }

    ctx.fillStyle = i === activeIdx ? C.goldBright : i < activeIdx ? '#D8E1EE' : '#8FA0B8';
    ctx.font = '800 17px Inter, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(ch.label, sx + segW / 2, 35, segW - 14);
  });

  ctx.fillStyle = 'rgba(255,255,255,0.12)';
  rr(1580, 14, 312, 40, 8);
  ctx.fill();
  ctx.fillStyle = C.goldBright;
  ctx.font = '900 18px Inter, sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText(activeTag, 1736, 35, 290);

  ctx.restore();
}
