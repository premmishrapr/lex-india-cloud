// Rich animated 16:9 editorial visual scenes for Indian Constitutional Law explainers.
import {
  ctx, W, H, C, clamp, lerp, seg, eo, eob, rr, fillPaper, card, badge,
  drawTextBlock, arrow, drawConstitutionBook, drawScales, drawSupremeCourt, drawShield, drawStamp,
} from './lib.js';

const STAGE_TOP = 104, STAGE_BOT = 950;

function slideIn(lt, delay = 0, dur = 0.45) {
  const k = eo(seg(lt, delay, delay + dur));
  return { k, dy: lerp(34, 0, k), alpha: k };
}

export function drawTitleHero(lt, d, t, cfg) {
  fillPaper(true);
  const k = eo(seg(lt, 0, 0.55));
  const zoom = 1 + 0.025 * clamp(lt / Math.max(1, d));

  ctx.save();
  ctx.translate(W / 2, H / 2);
  ctx.scale(zoom, zoom);
  ctx.translate(-W / 2, -H / 2);

  // Glowing radial halo behind emblem
  const rg = ctx.createRadialGradient(1420, 480, 40, 1420, 480, 440);
  rg.addColorStop(0, 'rgba(255, 212, 59, 0.25)');
  rg.addColorStop(1, 'rgba(15, 29, 50, 0)');
  ctx.fillStyle = rg;
  ctx.fillRect(900, 80, 960, 820);

  // Left editorial column
  ctx.save();
  ctx.globalAlpha = k;
  ctx.translate(0, lerp(30, 0, k));
  badge(cfg.kicker || 'CONSTITUTION OF INDIA • PART III', 110, 190, { bg: C.goldBright, fg: C.navy, size: 24, px: 24, py: 12 });

  drawTextBlock(cfg.headline, 110, 255, 920, {
    font: '900 74px Inter, sans-serif',
    color: C.white,
    lineH: 88,
    maxLines: 4,
  });

  if (cfg.subline) {
    drawTextBlock(cfg.subline, 110, 560, 880, {
      font: '800 32px Inter, sans-serif',
      color: '#C7D3E6',
      lineH: 46,
      maxLines: 3,
    });
  }

  // Highlight chips
  if (cfg.chips && cfg.chips.length) {
    let cx = 110;
    cfg.chips.forEach((ch, idx) => {
      const ck = eo(seg(lt, 0.35 + idx * 0.14, 0.75 + idx * 0.14));
      if (ck <= 0.01) return;
      ctx.save();
      ctx.globalAlpha = ck;
      const bw = badge(ch, cx, 770, { bg: 'rgba(255,255,255,0.12)', fg: C.goldBright, size: 22, px: 20, py: 12 });
      cx += bw + 16;
      ctx.restore();
    });
  }
  ctx.restore();

  // Right emblem / Constitution + Scales
  const rk = eob(seg(lt, 0.15, 0.75));
  ctx.save();
  ctx.translate(1440, 495);
  ctx.scale(rk, rk);
  if (cfg.prop === 'court') drawSupremeCourt(0, -10, 2.2, C.goldBright);
  else if (cfg.prop === 'scales') drawScales(0, 10, 2.3, Math.sin(t * 1.4) * 0.08, C.goldBright);
  else if (cfg.prop === 'shield') drawShield(0, 0, 2.4, C.emerald, 'III');
  else drawConstitutionBook(0, 0, 1.85, t);
  ctx.restore();

  ctx.restore();
}

export function drawChapterSplash(lt, d, t, cfg) {
  fillPaper(true);
  const k = eo(seg(lt, 0, 0.4));
  ctx.save();
  ctx.globalAlpha = k;
  ctx.translate(0, lerp(26, 0, k));
  badge(cfg.chapterNum || 'CHAPTER', W / 2, 320, { bg: C.goldBright, fg: C.navy, size: 26, px: 30, py: 14, align: 'center' });
  ctx.font = '900 72px Inter';
  ctx.fillStyle = C.white;
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(cfg.title, W / 2, 445);
  if (cfg.subtitle) {
    ctx.font = '800 34px Inter';
    ctx.fillStyle = '#B8C7DE';
    ctx.fillText(cfg.subtitle, W / 2, 535);
  }
  const barW = lerp(0, 520, eo(seg(lt, 0.2, 0.7)));
  ctx.fillStyle = C.gold;
  rr(W / 2 - barW / 2, 610, barW, 8, 4);
  ctx.fill();
  ctx.restore();
}

export function drawPillarFlow(lt, d, t, cfg) {
  fillPaper(false);
  const { title, kicker, nodes = [], mode = 'grid', verdict = null } = cfg;

  const hk = slideIn(lt, 0, 0.35);
  ctx.save();
  ctx.globalAlpha = hk.alpha;
  ctx.translate(0, hk.dy);
  badge(kicker || 'CONSTITUTIONAL FRAMEWORK', 96, 134, { bg: C.navy, fg: C.goldBright, size: 22 });
  ctx.font = '900 50px Inter';
  ctx.fillStyle = C.navy;
  ctx.textAlign = 'left';
  ctx.textBaseline = 'alphabetic';
  ctx.fillText(title, 96, 212);
  ctx.restore();

  if (mode === 'pipeline') {
    // Left -> Filter -> Right pipeline (great for Art 13 Judicial Review)
    const count = nodes.length;
    const cardW = 460, cardH = 380, gap = 110;
    const startX = (W - (count * cardW + (count - 1) * gap)) / 2;
    nodes.forEach((n, idx) => {
      const delay = n.at ?? idx * 0.5;
      const nk = slideIn(lt, delay, 0.45);
      if (nk.alpha <= 0.01) return;
      const x = startX + idx * (cardW + gap);
      const y = 300 + nk.dy;
      ctx.save();
      ctx.globalAlpha = nk.alpha;
      card(x, y, cardW, cardH, { accentTop: n.color || C.navy, r: 24 });
      badge(n.tag || `STEP ${idx + 1}`, x + 28, y + 54, { bg: n.color || C.navy, fg: C.white, size: 20, px: 16, py: 8 });
      drawTextBlock(n.heading, x + 28, y + 100, cardW - 56, { font: '900 34px Inter', color: C.navy, lineH: 44, maxLines: 2 });
      drawTextBlock(n.body, x + 28, y + 204, cardW - 56, { font: '800 25px Inter', color: C.muted, lineH: 35, maxLines: 4 });
      ctx.restore();
      if (idx < count - 1) {
        const ak = seg(lt, delay + 0.25, delay + 0.65);
        arrow(x + cardW + 16, y + cardH / 2, x + cardW + gap - 16, y + cardH / 2, { color: C.gold, w: 7, progress: ak });
      }
    });
  } else {
    // 2x2 or 3x2 grid cards
    const cols = nodes.length <= 4 ? 2 : 3;
    const rows = Math.ceil(nodes.length / cols);
    const gapX = 36, gapY = 30;
    const totalW = 1728;
    const cardW = (totalW - gapX * (cols - 1)) / cols;
    const cardH = rows === 1 ? 450 : rows === 2 ? 280 : 200;
    const startY = rows === 1 ? 310 : 258;

    nodes.forEach((n, idx) => {
      const col = idx % cols, row = Math.floor(idx / cols);
      const x = 96 + col * (cardW + gapX);
      const y = startY + row * (cardH + gapY);
      const delay = n.at ?? idx * 0.3;
      const nk = slideIn(lt, delay, 0.42);
      if (nk.alpha <= 0.01) return;
      const active = n.highlightAt != null && lt >= n.highlightAt;

      ctx.save();
      ctx.globalAlpha = nk.alpha;
      ctx.translate(0, nk.dy);
      card(x, y, cardW, cardH, {
        bg: active ? '#FFF9E6' : C.card,
        stroke: active ? C.gold : C.border,
        lw: active ? 5 : 3,
        accentTop: n.color || C.navy,
      });
      badge(n.tag || `#${idx + 1}`, x + 26, y + 46, { bg: n.color || C.navy, fg: C.white, size: 20, px: 16, py: 7 });
      drawTextBlock(n.heading, x + 26, y + 84, cardW - 52, { font: '900 31px Inter', color: C.navy, lineH: 38, maxLines: 2 });
      drawTextBlock(n.body, x + 26, y + 164, cardW - 52, { font: '800 22px Inter', color: C.muted, lineH: 30, maxLines: 3 });
      ctx.restore();
    });
  }

  if (verdict && lt >= (verdict.at ?? 1.5)) {
    const vk = eob(seg(lt, verdict.at ?? 1.5, (verdict.at ?? 1.5) + 0.4));
    ctx.save();
    ctx.globalAlpha = clamp(vk);
    card(96, 855, 1728, 82, { bg: verdict.bg || C.navy, stroke: C.goldBright, lw: 3, r: 16, shadow: false });
    ctx.font = '900 28px Inter';
    ctx.fillStyle = verdict.fg || C.goldBright;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(verdict.text, W / 2, 897);
    ctx.restore();
  }
}

export function drawSixRights(lt, d, t, cfg) {
  fillPaper(false);
  const { title = '6 FUNDAMENTAL RIGHTS OF INDIA', kicker = 'PART III • ARTICLES 14–32', items = [], activeIdx = -1, strikeSeventh = false } = cfg;

  badge(kicker, 96, 132, { bg: C.navy, fg: C.goldBright, size: 22 });
  ctx.font = '900 50px Inter';
  ctx.fillStyle = C.navy;
  ctx.textAlign = 'left';
  ctx.textBaseline = 'alphabetic';
  ctx.fillText(title, 96, 206);

  const cols = 3, gapX = 32, gapY = 26, cardW = 554, cardH = 250;
  items.forEach((it, idx) => {
    const col = idx % cols, row = Math.floor(idx / cols);
    const x = 96 + col * (cardW + gapX);
    const y = 254 + row * (cardH + gapY);
    const delay = it.at ?? idx * 0.25;
    const nk = slideIn(lt, delay, 0.4);
    if (nk.alpha <= 0.01) return;
    const isAct = idx === activeIdx;

    ctx.save();
    ctx.globalAlpha = nk.alpha;
    ctx.translate(0, nk.dy);
    if (isAct) {
      ctx.translate(x + cardW / 2, y + cardH / 2);
      ctx.scale(1.03, 1.03);
      ctx.translate(-(x + cardW / 2), -(y + cardH / 2));
    }
    card(x, y, cardW, cardH, {
      bg: isAct ? '#FFF8E1' : C.card,
      stroke: isAct ? C.gold : C.border,
      lw: isAct ? 6 : 3,
      accentTop: it.color || C.navy,
    });
    badge(it.articles, x + 24, y + 48, { bg: it.color || C.navy, fg: C.white, size: 20, px: 16, py: 7 });
    drawTextBlock(it.name, x + 24, y + 88, cardW - 48, { font: '900 32px Inter', color: C.navy, lineH: 40, maxLines: 2 });
    drawTextBlock(it.desc, x + 24, y + 174, cardW - 48, { font: '800 23px Inter', color: C.muted, lineH: 31, maxLines: 2 });
    ctx.restore();
  });

  if (strikeSeventh) {
    const sk = eo(seg(lt, strikeSeventh.at ?? 0.6, (strikeSeventh.at ?? 0.6) + 0.5));
    if (sk > 0.01) {
      ctx.save();
      ctx.globalAlpha = sk;
      card(96, 804, 1728, 128, { bg: C.crimsonSoft, stroke: C.crimson, lw: 4, r: 20, shadow: false });
      badge('7th RIGHT REMOVED (44th AMENDMENT, 1978)', 130, 845, { bg: C.crimson, fg: C.white, size: 20 });
      ctx.font = '900 30px Inter';
      ctx.fillStyle = C.ink;
      ctx.textAlign = 'left';
      ctx.fillText('Right to Property (Art. 31) moved to Article 300A — now a Constitutional Legal Right, NOT a Fundamental Right.', 130, 898);
      ctx.restore();
    }
  }
}

export function drawArticleSplit(lt, d, t, cfg) {
  fillPaper(false);
  const {
    kicker = 'FUNDAMENTAL RIGHTS',
    articleBadge = 'ARTICLE',
    title = '',
    points = [],
    caseBox = null,
    rightVisual = 'scales', // 'scales' | 'goldenTriangle' | 'freedom6' | 'arrest24' | 'child14' | 'religion' | 'minority' | 'court'
    accent = C.navy,
  } = cfg;

  const hk = slideIn(lt, 0, 0.35);
  ctx.save();
  ctx.globalAlpha = hk.alpha;
  ctx.translate(0, hk.dy);
  badge(kicker, 96, 130, { bg: accent, fg: C.white, size: 21 });
  badge(articleBadge, 1824, 130, { bg: C.goldBright, fg: C.navy, size: 22, align: 'right' });
  ctx.font = '900 48px Inter';
  ctx.fillStyle = C.navy;
  ctx.textAlign = 'left';
  ctx.textBaseline = 'alphabetic';
  ctx.fillText(title, 96, 202);
  ctx.restore();

  // Left panel: Structured Points + Landmark Case
  const leftW = 990;
  card(96, 240, leftW, 690, { accentTop: accent, r: 26 });

  let py = 278;
  points.forEach((pt, idx) => {
    const delay = pt.at ?? idx * 0.4;
    const pk = slideIn(lt, delay, 0.38);
    if (pk.alpha <= 0.01) return;
    ctx.save();
    ctx.globalAlpha = pk.alpha;
    ctx.translate(0, pk.dy);
    const bulletBg = pt.alert ? C.crimson : accent;
    badge(pt.tag || `${idx + 1}`, 132, py + 24, { bg: bulletBg, fg: C.white, size: 20, px: 16, py: 7 });
    drawTextBlock(pt.heading, 132, py + 52, leftW - 72, { font: '900 29px Inter', color: C.navy, lineH: 36, maxLines: 1 });
    drawTextBlock(pt.body, 132, py + 90, leftW - 72, { font: '800 23px Inter', color: C.muted, lineH: 29, maxLines: 2 });
    ctx.restore();
    py += pt.stepH || 158;
  });

  if (caseBox && lt >= (caseBox.at ?? 1.2)) {
    const ck = eob(seg(lt, caseBox.at ?? 1.2, (caseBox.at ?? 1.2) + 0.45));
    ctx.save();
    ctx.globalAlpha = clamp(ck);
    card(128, 774, leftW - 64, 134, { bg: '#FFF7DF', stroke: C.gold, lw: 3, r: 18, shadow: false });
    badge('LANDMARK SUPREME COURT CASE', 152, 808, { bg: C.navy, fg: C.goldBright, size: 17, px: 14, py: 6 });
    drawTextBlock(caseBox.title, 152, 836, leftW - 120, { font: '900 25px Inter', color: C.navy, lineH: 30, maxLines: 1 });
    drawTextBlock(caseBox.note, 152, 868, leftW - 120, { font: '800 20px Inter', color: C.muted, lineH: 24, maxLines: 2 });
    ctx.restore();
  }

  // Right panel: Dedicated dynamic graphic stage
  const rx = 1126, ry = 240, rw = 698, rh = 690;
  card(rx, ry, rw, rh, { bg: C.navy, stroke: C.navyLight, lw: 4, r: 26 });

  const rcx = rx + rw / 2, rcy = ry + rh / 2;

  if (rightVisual === 'goldenTriangle') {
    // Animated Art 14 - 19 - 21 Golden Triangle
    const pts = [
      { x: rcx, y: ry + 170, tag: 'ART. 14', sub: 'Equality & Non-Arbitrariness', col: C.goldBright },
      { x: rx + 185, y: ry + 510, tag: 'ART. 19', sub: '6 Fundamental Freedoms', col: '#38BDF8' },
      { x: rx + rw - 185, y: ry + 510, tag: 'ART. 21', sub: 'Life & Personal Liberty', col: '#34D399' },
    ];
    const lineProg = eo(seg(lt, 0.4, 1.4));
    arrow(pts[0].x, pts[0].y + 40, pts[1].x + 30, pts[1].y - 40, { color: C.gold, w: 6, progress: lineProg });
    arrow(pts[1].x + 70, pts[1].y, pts[2].x - 70, pts[2].y, { color: C.gold, w: 6, progress: lineProg });
    arrow(pts[2].x - 30, pts[2].y - 40, pts[0].x, pts[0].y + 40, { color: C.gold, w: 6, progress: lineProg });

    pts.forEach((p, i) => {
      const pk = eob(seg(lt, i * 0.35, i * 0.35 + 0.45));
      ctx.save();
      ctx.translate(p.x, p.y);
      ctx.scale(pk, pk);
      ctx.fillStyle = p.col;
      rr(-136, -54, 272, 108, 20);
      ctx.fill();
      ctx.fillStyle = C.navy;
      ctx.font = '900 32px Inter';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(p.tag, 0, -14);
      ctx.font = '800 17px Inter';
      ctx.fillText(p.sub, 0, 22, 248);
      ctx.restore();
    });
    ctx.fillStyle = C.goldBright;
    ctx.font = '900 28px Inter';
    ctx.textAlign = 'center';
    ctx.fillText('THE GOLDEN TRIANGLE', rcx, ry + 628);
    ctx.fillStyle = '#B8C7DE';
    ctx.font = '800 20px Inter';
    ctx.fillText('Maneka Gandhi (1978) • Due Process of Law', rcx, ry + 662);
  } else if (rightVisual === 'freedom6') {
    const items = [
      '19(1)(a) Speech & Expression',
      '19(1)(b) Peaceful Assembly',
      '19(1)(c) Associations & Unions',
      '19(1)(d) Free Movement',
      '19(1)(e) Reside Anywhere',
      '19(1)(g) Any Profession / Trade',
    ];
    ctx.fillStyle = C.goldBright;
    ctx.font = '900 30px Inter';
    ctx.textAlign = 'center';
    ctx.fillText('6 FREEDOMS (ART. 19)', rcx, ry + 54);
    items.forEach((lbl, i) => {
      const fk = slideIn(lt, i * 0.28, 0.35);
      if (fk.alpha <= 0.01) return;
      const iy = ry + 96 + i * 84 + fk.dy;
      ctx.save();
      ctx.globalAlpha = fk.alpha;
      ctx.fillStyle = 'rgba(255,255,255,0.10)';
      ctx.strokeStyle = 'rgba(255,212,59,0.4)';
      ctx.lineWidth = 2;
      rr(rx + 42, iy, rw - 84, 68, 14);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = C.white;
      ctx.font = '800 26px Inter';
      ctx.textAlign = 'left';
      ctx.textBaseline = 'middle';
      ctx.fillText(lbl, rx + 70, iy + 35);
      ctx.restore();
    });
    ctx.fillStyle = '#FCA5A5';
    ctx.font = '800 20px Inter';
    ctx.textAlign = 'center';
    ctx.fillText('Note: 19(1)(f) Property deleted in 1978 (44th Amendment)', rcx, ry + 644);
  } else if (rightVisual === 'arrest24') {
    // 24-Hour Magistrate Rule + Art 20/22 safeguards
    const pulse = 1 + 0.04 * Math.sin(t * 4);
    ctx.save();
    ctx.translate(rcx, ry + 210);
    ctx.scale(pulse, pulse);
    ctx.strokeStyle = C.goldBright;
    ctx.lineWidth = 12;
    ctx.beginPath();
    ctx.arc(0, 0, 126, 0, Math.PI * 2);
    ctx.stroke();
    ctx.fillStyle = '#1E3A63';
    ctx.fill();
    ctx.fillStyle = C.goldBright;
    ctx.font = '900 72px Inter';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText('24H', 0, -10);
    ctx.fillStyle = C.white;
    ctx.font = '800 22px Inter';
    ctx.fillText('MAGISTRATE RULE', 0, 46);
    ctx.restore();

    const rules = [
      '• Right to know grounds of arrest',
      '• Right to consult & defend via Lawyer',
      '• No Self-Incrimination (Art. 20(3))',
      '• No Double Jeopardy (Art. 20(2))',
    ];
    rules.forEach((rTxt, i) => {
      const rk = slideIn(lt, 0.35 + i * 0.35, 0.35);
      if (rk.alpha <= 0.01) return;
      ctx.save();
      ctx.globalAlpha = rk.alpha;
      ctx.fillStyle = '#DCE6F5';
      ctx.font = '800 25px Inter';
      ctx.textAlign = 'left';
      ctx.fillText(rTxt, rx + 64, ry + 415 + i * 56 + rk.dy);
      ctx.restore();
    });
  } else if (rightVisual === 'child14') {
    drawShield(rcx, ry + 230, 1.55, C.crimson, '<14');
    ctx.fillStyle = C.goldBright;
    ctx.font = '900 32px Inter';
    ctx.textAlign = 'center';
    ctx.fillText('ART. 23 & 24 SHIELD', rcx, ry + 425);
    const items = ['Zero Human Trafficking', 'Zero Begar / Forced Labour', 'Zero Child Labour (< 14 Yrs)'];
    items.forEach((it, i) => {
      const ik = slideIn(lt, 0.3 + i * 0.35, 0.35);
      ctx.save();
      ctx.globalAlpha = ik.alpha;
      ctx.fillStyle = '#E2E8F0';
      ctx.font = '800 26px Inter';
      ctx.fillText(`✓  ${it}`, rcx, ry + 485 + i * 52 + ik.dy);
      ctx.restore();
    });
  } else if (rightVisual === 'religion') {
    drawScales(rcx, ry + 225, 1.5, Math.sin(t * 1.6) * 0.06, C.goldBright);
    ctx.fillStyle = C.goldBright;
    ctx.font = '900 30px Inter';
    ctx.textAlign = 'center';
    ctx.fillText('SECULARISM = BASIC STRUCTURE', rcx, ry + 415);
    const rows = [
      'Art. 25: Individual Conscience & Practice',
      'Art. 26: Religious Denominations Manage Affairs',
      'Art. 27: No Tax to Promote Any Religion',
      'Art. 28: No Religious Instruction in Govt Schools',
    ];
    rows.forEach((rwTxt, i) => {
      const rk = slideIn(lt, 0.25 + i * 0.32, 0.35);
      ctx.save();
      ctx.globalAlpha = rk.alpha;
      ctx.fillStyle = '#D6E2F2';
      ctx.font = '800 23px Inter';
      ctx.fillText(rwTxt, rcx, ry + 472 + i * 48 + rk.dy);
      ctx.restore();
    });
  } else if (rightVisual === 'court') {
    drawSupremeCourt(rcx, ry + 195, 1.45, C.goldBright);
    ctx.fillStyle = C.white;
    ctx.font = '900 32px Inter';
    ctx.textAlign = 'center';
    ctx.fillText('SUPREME COURT GUARDIAN', rcx, ry + 415);
    ctx.fillStyle = '#C7D3E6';
    ctx.font = '800 24px Inter';
    ctx.fillText('Art. 32 = Direct Remedy in SC', rcx, ry + 470);
    ctx.fillText('Art. 226 = Broader Power in High Court', rcx, ry + 516);
    drawStamp('HEART & SOUL', rcx, ry + 595, C.crimson, -0.05, eo(seg(lt, 0.6, 1.1)));
  } else {
    // Default Scales + Constitution visual
    drawScales(rcx, ry + 230, 1.55, Math.sin(t * 1.5) * 0.08, C.goldBright);
    ctx.fillStyle = C.goldBright;
    ctx.font = '900 32px Inter';
    ctx.textAlign = 'center';
    ctx.fillText(cfg.visualTitle || 'RULE OF LAW', rcx, ry + 430);
    if (cfg.visualSub) {
      drawTextBlock(cfg.visualSub, rx + 64, ry + 485, rw - 128, { font: '800 25px Inter', color: '#D8E3F2', lineH: 36, maxLines: 4 });
    }
  }
}

export function drawComparisonMatrix(lt, d, t, cfg) {
  fillPaper(false);
  const { title, kicker, leftTitle, leftColor = C.emerald, leftItems = [], rightTitle, rightColor = C.cyan, rightItems = [], footer = '' } = cfg;

  badge(kicker || 'UPSC & CLAT MASTER MATRIX', 96, 130, { bg: C.navy, fg: C.goldBright, size: 22 });
  ctx.font = '900 48px Inter';
  ctx.fillStyle = C.navy;
  ctx.textAlign = 'left';
  ctx.textBaseline = 'alphabetic';
  ctx.fillText(title, 96, 204);

  const colW = 840, colH = 570;
  // Left column
  card(96, 245, colW, colH, { accentTop: leftColor, r: 24 });
  badge(leftTitle, 130, 295, { bg: leftColor, fg: C.white, size: 24, px: 22, py: 10 });
  leftItems.forEach((item, idx) => {
    const ik = slideIn(lt, 0.2 + idx * 0.28, 0.35);
    if (ik.alpha <= 0.01) return;
    const iy = 345 + idx * 82 + ik.dy;
    ctx.save();
    ctx.globalAlpha = ik.alpha;
    ctx.fillStyle = '#F3F6FA';
    rr(130, iy, colW - 68, 66, 12);
    ctx.fill();
    ctx.fillStyle = leftColor;
    ctx.font = '900 24px Inter';
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText(item.art, 150, iy + 34);
    ctx.fillStyle = C.ink;
    ctx.font = '800 22px Inter';
    ctx.fillText(item.desc, 336, iy + 34, colW - 266);
    ctx.restore();
  });

  // Right column
  card(984, 245, colW, colH, { accentTop: rightColor, r: 24 });
  badge(rightTitle, 1018, 295, { bg: rightColor, fg: C.white, size: 24, px: 22, py: 10 });
  rightItems.forEach((item, idx) => {
    const ik = slideIn(lt, 0.35 + idx * 0.28, 0.35);
    if (ik.alpha <= 0.01) return;
    const iy = 345 + idx * 82 + ik.dy;
    ctx.save();
    ctx.globalAlpha = ik.alpha;
    ctx.fillStyle = '#F3F6FA';
    rr(1018, iy, colW - 68, 66, 12);
    ctx.fill();
    ctx.fillStyle = rightColor;
    ctx.font = '900 24px Inter';
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillText(item.art, 1038, iy + 34);
    ctx.fillStyle = C.ink;
    ctx.font = '800 22px Inter';
    ctx.fillText(item.desc, 1224, iy + 34, colW - 266);
    ctx.restore();
  });

  if (footer) {
    card(96, 838, 1728, 92, { bg: C.navy, stroke: C.gold, lw: 3, r: 16, shadow: false });
    ctx.font = '900 27px Inter';
    ctx.fillStyle = C.goldBright;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(footer, W / 2, 885);
  }
}

export function drawWritsDeck(lt, d, t, cfg) {
  fillPaper(false);
  badge(cfg.kicker || 'ARTICLE 32 & 226 • CONSTITUTIONAL REMEDIES', 96, 130, { bg: C.navy, fg: C.goldBright, size: 22 });
  ctx.font = '900 48px Inter';
  ctx.fillStyle = C.navy;
  ctx.textAlign = 'left';
  ctx.textBaseline = 'alphabetic';
  ctx.fillText(cfg.title || '5 WRITS TO ENFORCE FUNDAMENTAL RIGHTS', 96, 204);

  const writs = cfg.writs || [];
  const cardW = 328, cardH = 490, gap = 22;
  writs.forEach((w, idx) => {
    const x = 96 + idx * (cardW + gap);
    const y = 260;
    const wk = slideIn(lt, w.at ?? idx * 0.3, 0.4);
    if (wk.alpha <= 0.01) return;
    ctx.save();
    ctx.globalAlpha = wk.alpha;
    ctx.translate(0, wk.dy);
    card(x, y, cardW, cardH, { accentTop: w.color || C.navy, r: 20 });
    badge(`WRIT #${idx + 1}`, x + 22, y + 48, { bg: w.color || C.navy, fg: C.white, size: 18, px: 14, py: 6 });
    drawTextBlock(w.name, x + 22, y + 92, cardW - 44, { font: '900 30px Inter', color: C.navy, lineH: 38, maxLines: 2 });
    drawTextBlock(w.latin, x + 22, y + 178, cardW - 44, { font: '800 21px Inter', color: w.color || C.cyan, lineH: 28, maxLines: 2 });
    drawTextBlock(w.meaning, x + 22, y + 252, cardW - 44, { font: '800 23px Inter', color: C.muted, lineH: 33, maxLines: 6 });
    ctx.restore();
  });

  if (cfg.footer && lt >= (cfg.footerAt ?? 1.4)) {
    const fk = eo(seg(lt, cfg.footerAt ?? 1.4, (cfg.footerAt ?? 1.4) + 0.4));
    ctx.save();
    ctx.globalAlpha = fk;
    card(96, 785, 1728, 138, { bg: '#FFF7DF', stroke: C.gold, lw: 4, r: 20, shadow: false });
    ctx.font = '900 26px Inter';
    ctx.fillStyle = C.navy;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(cfg.footer, W / 2, 855, 1640);
    ctx.restore();
  }
}

export function drawOutroCard(lt, d, t, cfg) {
  fillPaper(true);
  const k = eo(seg(lt, 0, 0.5));
  ctx.save();
  ctx.globalAlpha = k;
  ctx.translate(0, lerp(25, 0, k));

  badge('LEX INDIA • NEXT STEP', W / 2, 175, { bg: C.goldBright, fg: C.navy, size: 24, px: 28, py: 12, align: 'center' });
  ctx.font = '900 60px Inter';
  ctx.fillStyle = C.white;
  ctx.textAlign = 'center';
  ctx.fillText(cfg.title || 'Fundamental Rights = Your Constitutional Shield', W / 2, 275);

  // Related Short Card
  card(240, 355, 1440, 260, { bg: '#162947', stroke: C.goldBright, lw: 4, r: 26 });
  badge('WATCH RELATED SHORT ON LEX INDIA', 300, 412, { bg: C.crimson, fg: C.white, size: 20 });
  ctx.font = '900 42px Inter';
  ctx.fillStyle = C.goldBright;
  ctx.textAlign = 'left';
  ctx.fillText(cfg.relatedShort || 'Kesavananda Bharati v. State of Kerala (1973)', 300, 488);
  ctx.font = '800 27px Inter';
  ctx.fillStyle = '#D0DCF0';
  ctx.fillText('How a 13-Judge Bench locked Fundamental Rights inside the Basic Structure Doctrine!', 300, 548);

  // Next Episode Teaser + Subscribe
  card(240, 650, 1440, 190, { bg: 'rgba(255,255,255,0.08)', stroke: 'rgba(255,255,255,0.22)', lw: 2, r: 22, shadow: false });
  ctx.font = '900 32px Inter';
  ctx.fillStyle = C.white;
  ctx.textAlign = 'center';
  ctx.fillText(cfg.nextTeaser || 'Next Video: 5 Types of Writs (Article 32 vs 226) — Coming Wednesday!', W / 2, 718);
  ctx.font = '800 26px Inter';
  ctx.fillStyle = C.goldBright;
  ctx.fillText('Subscribe to @lexindiadaily • Save for UPSC / CLAT Revision', W / 2, 780);

  ctx.restore();
}

export function renderDynamicThumbnail(thumb = {}, cw = 1280, ch = 720) {
  ctx.save();
  ctx.scale(cw / W, ch / H);
  fillPaper(true);

  ctx.fillStyle = 'rgba(255, 212, 59, 0.14)';
  ctx.beginPath();
  ctx.moveTo(1120, 0); ctx.lineTo(W, 0); ctx.lineTo(W, H); ctx.lineTo(860, H);
  ctx.closePath();
  ctx.fill();

  badge(thumb.kicker || 'LEX INDIA • CONSTITUTIONAL GUIDE', 86, 108, { bg: C.crimson, fg: C.white, size: 28, px: 28, py: 14 });

  ctx.font = '900 108px Inter, sans-serif';
  ctx.fillStyle = C.goldBright;
  ctx.textAlign = 'left';
  ctx.textBaseline = 'top';
  ctx.fillText(thumb.line1 || 'INDIAN LAW', 86, 190, 980);
  ctx.fillStyle = C.white;
  ctx.fillText(thumb.line2 || 'EXPLAINED', 86, 315, 980);

  ctx.fillStyle = C.goldBright;
  rr(86, 465, 720, 120, 22);
  ctx.fill();
  ctx.fillStyle = C.navy;
  ctx.font = '900 60px Inter, sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(thumb.pill || 'COMPLETE BREAKDOWN', 446, 527, 680);

  badge(thumb.sub1 || 'CONSTITUTION • SUPREME COURT', 86, 680, { bg: 'rgba(255,255,255,0.15)', fg: C.white, size: 30, px: 26, py: 15 });
  const citW = badge(thumb.sub2 || 'CITIZENS & UPSC', 86, 790, { bg: C.emerald, fg: C.white, size: 30, px: 26, py: 15 });
  badge('LEX INDIA', 86 + citW + 22, 790, { bg: C.navyMid, fg: C.goldBright, size: 30, px: 26, py: 15 });

  drawConstitutionBook(1475, 360, 1.95, 0.25);
  drawScales(1245, 785, 1.32, -0.06, C.goldBright);
  drawShield(1690, 780, 1.32, C.crimson, String(thumb.shieldLabel || 'LAW').slice(0, 4));

  ctx.restore();
}
