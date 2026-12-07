// Lex India 16:9 Editorial Engine: palette, math, typography, and constitutional vector icons.
export const W = 1920, H = 1080, FPS = 24;
export let ctx = null;
export function setCtx(c) { ctx = c; }

export const C = {
  bg: '#F7F3E9',
  bgWarm: '#EFE8D6',
  navy: '#0F1D32',
  navyMid: '#1B3152',
  navyLight: '#284570',
  gold: '#D4A017',
  goldBright: '#FFD43B',
  goldSoft: '#FFF3C4',
  crimson: '#C62828',
  crimsonSoft: '#FDE8E8',
  emerald: '#157A52',
  emeraldSoft: '#E3F6ED',
  cyan: '#0E7490',
  cyanSoft: '#E0F5FA',
  saffron: '#EA580C',
  ink: '#14171F',
  muted: '#4B5565',
  border: '#D5CCB8',
  white: '#FFFFFF',
  card: '#FFFDF8',
};

export const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
export const lerp = (a, b, t) => a + (b - a) * t;
export const seg = (t, a, b) => clamp((t - a) / ((b - a) || 1e-6));
export const eo = (t) => 1 - Math.pow(1 - clamp(t), 3);
export const eio = (t) => { const u = clamp(t); return u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2; };
export const eob = (t) => { const u = clamp(t), c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(u - 1, 3) + c1 * Math.pow(u - 1, 2); };
export const TAU = Math.PI * 2;

export function rr(x, y, w, h, r) { ctx.beginPath(); ctx.roundRect(x, y, w, h, r); }

export function fillPaper(dark = false) {
  const g = ctx.createLinearGradient(0, 0, W, H);
  if (dark) {
    g.addColorStop(0, '#0B1526');
    g.addColorStop(1, '#152845');
  } else {
    g.addColorStop(0, '#FAF7F0');
    g.addColorStop(1, '#EDE5D2');
  }
  ctx.fillStyle = g;
  ctx.fillRect(-160, -160, W + 320, H + 320);

  // Subtle editorial dot grid
  ctx.fillStyle = dark ? 'rgba(255,255,255,0.035)' : 'rgba(15,29,50,0.045)';
  for (let x = 48; x < W; x += 64) {
    for (let y = 96; y < H - 80; y += 64) {
      ctx.beginPath();
      ctx.arc(x, y, 2, 0, TAU);
      ctx.fill();
    }
  }
}

export function card(x, y, w, h, { bg = C.card, stroke = C.border, lw = 3, r = 22, shadow = true, accentTop = null } = {}) {
  ctx.save();
  if (shadow) {
    ctx.fillStyle = 'rgba(15, 29, 50, 0.12)';
    rr(x + 4, y + 10, w, h, r);
    ctx.fill();
  }
  ctx.fillStyle = bg;
  rr(x, y, w, h, r);
  ctx.fill();
  if (accentTop) {
    ctx.save();
    rr(x, y, w, h, r);
    ctx.clip();
    ctx.fillStyle = accentTop;
    ctx.fillRect(x, y, w, 10);
    ctx.restore();
  }
  if (stroke) {
    ctx.strokeStyle = stroke;
    ctx.lineWidth = lw;
    rr(x, y, w, h, r);
    ctx.stroke();
  }
  ctx.restore();
}

export function badge(text, x, y, { bg = C.navy, fg = C.goldBright, size = 24, px = 22, py = 10, align = 'left' } = {}) {
  ctx.save();
  ctx.font = `900 ${size}px Inter, sans-serif`;
  const tw = ctx.measureText(text).width;
  const bw = tw + px * 2, bh = size + py * 2;
  const rx = align === 'center' ? x - bw / 2 : align === 'right' ? x - bw : x;
  const ry = y - bh / 2;
  ctx.fillStyle = bg;
  rr(rx, ry, bw, bh, bh / 2);
  ctx.fill();
  ctx.fillStyle = fg;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(text, rx + bw / 2, y + 1);
  ctx.restore();
  return bw;
}

export function wrapLines(text, maxW, font) {
  ctx.save();
  ctx.font = font;
  const words = String(text).split(/\s+/);
  const lines = [];
  let cur = '';
  for (const w of words) {
    const next = cur ? `${cur} ${w}` : w;
    if (ctx.measureText(next).width <= maxW) cur = next;
    else { if (cur) lines.push(cur); cur = w; }
  }
  if (cur) lines.push(cur);
  ctx.restore();
  return lines;
}

export function drawTextBlock(text, x, y, maxW, { font = '800 32px Inter', color = C.ink, lineH = 44, align = 'left', maxLines = 10 } = {}) {
  ctx.save();
  ctx.font = font;
  ctx.fillStyle = color;
  ctx.textAlign = align;
  ctx.textBaseline = 'top';
  const lines = wrapLines(text, maxW, font).slice(0, maxLines);
  lines.forEach((ln, idx) => ctx.fillText(ln, x, y + idx * lineH));
  ctx.restore();
  return lines.length * lineH;
}

export function arrow(x1, y1, x2, y2, { color = C.navy, w = 5, head = 16, dashed = false, progress = 1 } = {}) {
  if (progress <= 0.01) return;
  const px = lerp(x1, x2, clamp(progress));
  const py = lerp(y1, y2, clamp(progress));
  const ang = Math.atan2(y2 - y1, x2 - x1);
  ctx.save();
  ctx.strokeStyle = color;
  ctx.fillStyle = color;
  ctx.lineWidth = w;
  ctx.lineCap = 'round';
  if (dashed) ctx.setLineDash([12, 10]);
  ctx.beginPath();
  ctx.moveTo(x1, y1);
  ctx.lineTo(px, py);
  ctx.stroke();
  if (progress > 0.7) {
    ctx.setLineDash([]);
    ctx.beginPath();
    ctx.moveTo(px, py);
    ctx.lineTo(px - head * Math.cos(ang - 0.45), py - head * Math.sin(ang - 0.45));
    ctx.lineTo(px - head * Math.cos(ang + 0.45), py - head * Math.sin(ang + 0.45));
    ctx.closePath();
    ctx.fill();
  }
  ctx.restore();
}

// ---------- Constitutional Vector Illustrations ----------
export function drawConstitutionBook(cx, cy, s = 1, t = 0) {
  ctx.save();
  ctx.translate(cx, cy + Math.sin(t * 2) * 4);
  ctx.scale(s, s);
  // Shadow
  ctx.fillStyle = 'rgba(15,29,50,0.22)';
  rr(-102, -124, 214, 260, 16);
  ctx.fill();
  // Cover
  ctx.fillStyle = C.navy;
  rr(-110, -135, 214, 260, 16);
  ctx.fill();
  // Spine
  ctx.fillStyle = '#091220';
  rr(-110, -135, 34, 260, [16, 0, 0, 16]);
  ctx.fill();
  // Gold border frame
  ctx.strokeStyle = C.goldBright;
  ctx.lineWidth = 4;
  rr(-62, -112, 146, 214, 8);
  ctx.stroke();
  // Ashoka-style Emblem circle
  ctx.strokeStyle = C.goldBright;
  ctx.lineWidth = 3.5;
  ctx.beginPath();
  ctx.arc(11, -38, 30, 0, TAU);
  ctx.stroke();
  for (let i = 0; i < 8; i++) {
    const a = (i * TAU) / 8 + t * 0.25;
    ctx.beginPath();
    ctx.moveTo(11, -38);
    ctx.lineTo(11 + Math.cos(a) * 28, -38 + Math.sin(a) * 28);
    ctx.stroke();
  }
  ctx.fillStyle = C.goldBright;
  ctx.font = '900 15px Inter';
  ctx.textAlign = 'center';
  ctx.fillText('CONSTITUTION', 11, 20);
  ctx.fillText('OF INDIA', 11, 42);
  ctx.fillStyle = C.white;
  ctx.font = '800 12px Inter';
  ctx.fillText('PART III • ART 12–35', 11, 74);
  ctx.restore();
}

export function drawScales(cx, cy, s = 1, tilt = 0, color = C.gold) {
  ctx.save();
  ctx.translate(cx, cy);
  ctx.scale(s, s);
  ctx.strokeStyle = color;
  ctx.fillStyle = color;
  ctx.lineWidth = 7;
  ctx.lineCap = 'round';
  // Base & pillar
  rr(-55, 86, 110, 16, 8);
  ctx.fill();
  ctx.beginPath();
  ctx.moveTo(0, 86);
  ctx.lineTo(0, -80);
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(0, -88, 12, 0, TAU);
  ctx.fill();
  // Beam
  ctx.save();
  ctx.translate(0, -68);
  ctx.rotate(tilt);
  ctx.beginPath();
  ctx.moveTo(-92, 0);
  ctx.lineTo(92, 0);
  ctx.stroke();
  for (const side of [-1, 1]) {
    const px = side * 86;
    ctx.lineWidth = 3.5;
    ctx.beginPath();
    ctx.moveTo(px, 0); ctx.lineTo(px - 26, 66);
    ctx.moveTo(px, 0); ctx.lineTo(px + 26, 66);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(px, 66, 30, 0, Math.PI, false);
    ctx.fill();
  }
  ctx.restore();
  ctx.restore();
}

export function drawSupremeCourt(cx, cy, s = 1, col = C.navy) {
  ctx.save();
  ctx.translate(cx, cy);
  ctx.scale(s, s);
  ctx.fillStyle = col;
  // Dome
  ctx.beginPath();
  ctx.arc(0, -48, 52, Math.PI, 0);
  ctx.fill();
  ctx.fillRect(-5, -118, 10, 22);
  ctx.beginPath();
  ctx.arc(0, -120, 7, 0, TAU);
  ctx.fill();
  // Pediment
  ctx.beginPath();
  ctx.moveTo(-116, -24);
  ctx.lineTo(0, -56);
  ctx.lineTo(116, -24);
  ctx.closePath();
  ctx.fill();
  ctx.fillRect(-122, -24, 244, 14);
  // Columns
  for (let i = -2; i <= 2; i++) {
    ctx.fillRect(i * 44 - 10, -10, 20, 84);
  }
  // Steps
  ctx.fillRect(-132, 74, 264, 12);
  ctx.fillRect(-146, 86, 292, 14);
  ctx.restore();
}

export function drawShield(cx, cy, s = 1, fill = C.emerald, label = '32') {
  ctx.save();
  ctx.translate(cx, cy);
  ctx.scale(s, s);
  ctx.fillStyle = 'rgba(15,29,50,0.18)';
  ctx.beginPath();
  ctx.moveTo(4, -92); ctx.lineTo(88, -58); ctx.quadraticCurveTo(84, 48, 4, 104);
  ctx.quadraticCurveTo(-76, 48, -80, -58); ctx.closePath(); ctx.fill();

  ctx.fillStyle = fill;
  ctx.strokeStyle = C.goldBright;
  ctx.lineWidth = 6;
  ctx.beginPath();
  ctx.moveTo(0, -98); ctx.lineTo(84, -64); ctx.quadraticCurveTo(80, 42, 0, 98);
  ctx.quadraticCurveTo(-80, 42, -84, -64); ctx.closePath();
  ctx.fill();
  ctx.stroke();

  ctx.fillStyle = C.white;
  ctx.font = '900 54px Inter';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(label, 0, 2);
  ctx.restore();
}

export function drawStamp(text, cx, cy, col = C.crimson, rot = -0.15, sc = 1) {
  if (sc <= 0.02) return;
  ctx.save();
  ctx.translate(cx, cy);
  ctx.rotate(rot);
  ctx.scale(sc, sc);
  ctx.font = '900 32px Inter';
  const w = ctx.measureText(text).width + 52;
  ctx.fillStyle = 'rgba(255,255,255,0.94)';
  ctx.strokeStyle = col;
  ctx.lineWidth = 6;
  rr(-w / 2, -32, w, 64, 12);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = col;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(text, 0, 2);
  ctx.restore();
}
