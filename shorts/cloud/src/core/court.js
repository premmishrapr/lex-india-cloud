// Enclosed Indian Supreme Courtroom 3D architecture + sleek Navy-Gold legal dossiers & judicial rubber stamps.
import * as THREE from 'three';
import { ctx, lerp, eo } from './lib.js';
import * as WD from './world.js';

const INK = '#151828';
const box = (w, h, d, m, x, y, z, p) => {
  const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m);
  b.position.set(x, y, z); b.castShadow = b.receiveShadow = true; p.add(b); return b;
};
const cyl = (r1, r2, h, m, x, y, z, p, seg = 16) => {
  const c = new THREE.Mesh(new THREE.CylinderGeometry(r1, r2, h, seg), m);
  c.position.set(x, y, z); c.castShadow = c.receiveShadow = true; p.add(c); return c;
};

/** Enclosed, dignified Indian Supreme Court chamber (NO street windows behind judges). */
export function grandCourtroom(E) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#141016');
  scene.environment = E.envMap;
  scene.environmentIntensity = 0.25;

  const w = 12.0, depth = 10.0, h = 5.4;
  const darkWood = WD.mat({ map: WD.T.planks('#4A2816', [2.5, 1.5]), roughness: 0.72 });
  const richWood = WD.mat({ map: WD.T.planks('#63371D', [2, 1]), roughness: 0.65 });
  const trimWood = WD.mat({ color: '#331A0D', roughness: 0.65 });
  const floorMat = WD.mat({ map: WD.T.planks('#734627', [4, 4]), roughness: 0.62 });
  const sandstone = WD.mat({ map: WD.T.wallpaper('#D7C7AB', '#C9B596', [3, 2]), roughness: 0.85 });
  const marble = WD.mat({ color: '#E8DEC8', roughness: 0.55 });
  const burgundy = WD.mat({ map: WD.T.wallpaper('#5D1720', '#4A1017', [1.5, 3]), roughness: 0.9 });
  const brass = WD.mat({ color: '#D8AB40', roughness: 0.28, metalness: 0.78 });
  const feltGreen = WD.mat({ map: WD.T.felt('#1A4A36'), roughness: 0.92 });
  const carpetMat = WD.mat({ map: WD.T.felt('#681922'), roughness: 0.95 });

  // Hardwood floor + centered deep crimson runner aisle
  const fl = new THREE.Mesh(new THREE.PlaneGeometry(w, depth + 3), floorMat);
  fl.rotation.x = -Math.PI / 2; fl.position.z = -depth / 2 + 1; fl.receiveShadow = true; scene.add(fl);
  box(2.5, 0.014, depth - 1.2, carpetMat, 0, 0.007, -depth / 2 + 1.2, scene);

  // Enclosed back wall: rich upper sandstone masonry + tall mahogany wood paneling + ceiling coffer
  box(w, h - 2.4, 0.25, sandstone, 0, 2.4 + (h - 2.4) / 2, -depth, scene);
  box(w, 2.4, 0.3, darkWood, 0, 1.2, -depth + 0.04, scene);
  box(w, 0.16, 0.36, trimWood, 0, 2.42, -depth + 0.08, scene);
  box(w, 0.35, 0.4, trimWood, 0, h - 0.17, -depth + 0.1, scene);

  // Coffered timber ceiling
  box(w, 0.25, depth + 3, trimWood, 0, h + 0.12, -depth / 2 + 1, scene);
  [-1.5, -4.5, -7.5].forEach((zz) => box(w, 0.28, 0.32, darkWood, 0, h - 0.14, zz, scene));

  // Side walls (mahogany paneling + upper courtroom gallery arch feel)
  [-1, 1].forEach((s) => {
    box(0.25, h, depth + 3, sandstone, s * w / 2, h / 2, -depth / 2 + 1, scene);
    box(0.3, 2.4, depth + 3, darkWood, s * (w / 2 - 0.04), 1.2, -depth / 2 + 1, scene);
    // Clerestory frosted courtroom arched windows high up on side walls (cool soft blue light)
    [-2.5, -5.2, -7.9].forEach((zz) => {
      box(0.08, 1.7, 1.35, trimWood, s * (w / 2 - 0.16), 3.65, zz, scene);
      const pane = new THREE.Mesh(
        new THREE.BoxGeometry(0.05, 1.5, 1.15),
        new THREE.MeshBasicMaterial({ color: '#9AB8DA' })
      );
      pane.position.set(s * (w / 2 - 0.18), 3.65, zz);
      scene.add(pane);
    });
  });

  // Grand marble columns & dark burgundy drapes behind Supreme Court Bench
  [-4.6, -2.55, 2.55, 4.6].forEach((x) => {
    cyl(0.24, 0.27, h - 0.35, marble, x, (h - 0.35) / 2, -depth + 0.34, scene, 18);
    box(0.68, 0.22, 0.68, marble, x, 0.11, -depth + 0.34, scene);
    box(0.68, 0.22, 0.68, marble, x, h - 0.44, -depth + 0.34, scene);
  });
  [-1.85, 0, 1.85].forEach((dx, idx) => {
    const bw = idx === 1 ? 1.55 : 0.95;
    box(bw, 4.4, 0.12, burgundy, dx, 2.4, -depth + 0.22, scene);
  });

  // Engraved "SUPREME COURT OF INDIA" plaque at top center
  const sb = WD.signBoard('SUPREME COURT OF INDIA', { w: 4.5, h: 0.56, bg: '#2B1117', fg: '#EFC95E' });
  sb.position.set(0, 4.42, -depth + 0.34);
  scene.add(sb);

  // 3D Sculpted Brass Scales of Justice centered behind Chief Justice
  const scales = new THREE.Group();
  scales.position.set(0, 3.22, -depth + 0.36);
  cyl(0.04, 0.05, 0.85, brass, 0, 0.02, 0, scales);
  cyl(0.18, 0.22, 0.08, brass, 0, -0.4, 0, scales);
  const beam = box(1.25, 0.05, 0.05, brass, 0, 0.36, 0, scales);
  beam.rotation.z = 0.04;
  [-0.56, 0.56].forEach((sx, i) => {
    const dropY = i === 0 ? -0.14 : -0.06;
    cyl(0.012, 0.012, 0.48, brass, sx, 0.36 + dropY - 0.22, 0, scales, 8);
    cyl(0.22, 0.14, 0.06, brass, sx, 0.36 + dropY - 0.46, 0, scales, 16);
  });
  scene.add(scales);

  // 3-Tier Elevated Judge Dais (top floor = 0.55) + Bench Desk (top y = 1.16)
  box(9.2, 0.28, 3.2, trimWood, 0, 0.14, -7.45, scene);
  box(8.8, 0.27, 2.7, darkWood, 0, 0.415, -7.45, scene);
  // Bench front wall & green felt desk surface
  box(8.4, 0.62, 0.48, richWood, 0, 0.85, -6.28, scene);
  box(8.56, 0.08, 0.58, trimWood, 0, 1.18, -6.28, scene);
  box(8.2, 0.02, 0.46, feltGreen, 0, 1.225, -6.28, scene);

  // Stacked AIR / SCC Law Books & Green Banker's Lamps on Judge Bench
  const bookCols = ['#7D1E24', '#1B4332', '#263859', '#5A3A1E'];
  [-3.45, 3.45].forEach((bx, side) => {
    for (let k = 0; k < 4; k++) {
      box(0.42, 0.085, 0.28, WD.mat({ color: bookCols[(k + side) % 4] }), bx, 1.26 + k * 0.085, -6.26, scene);
    }
  });
  [-2.25, 2.25].forEach((lx) => {
    cyl(0.09, 0.11, 0.04, brass, lx, 1.24, -6.2, scene);
    cyl(0.018, 0.018, 0.26, brass, lx, 1.38, -6.2, scene);
    box(0.24, 0.1, 0.14, WD.mat({ color: '#1A6B4A', emissive: '#144D34', emissiveIntensity: 0.4 }), lx, 1.52, -6.2, scene);
  });
  // Gavel sound block at center front of Chief Justice bench
  cyl(0.14, 0.16, 0.06, darkWood, 0, 1.25, -6.16, scene, 18);

  // Wooden Witness Box (Kathghara) on left mid-court
  const kathghara = new THREE.Group();
  kathghara.position.set(-1.15, 0, -3.6);
  box(1.15, 0.92, 0.1, darkWood, 0, 0.46, 0.45, kathghara);
  box(0.1, 0.92, 0.95, darkWood, -0.52, 0.46, 0, kathghara);
  box(0.1, 0.92, 0.95, darkWood, 0.52, 0.46, 0, kathghara);
  box(1.24, 0.08, 0.18, brass, 0, 0.94, 0.45, kathghara);
  scene.add(kathghara);

  // Opposing Advocate Bar Tables (Petitioner Left & Respondent Right)
  const makeBarTable = (x, z) => {
    const g = new THREE.Group();
    g.position.set(x, 0, z);
    box(1.85, 0.86, 0.62, richWood, 0, 0.43, 0, g);
    box(1.94, 0.06, 0.7, trimWood, 0, 0.88, 0, g);
    box(1.75, 0.02, 0.56, feltGreen, 0, 0.915, 0, g);
    // Brass mic stand + closed law volume
    cyl(0.014, 0.014, 0.24, brass, 0.35, 1.03, 0.12, g, 8);
    box(0.32, 0.07, 0.24, WD.mat({ color: '#7D1E24' }), -0.45, 0.95, 0.04, g);
    scene.add(g);
    return g;
  };
  const tableL = makeBarTable(-1.05, -3.65);
  const tableR = makeBarTable(1.05, -3.65);
  kathghara.visible = false;

  // Background courtroom gallery pews (far sides so foreground stays open)
  [-3.8, 3.8].forEach((gx) => {
    [-4.6, -3.4].forEach((gz) => {
      box(2.2, 0.52, 0.46, trimWood, gx, 0.26, gz, scene);
      box(2.2, 0.36, 0.1, darkWood, gx, 0.66, gz - 0.18, scene);
    });
  });

  // Dramatic courtroom spotlight rig: warm focused key light onto bench & counsel + cool clerestory hemi
  const sun = new THREE.DirectionalLight('#FFD9AE', 2.8);
  sun.position.set(2.5, 6.2, 1.5);
  sun.target.position.set(0, 1.0, -5.0);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -7, right: 7, top: 7, bottom: -7, near: 0.5, far: 25 });
  sun.shadow.bias = -0.0005;
  sun.shadow.radius = 4;
  scene.add(sun, sun.target);
  scene.add(new THREE.HemisphereLight('#C6D6EC', '#3A2116', 0.92));

  const benchSpot = new THREE.PointLight('#FFE2B3', 9, 13, 1.4);
  benchSpot.position.set(0, 4.4, -5.2);
  scene.add(benchSpot);

  const floorSpot = new THREE.PointLight('#FFD7A4', 6.5, 10, 1.5);
  floorSpot.position.set(0, 3.9, -2.5);
  scene.add(floorSpot);

  return { scene, sun: { key: sun }, benchSpot, floorSpot, scales, kathghara, tableL, tableR, platformY: 0.55 };
}

function fitText(txt, maxW, startSize, weight = 900) {
  let fs = startSize;
  ctx.font = `${weight} ${fs}px Inter`;
  while (ctx.measureText(txt).width > maxW && fs > 18) {
    fs -= 2;
    ctx.font = `${weight} ${fs}px Inter`;
  }
  return fs;
}

/** Sleek Navy-Gold Supreme Court Dossier Overlay (stay within y = 180..580 above y=1340 captions). */
export function dossierCard(x, y, tag, title, sub = '', { theme = 'navy', w = 780, h = 195, rot = 0, s = 1 } = {}) {
  if (s <= 0.01) return;
  const pal = theme === 'parchment'
    ? { bg: '#F5EED8', border: '#2D1A12', inner: '#C99B3B', tagBg: '#8B1E24', tagCol: '#FFFDF4', titleCol: '#151828', subCol: '#43382E' }
    : { bg: '#111728', border: '#E2B33C', inner: '#6B5220', tagBg: '#C99B3B', tagCol: '#111728', titleCol: '#FFF9E8', subCol: '#C9D2E6' };
  ctx.save();
  ctx.translate(x, y); ctx.rotate(rot); ctx.scale(s, s);
  ctx.fillStyle = 'rgba(8,10,18,0.45)';
  ctx.beginPath(); ctx.roundRect(-w / 2 + 8, -h / 2 + 12, w, h, 14); ctx.fill();
  ctx.fillStyle = pal.bg; ctx.strokeStyle = pal.border; ctx.lineWidth = 7;
  ctx.beginPath(); ctx.roundRect(-w / 2, -h / 2, w, h, 14); ctx.fill(); ctx.stroke();
  ctx.strokeStyle = pal.inner; ctx.lineWidth = 2;
  ctx.strokeRect(-w / 2 + 11, -h / 2 + 11, w - 22, h - 22);
  ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  if (tag) {
    const tw = Math.min(w - 90, Math.max(250, tag.length * 19 + 46));
    ctx.fillStyle = pal.tagBg;
    ctx.beginPath(); ctx.roundRect(-tw / 2, -h / 2 - 18, tw, 38, 8); ctx.fill();
    ctx.fillStyle = pal.tagCol; fitText(tag, tw - 24, 22, 900);
    ctx.fillText(tag, 0, -h / 2 + 1);
  }
  fitText(title, w - 72, 52, 900);
  ctx.fillStyle = pal.titleCol;
  ctx.fillText(title, 0, sub ? -14 : 6);
  if (sub) {
    fitText(sub, w - 72, 31, 700);
    ctx.fillStyle = pal.subCol;
    ctx.fillText(sub, 0, 44);
  }
  ctx.restore();
}

/** Constitutional Citation Plaque (Art 14 / 21 / 25 etc.) */
export function citationCard(x, y, code, title, detail = '', { accent = '#D8AB40', w = 310, h = 170, rot = 0, s = 1 } = {}) {
  if (s <= 0.01) return;
  ctx.save();
  ctx.translate(x, y); ctx.rotate(rot); ctx.scale(s, s);
  ctx.fillStyle = 'rgba(8,10,18,0.42)';
  ctx.beginPath(); ctx.roundRect(-w / 2 + 7, -h / 2 + 10, w, h, 14); ctx.fill();
  ctx.fillStyle = '#121829'; ctx.strokeStyle = accent; ctx.lineWidth = 6;
  ctx.beginPath(); ctx.roundRect(-w / 2, -h / 2, w, h, 14); ctx.fill(); ctx.stroke();
  ctx.fillStyle = accent;
  ctx.beginPath(); ctx.roundRect(-w / 2 + 18, -h / 2 + 16, w - 36, 42, 8); ctx.fill();
  ctx.fillStyle = '#121829'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  fitText(code, w - 52, 26, 900);
  ctx.fillText(code, 0, -h / 2 + 37);
  ctx.fillStyle = '#FFFDF4';
  fitText(title, w - 42, 36, 900);
  ctx.fillText(title, 0, detail ? 6 : 22);
  if (detail) {
    ctx.fillStyle = '#B8C4DC';
    fitText(detail, w - 42, 23, 700);
    ctx.fillText(detail, 0, 48);
  }
  ctx.restore();
}

/** Official Courtroom Rubber Stamp ("STRUCK DOWN", "UNCONSTITUTIONAL", "3:2 VERDICT") */
export function verdictStamp(x, y, text, { col = '#C92A35', rot = -0.1, s = 1, w = 520, h = 112 } = {}) {
  if (s <= 0.01) return;
  const k = eo(Math.min(1, s));
  ctx.save();
  ctx.translate(x, y); ctx.rotate(rot); ctx.scale(lerp(1.55, 1.0, k), lerp(1.55, 1.0, k));
  ctx.fillStyle = 'rgba(255, 250, 240, 0.94)';
  ctx.strokeStyle = col; ctx.lineWidth = 10;
  ctx.beginPath(); ctx.roundRect(-w / 2, -h / 2, w, h, 14); ctx.fill(); ctx.stroke();
  ctx.lineWidth = 3;
  ctx.strokeRect(-w / 2 + 10, -h / 2 + 10, w - 20, h - 20);
  ctx.fillStyle = col; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  fitText(text, w - 48, 46, 900);
  ctx.fillText(text, 0, 2);
  ctx.restore();
}
