// Data-driven Enclosed Indian Supreme Courtroom Drama shot engine for Cloud & Scheduled runs.
import * as THREE from 'three';
import { clamp, lerp, eio, eob } from './core/lib.js';
import { T as TIMING, L, Le } from './core/timing.js';
import { camera } from './core/engine.js';
import * as WD from './core/world.js';
import { Toon, PROPS } from './core/toon.js';
import { grandCourtroom, dossierCard, citationCard, verdictStamp } from './core/court.js';

const V3 = (x, y, z) => new THREE.Vector3(x, y, z);
const mix = (a, b, k) => a.clone().lerp(b, k);
const talk = (t, on = 1) => (on ? 0.25 + 0.75 * Math.abs(Math.sin(t * 13)) * (0.6 + 0.4 * Math.sin(t * 5.2)) : 0);
const blink = (t, off = 0) => (((t + off) % 3.2) < 0.12 ? 1 : 0);
const normW = (w) => String(w || '').toLowerCase().replace(/[^a-z0-9']+/g, '');

function safeWd(word, lineIdx, fallbackFrac = 0.28) {
  const n = normW(word);
  if (n) {
    const hit = TIMING.words.find((w) => w.line === lineIdx && normW(w.w).startsWith(n));
    if (hit) return hit.s;
  }
  const st = L(lineIdx);
  const en = Le(lineIdx);
  return st + Math.max(0.05, (en - st) * fallbackFrac);
}

function makeProp(spec, fallback = PROPS.book('LAW', 0)) {
  if (!spec || typeof spec !== 'object') return fallback;
  const k = spec.type || 'book';
  const lbl = String(spec.label || 'LAW').slice(0, 12);
  if (k === 'gavel') return PROPS.gavel;
  if (k === 'scales') return PROPS.scales;
  if (k === 'petition') return PROPS.petition(lbl);
  if (k === 'letter') return PROPS.letter(lbl);
  if (k === 'scroll') return PROPS.scroll(lbl);
  if (k === 'openBook') return PROPS.book(lbl, 1);
  if (k === 'sign') return PROPS.sign(lbl, '#F5EED8');
  return PROPS.book(lbl, 0);
}

const LOOKS_DEFAULT = {
  petFemale: { body: '#2C5C6E', hat: 'bun', hatCol: '#241B18', hairCol: '#241B18', neck: 'scarf', neckCol: '#D8A86E', extra: ['blush'] },
  petMale:   { body: '#3B4E6B', pattern: 'vest', patCol: '#26344A', hat: 'none', neck: 'collar', neckCol: '#FFFFFF', extra: ['mustache'] },
  advP:      { body: '#1A1E2E', pattern: 'vest', patCol: '#111421', hat: 'none', hairCol: '#2B2420', neck: 'advocate', extra: ['glasses', 'mustache'] },
  advR:      { body: '#1E2233', pattern: 'vest', patCol: '#121521', hat: 'none', neck: 'advocate', extra: ['monocle', 'mustache'] },
  cji:       { body: '#141724', pattern: 'vest', patCol: '#0D0F18', hat: 'none', neck: 'advocate', extra: ['glasses', 'mustache'], mustacheCol: '#E5E7EB' },
  judgeM:    { body: '#141724', pattern: 'vest', patCol: '#0D0F18', hat: 'none', neck: 'advocate', extra: ['glasses', 'mustache'], mustacheCol: '#E5E7EB' },
  judgeF:    { body: '#141724', pattern: 'vest', patCol: '#0D0F18', hat: 'bun', hatCol: '#D8DCE3', neck: 'advocate', extra: ['glasses', 'blush'] },
  judgeW:    { body: '#191D2C', pattern: 'vest', patCol: '#0E111B', hat: 'none', neck: 'advocate', extra: ['glasses'] },
};

const person = (look, opts) => new Toon({ ...look, extra: [...(look.extra || [])] }, opts);

export function buildShots(E, script) {
  const S = [], CUES = [];
  const add = (o) => (S.push(o), o);
  const cue = (t, type, o = {}) => CUES.push({ t: +Math.max(0, t).toFixed(3), type, ...o });
  const cut = (i) => (i === 0 ? 0 : L(i) - 0.05);
  const cam = camera(40);

  const LOOKS = {
    court: { bloom: 0.14, aperture: 0.0018, maxblur: 0.007, vignette: 0.30, warm: 0.04, sat: 1.08, exposure: 1.02 },
    home:  { bloom: 0.12, aperture: 0.0020, maxblur: 0.008, vignette: 0.36, warm: -0.02, sat: 0.92, exposure: 0.90 },
  };

  const shoot = (scene, people, from, to, at, at2, k, look, focus) => {
    const fov = look.fov || 44;
    if (cam.fov !== fov) { cam.fov = fov; cam.updateProjectionMatrix(); }
    cam.position.copy(mix(from, to, k));
    const tgt = at2 ? mix(at, at2, k) : at;
    cam.lookAt(tgt);
    people.forEach((p) => p.face(cam));
    E.render(scene, cam, { ...look, focus: focus ?? cam.position.distanceTo(tgt) });
  };

  const plan = script.courtPlan || {};
  const petKind = plan.petitionerGender === 'female' ? LOOKS_DEFAULT.petFemale : LOOKS_DEFAULT.petMale;
  const cjiLook = plan.cjiTurban ? { ...LOOKS_DEFAULT.cji, hat: 'turban', hatCol: '#EAECEF' } : LOOKS_DEFAULT.cji;

  // ── SET 1: Moody Night-Blinds Interior (strictly tight dispute flashbacks — zero carnival street) ──
  const nightWindow = WD.canvasTex('nightWin', 512, 512, (g, w, h) => {
    const gr = g.createLinearGradient(0, 0, 0, h);
    gr.addColorStop(0, '#141B2D'); gr.addColorStop(1, '#26324A');
    g.fillStyle = gr; g.fillRect(0, 0, w, h);
    g.fillStyle = 'rgba(255,215,150,0.08)'; g.fillRect(0, 0, w, h);
    g.fillStyle = '#1E2436';
    for (let y = 18; y < h; y += 36) g.fillRect(0, y, w, 10);
  });
  const HM = WD.interior(E, {
    wall: '#2C2A3B', motif: '#37344A', ceiling: '#8A7E72', floor: '#5A3A24',
    signText: null, view: nightWindow, picture: true, counterOn: false, litter: false, bulbs: true,
  });
  HM.sun.key.intensity = 1.35;
  const hmHero = person(petKind); HM.scene.add(hmHero.group);
  const hmAll = [hmHero];

  // ── SET 2: Enclosed Mahogany Supreme Courtroom Chamber ──
  const CT = grandCourtroom(E);
  const ctBench = Array.from({ length: 5 }, (_, i) => {
    const lk = i === 2 ? cjiLook : i === 4 ? LOOKS_DEFAULT.judgeW : LOOKS_DEFAULT.judgeM;
    const j = person(lk, { res: 1.4 });
    j.at((i - 2) * 0.62, CT.platformY, -7.05);
    CT.scene.add(j.group);
    return j;
  });
  const ctPet = person(petKind), ctAdvP = person(LOOKS_DEFAULT.advP), ctAdvR = person(LOOKS_DEFAULT.advR);
  [ctPet, ctAdvP, ctAdvR].forEach((p) => CT.scene.add(p.group));
  const ctAll = [...ctBench, ctPet, ctAdvP, ctAdvR];

  const resetCourt = (t, { gavelSwing = 0, gavelSlam = false, talkJudge = -1, tables = true, kathghara = false, benchMood = 'neutral', majorityFocus = false } = {}) => {
    CT.tableL.visible = tables;
    CT.tableR.visible = tables;
    CT.kathghara.visible = kathghara;
    ctBench.forEach((j, i) => {
      j.at((i - 2) * 0.62, CT.platformY, -7.05);
      const isCJI = i === 2;
      const isMaj = i === 1 || i === 3 || i === 4;
      let armR = [16, 10];
      if (isCJI && gavelSlam) {
        const drop = clamp(gavelSwing);
        armR = [lerp(136, 48, drop), lerp(35, 76, drop)];
      } else if (isCJI && gavelSwing > 0) {
        armR = [44 + Math.sin(t * 9) * 14, 72];
      }
      const st = {
        legs: 'sit',
        mood: majorityFocus && isMaj ? 'proud' : benchMood,
        talk: talkJudge === i ? talk(t) : 0,
        blink: blink(t, i * 0.42),
        armL: [16, 10],
        armR,
      };
      if (isCJI && (gavelSlam || gavelSwing > 0)) {
        st.holdR = PROPS.gavel;
        st.v = 'gv';
      }
      j.set(st);
    });
    ctPet.group.visible = ctAdvP.group.visible = ctAdvR.group.visible = false;
  };

  const linesCount = script.lines.length;
  const planShots = plan.shots || [];

  for (let i = 0; i < linesCount; i++) {
    const sh = planShots[i] || {};
    const st = cut(i);
    const kind = sh.preset || (i === 0 ? 'gavelOpen' : i === linesCount - 1 ? 'courtFinale' : 'barClash');
    const tw = safeWd(sh.triggerWord, i, 0.26);
    const tw2 = sh.triggerWord2 ? safeWd(sh.triggerWord2, i, 0.56) : tw + 0.45;
    const tag = (sh.tag || 'SUPREME COURT').slice(0, 34);
    const title = (sh.title || plan.caseShort || 'LANDMARK VERDICT').slice(0, 42);
    const sub = (sh.sub || '').slice(0, 56);
    const leftProp = makeProp(sh.leftProp || { type: 'petition', label: 'WRIT' });
    const rightProp = makeProp(sh.rightProp || { type: 'book', label: 'CONST.' });
    const stampTxt = (sh.stamp || 'HISTORIC VERDICT!').slice(0, 26);
    const leftCite = sh.leftCite || { code: 'ARTICLE 14', title: 'EQUALITY', detail: 'Fundamental Right' };
    const rightCite = sh.rightCite || { code: 'ARTICLE 21', title: 'DIGNITY', detail: 'Right to Life' };
    const theme = sh.theme === 'parchment' ? 'parchment' : 'navy';
    const uid = `s${i}`;

    if (kind === 'gavelOpen') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`, at: st, note: `court cold open: ${title}`,
        draw(lt, d, t, blit) {
          const k = eio(clamp(lt / d));
          resetCourt(t, { gavelSlam: true, gavelSwing: clamp(lt / 0.28), tables: true });
          ctAdvP.group.visible = true; ctAdvP.at(-0.92, 0, -4.25);
          ctAdvP.set({ mood: 'proud', armR: [24, 106], holdR: leftProp, armL: [108, 12], look: [0.3, 0], v: uid });
          shoot(CT.scene, ctAll, V3(0.3, 1.74, 0.55), V3(-0.15, 1.66, -0.35), V3(-0.2, 1.44, -5.2), null, k, { ...LOOKS.court, fov: 48 });
          blit();
          if (t > tw - 0.1) dossierCard(540, 355, tag, title, sub, { theme: 'navy', w: 780, h: 175, s: eob(clamp((t - tw + 0.1) / 0.22)) });
        },
      });
      cue(st + 0.08, 'slam', { gain: 0.95 }); cue(tw, 'thud', { gain: 0.7 });
    } else if (kind === 'moodyFlashback') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`, at: st, note: `moody flashback: ${title}`,
        draw(lt, d, t, blit) {
          const k = eio(clamp(lt / d));
          hmHero.at(0.05, 0, -3.18);
          hmHero.set({ mood: sh.mood || 'shock', sweat: 0.7, armR: [24, 106], holdR: leftProp, armL: [30, -30], blink: blink(t), v: uid });
          shoot(HM.scene, hmAll, V3(0.35, 1.66, 0.95), V3(0.0, 1.58, 0.15), V3(0, 1.38, -3.15), null, k, { ...LOOKS.home, fov: 44 });
          blit();
          if (sh.stamp && t > tw - 0.1) verdictStamp(540, 320, stampTxt, { col: '#C92A35', rot: -0.05, s: clamp((t - tw + 0.1) / 0.2), w: 620, h: 112 });
          else if (t > tw - 0.1) dossierCard(540, 285, tag, title, sub, { theme: 'parchment', w: 760, h: 175, s: eob(clamp((t - tw + 0.1) / 0.22)) });
        },
      });
      cue(st, 'whoosh', { gain: 0.45 }); cue(tw, sh.stamp ? 'stamp' : 'tock', { gain: 0.85 });
    } else if (kind === 'determinedResolve') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`, at: st, note: `resolve with writ petition: ${title}`,
        draw(lt, d, t, blit) {
          const k = eio(clamp(lt / d));
          hmHero.at(0.0, 0, -3.0);
          const raise = eob(clamp((t - tw + 0.2) / 0.3));
          hmHero.set({ mood: 'proud', armR: [lerp(36, 24, raise), lerp(-20, 106, raise)], holdR: leftProp, armL: [110, 14], v: uid });
          shoot(HM.scene, hmAll, V3(0.25, 1.58, 0.4), V3(0.0, 1.54, -0.35), V3(0, 1.38, -3.0), null, k, { ...LOOKS.home, fov: 42 });
          blit();
          if (t > tw - 0.1) dossierCard(540, 290, tag, title, sub, { theme: 'navy', w: 740, h: 165, s: eob(clamp((t - tw + 0.1) / 0.2)) });
        },
      });
      cue(st, 'whoosh', { gain: 0.5 }); cue(tw, 'thud', { gain: 0.85 });
    } else if (kind === 'courtEntrance') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`, at: st, note: `grand court reveal: ${title}`,
        draw(lt, d, t, blit) {
          const k = eio(clamp(lt / d));
          resetCourt(t, { tables: true });
          ctPet.group.visible = ctAdvP.group.visible = true;
          ctPet.at(-0.42, 0, lerp(-1.8, -3.2, k));
          ctAdvP.at(0.48, 0, lerp(-2.1, -3.4, k));
          ctPet.set({ mood: 'proud', legs: k < 0.9 ? 'walk' : 'stand', phase: t * 7.5, armR: [24, 106], holdR: leftProp, armL: [18, 12], v: uid + 'a' });
          ctAdvP.set({ mood: 'proud', legs: k < 0.9 ? 'walk' : 'stand', phase: t * 7.5 + 1, armR: [24, 106], holdR: rightProp, armL: [18, 12], v: uid + 'b' });
          shoot(CT.scene, ctAll, V3(0.0, 1.78, 1.35), V3(0.0, 1.68, 0.35), V3(0, 1.48, -5.8), null, k, { ...LOOKS.court, fov: 48 });
          blit();
          if (t > tw - 0.1) dossierCard(540, 515, tag, title, sub, { theme: 'navy', w: 760, h: 175, s: eob(clamp((t - tw + 0.1) / 0.22)) });
        },
      });
      cue(st, 'whoosh', { gain: 0.55 }); cue(tw, 'ding', { gain: 0.85 });
    } else if (kind === 'benchPan') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`, at: st, note: `bench spotlight: ${title}`,
        draw(lt, d, t, blit) {
          const k = eio(clamp(lt / d));
          resetCourt(t, { gavelSwing: 0.5, talkJudge: 2, tables: true });
          shoot(CT.scene, ctAll, V3(-0.65, 1.85, -2.35), V3(0.3, 1.8, -2.95), V3(0, 1.48, -7.05), null, k, { ...LOOKS.court, fov: 44 });
          blit();
          if (t > tw - 0.1) dossierCard(540, 290, tag, title, sub, { theme, w: 760, h: 175, s: eob(clamp((t - tw + 0.1) / 0.22)) });
        },
      });
      cue(st, 'whoosh', { gain: 0.45 }); cue(tw, 'thud', { gain: 0.75 });
    } else if (kind === 'benchWide') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`, at: st, note: `full 5-judge bench: ${title}`,
        draw(lt, d, t, blit) {
          const k = eio(clamp(lt / d));
          resetCourt(t, { tables: true });
          shoot(CT.scene, ctAll, V3(0.0, 1.95, 0.2), V3(0.0, 1.84, -0.75), V3(0, 1.52, -7.05), null, k, { ...LOOKS.court, fov: 50 });
          blit();
          if (t > tw - 0.1) dossierCard(540, 520, tag, title, sub, { theme: 'parchment', w: 800, h: 175, s: eob(clamp((t - tw + 0.1) / 0.22)) });
        },
      });
      cue(st, 'whoosh', { gain: 0.45 }); cue(tw, 'slam', { gain: 0.8 });
    } else if (kind === 'counselArgue') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`, at: st, note: `respondent plea: ${title}`,
        draw(lt, d, t, blit) {
          const k = eio(clamp(lt / d));
          resetCourt(t, { tables: true });
          ctAdvR.group.visible = true; ctAdvR.at(0.95, 0, -4.15);
          ctAdvR.set({ mood: 'smug', talk: talk(t), armL: [122 + Math.sin(t * 9) * 14, 14], armR: [24, 106], holdR: rightProp, look: [-0.3, 0], v: uid });
          shoot(CT.scene, ctAll, V3(0.35, 1.72, 0.2), V3(0.75, 1.65, -0.65), V3(0.65, 1.42, -4.5), null, k, { ...LOOKS.court, fov: 48 });
          blit();
          if (t > tw - 0.1) citationCard(540, 345, tag, title, sub, { accent: '#D8AB40', w: 500, h: 175, s: eob(clamp((t - tw + 0.1) / 0.2)) });
        },
      });
      cue(st, 'whoosh', { gain: 0.45 }); cue(tw, 'thud', { gain: 0.75 });
    } else if (kind === 'kathgharaRebuttal') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`, at: st, note: `kathghara witness & counsel: ${title}`,
        draw(lt, d, t, blit) {
          const k = eio(clamp(lt / d));
          resetCourt(t, { tables: false, kathghara: true });
          CT.tableR.visible = true;
          ctPet.group.visible = ctAdvP.group.visible = true;
          ctPet.at(-1.15, 0, -3.65); ctAdvP.at(0.1, 0, -4.1);
          ctPet.set({ mood: 'proud', armL: [18, 12], armR: [18, 12], look: [0.5, 0], blink: blink(t) });
          ctAdvP.set({ mood: 'angry', talk: talk(t), armR: [122 + Math.sin(t * 10) * 10, 6], armL: [24, 106], holdL: leftProp, look: [0.2, 0.2], v: uid });
          shoot(CT.scene, ctAll, V3(-0.85, 1.72, 0.95), V3(-0.35, 1.64, 0.25), V3(-0.45, 1.4, -4.2), null, k, { ...LOOKS.court, fov: 48 });
          blit();
          if (t > tw - 0.1) dossierCard(540, 345, tag, title, sub, { theme: 'navy', w: 760, h: 165, s: eob(clamp((t - tw + 0.1) / 0.2)) });
        },
      });
      cue(st, 'whoosh', { gain: 0.45 }); cue(tw, 'tock', { gain: 0.8 });
    } else if (kind === 'constitutionCite') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`, at: st, note: `constitutional articles: ${leftCite.code} & ${rightCite.code}`,
        draw(lt, d, t, blit) {
          const k = eio(clamp(lt / d));
          resetCourt(t, { tables: true });
          ctAdvP.group.visible = true; ctAdvP.at(-0.25, 0, -4.25);
          ctAdvP.set({ mood: 'proud', armR: [24, 106], holdR: PROPS.book('CONST.', 1), armL: [120, 14], talk: talk(t), v: uid });
          shoot(CT.scene, ctAll, V3(-0.05, 1.7, 0.55), V3(-0.35, 1.62, -0.25), V3(-0.15, 1.44, -4.8), null, k, { ...LOOKS.court, fov: 48 });
          blit();
          if (t > tw - 0.08) citationCard(265, 345, leftCite.code, leftCite.title, leftCite.detail, { accent: '#D8AB40', w: 380, h: 170, s: eob(clamp((t - tw + 0.08) / 0.18)) });
          if (t > tw2 - 0.08) citationCard(815, 345, rightCite.code, rightCite.title, rightCite.detail, { accent: '#3B82F6', w: 380, h: 170, s: eob(clamp((t - tw2 + 0.08) / 0.18)) });
        },
      });
      cue(st, 'whoosh', { gain: 0.45 }); cue(tw, 'ding', { gain: 0.8 }); cue(tw2, 'ding', { gain: 0.85 });
    } else if (kind === 'benchQuestions') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`, at: st, note: `bench scrutiny: ${title}`,
        draw(lt, d, t, blit) {
          const k = eio(clamp(lt / d));
          resetCourt(t, { benchMood: 'neutral', tables: true, talkJudge: 2 });
          shoot(CT.scene, ctAll, V3(0.3, 1.65, -2.0), V3(-0.15, 1.62, -2.85), V3(0, 1.5, -7.05), null, k, { ...LOOKS.court, fov: 46 });
          blit();
          if (t > tw - 0.1) dossierCard(540, 515, tag, title, sub, { theme: 'navy', w: 760, h: 175, s: eob(clamp((t - tw + 0.1) / 0.22)) });
        },
      });
      cue(st, 'whoosh', { gain: 0.45 }); cue(tw, 'tock', { gain: 0.85 });
    } else if (kind === 'benchSplit') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`, at: st, note: `bench tension split: ${leftCite.title} vs ${rightCite.title}`,
        draw(lt, d, t, blit) {
          const k = eio(clamp(lt / d));
          resetCourt(t, { tables: false });
          shoot(CT.scene, ctAll, V3(0, 1.85, 0.1), V3(0, 1.78, -0.7), V3(0, 1.5, -7.05), null, k, { ...LOOKS.court, fov: 50 });
          blit();
          if (t > tw - 0.08) citationCard(265, 505, leftCite.code, leftCite.title, leftCite.detail, { accent: '#94A3B8', w: 400, h: 170, s: eob(clamp((t - tw + 0.08) / 0.18)) });
          if (t > tw2 - 0.08) citationCard(815, 505, rightCite.code, rightCite.title, rightCite.detail, { accent: '#E2B33C', w: 400, h: 170, s: eob(clamp((t - tw2 + 0.08) / 0.18)) });
        },
      });
      cue(st, 'whoosh', { gain: 0.45 }); cue(st + 0.25, 'heartbeat', { gain: 0.95 }); cue(tw, 'tock', { gain: 0.75 }); cue(tw2, 'heartbeat', { gain: 0.95 });
    } else if (kind === 'benchMajority') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`, at: st, note: `majority judges ruling: ${title}`,
        draw(lt, d, t, blit) {
          const k = eio(clamp(lt / d));
          resetCourt(t, { majorityFocus: true, talkJudge: 1, tables: true });
          shoot(CT.scene, ctAll, V3(-0.2, 1.82, -1.35), V3(0.35, 1.75, -2.25), V3(0.45, 1.5, -7.05), null, k, { ...LOOKS.court, fov: 48 });
          blit();
          if (t > tw - 0.1) dossierCard(540, 335, tag, title, sub, { theme: 'parchment', w: 780, h: 175, s: eob(clamp((t - tw + 0.1) / 0.2)) });
        },
      });
      cue(st, 'whoosh', { gain: 0.45 }); cue(tw, 'ding', { gain: 0.85 });
    } else if (kind === 'gavelVerdict') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`, at: st, note: `gavel slam verdict: ${stampTxt}`,
        draw(lt, d, t, blit) {
          const k = eio(clamp(lt / d));
          const slamP = clamp((t - tw + 0.15) / 0.25);
          resetCourt(t, { gavelSlam: true, gavelSwing: slamP, benchMood: 'proud', tables: true });
          shoot(CT.scene, ctAll, V3(0.1, 1.82, -1.0), V3(0, 1.74, -2.1), V3(0, 1.48, -7.05), null, k, { ...LOOKS.court, fov: 48 });
          blit();
          if (t > tw - 0.08) {
            verdictStamp(540, 285, stampTxt, { col: '#C92A35', rot: -0.05, s: clamp((t - tw + 0.08) / 0.2), w: 640, h: 110 });
            dossierCard(540, 515, tag, title, sub, { theme: 'navy', w: 780, h: 165, s: eob(clamp((t - tw - 0.1) / 0.22)) });
          }
        },
      });
      cue(st, 'whoosh', { gain: 0.5 }); cue(tw, 'slam', { gain: 1.0 }); cue(tw + 0.12, 'stamp', { gain: 0.95 });
    } else if (kind === 'legacyDual') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`, at: st, note: `legacy progression: ${leftCite.title} -> ${rightCite.title}`,
        draw(lt, d, t, blit) {
          const k = eio(clamp(lt / d));
          resetCourt(t, { benchMood: 'proud', tables: true });
          ctAdvP.group.visible = ctPet.group.visible = true;
          ctAdvP.at(-0.55, 0, -3.65); ctPet.at(0.55, 0, -3.65);
          ctAdvP.set({ mood: 'proud', armR: [24, 106], holdR: leftProp, armL: [32, 16], v: uid + 'a' });
          ctPet.set({ mood: 'happy', armL: [24, 106], holdL: rightProp, armR: [18, 12], v: uid + 'b' });
          shoot(CT.scene, ctAll, V3(0.25, 1.72, 0.55), V3(-0.05, 1.65, -0.25), V3(0, 1.4, -5.0), null, k, { ...LOOKS.court, fov: 46 });
          blit();
          if (t > tw - 0.1) citationCard(275, 505, leftCite.code, leftCite.title, leftCite.detail, { accent: '#C92A35', w: 380, h: 170, s: eob(clamp((t - tw + 0.1) / 0.2)) });
          if (t > tw2 - 0.1) citationCard(805, 505, rightCite.code, rightCite.title, rightCite.detail, { accent: '#2E8A5A', w: 380, h: 170, s: eob(clamp((t - tw2 + 0.1) / 0.2)) });
        },
      });
      cue(st, 'whoosh', { gain: 0.45 }); cue(tw, 'slam', { gain: 0.85 }); cue(tw2, 'ding', { gain: 0.9 });
    } else if (kind === 'courtFinale') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`, at: st, note: `dignified court finale: ${title}`,
        draw(lt, d, t, blit) {
          const k = eio(clamp(lt / d));
          resetCourt(t, { benchMood: 'proud', tables: true });
          ctPet.group.visible = ctAdvP.group.visible = true;
          ctPet.at(-0.42, 0, -3.25); ctAdvP.at(0.55, 0, -3.45);
          ctPet.set({ mood: 'proud', armR: [24, 106], holdR: PROPS.scales, armL: [18, 12], blink: blink(t), v: uid + 'a' });
          ctAdvP.set({ mood: 'proud', armL: [24, 106], holdL: PROPS.book('CONST.', 0), armR: [18, 12], blink: blink(t, 0.7), v: uid + 'b' });
          shoot(CT.scene, ctAll, V3(0.0, 1.62, 0.15), V3(0.0, 1.78, 1.35), V3(0, 1.48, -5.6), null, k, { ...LOOKS.court, fov: 46 });
          blit();
          if (t > tw - 0.15) dossierCard(540, 550, tag, title, sub, { theme: 'navy', w: 800, h: 165, s: eob(clamp((t - tw + 0.15) / 0.24)) });
        },
      });
      cue(st, 'whoosh', { gain: 0.45 }); cue(tw, 'ding', { gain: 0.9 }); cue(st + 2.6, 'slam', { gain: 0.75 });
    } else {
      // barClash default
      add({
        id: `S${String(i + 1).padStart(2, '0')}`, at: st, note: `courtroom showdown: ${title}`,
        draw(lt, d, t, blit) {
          const k = eio(clamp(lt / d));
          resetCourt(t, { tables: true });
          ctAdvP.group.visible = ctAdvR.group.visible = true;
          ctAdvP.at(-0.88, 0, -4.15); ctAdvR.at(0.88, 0, -4.15);
          ctAdvP.set({ mood: 'proud', armR: [115, 16], armL: [24, 106], holdL: leftProp, look: [0.8, 0], v: uid + 'a' });
          ctAdvR.set({ mood: 'smug', armL: [115, 16], armR: [24, 106], holdR: rightProp, look: [-0.8, 0], v: uid + 'b' });
          shoot(CT.scene, ctAll, V3(0.0, 1.88, 1.85), V3(0.0, 1.72, 0.85), V3(0, 1.42, -4.5), null, k, { ...LOOKS.court, fov: 50 });
          blit();
          if (t > tw - 0.12) dossierCard(540, 515, tag, title, sub, { theme, w: 760, h: 170, s: eob(clamp((t - tw + 0.12) / 0.22)) });
        },
      });
      cue(st, 'whoosh', { gain: 0.5 }); cue(tw, 'thud', { gain: 0.85 });
    }
  }

  return { shots: S, cues: CUES };
}
