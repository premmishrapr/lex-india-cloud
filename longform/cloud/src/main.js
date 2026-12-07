// Boot module for Cloud Declarative Long-Form Video Engine
import { W, H, setCtx, ctx, clamp } from './lib.js';
import { T, loadTiming } from './timing.js';
import { buildCaptions, drawCaption, captionList } from './captions.js';
import { drawHUD } from './hud.js';
import { renderDynamicThumbnail } from './visuals.js';
import { buildShotsFromPlan } from './shots_from_plan.js';

const cv = document.getElementById('cv');
setCtx(cv.getContext('2d'));
const OP = (window.OP = { ready: false });

function draw(t) {
  t = clamp(t, 0, T.dur - 1e-4);
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = 1;
  ctx.letterSpacing = '0px';

  const S = OP._shots;
  let i = S.length - 1;
  while (i > 0 && S[i].at > t) i--;
  const sh = S[i];
  const end = i < S.length - 1 ? S[i + 1].at : T.dur;
  const d = end - sh.at;
  const lt = t - sh.at;

  ctx.save();
  sh.draw(lt, d, t);
  ctx.restore();

  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = 1;
  ctx.letterSpacing = '0px';

  if (!sh.noHud) drawHUD(t, T.dur, T.lines, OP._chapters, sh.tag || 'LEX INDIA');
  drawCaption(t);

  const fade = Math.min(clamp(t / 0.35), clamp((T.dur - t) / 0.5));
  if (fade < 1) {
    ctx.fillStyle = '#0B111E';
    ctx.globalAlpha = 1 - fade;
    ctx.fillRect(0, 0, W, H);
    ctx.globalAlpha = 1;
  }
}

(async () => {
  try {
    await document.fonts.load('900 72px Inter');
    await document.fonts.load('800 36px Inter');
    const q = new URLSearchParams(location.search);
    const plan = await (await fetch('plan.json', { cache: 'no-store' })).json();

    if (q.has('thumb')) {
      cv.width = 1280;
      cv.height = 720;
      renderDynamicThumbnail(plan.thumbnail || {}, 1280, 720);
      OP.thumbDataUrl = () => cv.toDataURL('image/png');
      OP.duration = () => 1;
      OP.ready = true;
      return;
    }

    const script = await (await fetch('script.json', { cache: 'no-store' })).json();
    await loadTiming();
    buildCaptions(script);
    const { shots, cues } = buildShotsFromPlan(plan);
    shots.sort((a, b) => a.at - b.at);
    OP._shots = shots;
    OP._chapters = plan.chapters || [];
    OP.script = script;
    OP.duration = () => T.dur;
    OP.draw = draw;
    OP.frame = (t, qual = 0.90) => { draw(t); return cv.toDataURL('image/jpeg', qual); };
    OP.shots = () => shots.map((s, idx) => ({
      id: s.id,
      at: +s.at.toFixed(3),
      end: +(idx < shots.length - 1 ? shots[idx + 1].at : T.dur).toFixed(3),
      note: s.note || '',
    }));
    OP.captions = () => captionList().map((c) => ({
      s: +c.s.toFixed(3),
      e: +c.e.toFixed(3),
      text: c.words.map((w) => (w.hi ? '*' : '') + w.txt).join(' '),
    }));
    OP.cues = () => cues.slice().sort((a, b) => a.t - b.t);
    OP.ready = true;
  } catch (e) {
    OP.bootError = String((e && e.stack) || e);
    console.error(e);
  }
})();
