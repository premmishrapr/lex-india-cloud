// Declarative JSON-to-Shots converter: renders any topic's plan.json safely without LLM code generation.
import { C } from './lib.js';
import { L, T } from './timing.js';
import {
  drawTitleHero, drawChapterSplash, drawPillarFlow, drawSixRights,
  drawArticleSplit, drawComparisonMatrix, drawWritsDeck, drawOutroCard,
} from './visuals.js';

const COLOR_MAP = {
  navy: C.navy,
  cyan: C.cyan,
  crimson: C.crimson,
  emerald: C.emerald,
  saffron: C.saffron,
  gold: C.gold,
};

const col = (name, fallback = C.navy) => COLOR_MAP[String(name || '').toLowerCase()] || fallback;

function mapRelTime(offsetSpec, st) {
  if (offsetSpec == null) return 0.25;
  if (typeof offsetSpec === 'number') return offsetSpec;
  if (typeof offsetSpec === 'object' && offsetSpec.line != null) {
    const idx = Math.min(T.lines.length - 1, Math.max(0, Number(offsetSpec.line)));
    return Math.max(0.15, L(idx) - st + Number(offsetSpec.delta || 0));
  }
  return 0.25;
}

export function buildShotsFromPlan(plan) {
  const S = [], CUES = [];
  const add = (o) => (S.push(o), o);
  const cue = (t, type, o = {}) => CUES.push({ t: +Math.max(0, t).toFixed(3), type, ...o });
  const maxLine = T.lines.length - 1;
  const cut = (lineIdx) => {
    const idx = Math.min(maxLine, Math.max(0, Number(lineIdx || 0)));
    return idx === 0 ? 0 : Math.max(0, L(idx) - 0.12);
  };

  (plan.scenes || []).forEach((sc, i) => {
    const st = i === 0 ? 0 : cut(sc.startLine);
    const id = sc.id || `S${String(i + 1).padStart(2, '0')}`;
    const tag = sc.tag || 'LEX INDIA';
    const note = sc.note || sc.layout || 'scene';
    const p = sc.props || {};

    if (sc.layout === 'titleHero') {
      add({ id, at: st, tag, note, draw: (lt, d, t) => drawTitleHero(lt, d, t, p) });
      cue(st + 0.15, 'ding');
    } else if (sc.layout === 'chapterSplash') {
      add({ id, at: st, tag, note, draw: (lt, d, t) => drawChapterSplash(lt, d, t, p) });
      cue(st, 'ding');
    } else if (sc.layout === 'pillarFlow') {
      add({
        id, at: st, tag, note,
        draw: (lt, d, t) => drawPillarFlow(lt, d, t, {
          ...p,
          nodes: (p.nodes || []).map((n, ni) => ({
            ...n,
            at: n.at ?? Math.min(4.5, ni * 0.65),
            highlightAt: n.highlightAt != null ? n.highlightAt : Math.min(5.0, ni * 0.65 + 0.2),
            color: col(n.color, C.navy),
          })),
          verdict: p.verdict ? {
            ...p.verdict,
            at: mapRelTime(p.verdict.at ?? 1.8, st),
            bg: col(p.verdict.bg, C.navy),
            fg: col(p.verdict.fg, C.goldBright) === C.gold ? C.goldBright : (p.verdict.fg || C.white),
          } : null,
        }),
      });
      cue(st, 'whoosh');
    } else if (sc.layout === 'sixRights') {
      add({
        id, at: st, tag, note,
        draw: (lt, d, t) => drawSixRights(lt, d, t, {
          ...p,
          items: (p.items || []).map((it, idx) => ({ ...it, at: idx * 0.22, color: col(it.color, C.navy) })),
          activeIdx: p.cycleActive ? Math.min(Math.max(0, (p.items || []).length - 1), Math.floor((lt / Math.max(2, d)) * (p.items || []).length)) : (p.activeIdx ?? -1),
          strikeSeventh: p.strikeSeventh ? { at: p.strikeSeventh.at ?? 1.5 } : false,
        }),
      });
      cue(st, 'whoosh');
    } else if (sc.layout === 'articleSplit') {
      add({
        id, at: st, tag, note,
        draw: (lt, d, t) => drawArticleSplit(lt, d, t, {
          ...p,
          accent: col(p.accent, C.navy),
          points: (p.points || []).map((pt, pi) => ({ ...pt, at: pt.at ?? pi * 0.65 })),
          caseBox: p.caseBox ? { ...p.caseBox, at: p.caseBox.at ?? 1.4 } : null,
        }),
      });
      cue(st, 'whoosh');
    } else if (sc.layout === 'comparisonMatrix') {
      add({
        id, at: st, tag, note,
        draw: (lt, d, t) => drawComparisonMatrix(lt, d, t, {
          ...p,
          leftColor: col(p.leftColor, C.emerald),
          rightColor: col(p.rightColor, C.cyan),
        }),
      });
      cue(st, 'whoosh');
    } else if (sc.layout === 'writsDeck') {
      add({
        id, at: st, tag, note,
        draw: (lt, d, t) => drawWritsDeck(lt, d, t, {
          ...p,
          writs: (p.writs || []).map((w, wi) => ({ ...w, at: w.at ?? wi * 0.5, color: col(w.color, C.navy) })),
          footerAt: p.footerAt ?? 1.6,
        }),
      });
      cue(st, 'whoosh');
      cue(st + 1.8, 'stamp');
    } else if (sc.layout === 'outroCard') {
      add({ id, at: st, tag, note, draw: (lt, d, t) => drawOutroCard(lt, d, t, p) });
      cue(st, 'sparkle');
    }
  });

  return { shots: S, cues: CUES };
}
