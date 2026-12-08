// Cross-platform (Linux CI SwiftShader + Windows) parallel headless Chrome + FFmpeg capture for 9:16 3D Shorts.
import { spawn, spawnSync } from 'node:child_process';
import http from 'node:http';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const FPS = +(process.env.FPS || 24);
const CHROME = [
  process.env.CHROME,
  '/usr/bin/google-chrome',
  '/usr/bin/google-chrome-stable',
  '/usr/bin/chromium',
  '/usr/bin/chromium-browser',
  '/snap/bin/chromium',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
].find((p) => p && fs.existsSync(p));

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const args = process.argv.slice(2);
const flags = new Set(args.filter((a) => a.startsWith('--')));
const [mode, ...rest] = args.filter((a) => !a.startsWith('--'));

const MIME = {
  '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript',
  '.json': 'application/json', '.otf': 'font/otf', '.ttf': 'font/ttf',
  '.woff2': 'font/woff2', '.wav': 'audio/wav', '.mp3': 'audio/mpeg',
  '.png': 'image/png', '.jpg': 'image/jpeg',
};

function serve(port = 0) {
  return new Promise((res) => {
    const srv = http.createServer((req, r) => {
      const u = decodeURIComponent(req.url.split('?')[0]);
      const f = path.join(ROOT, u === '/' ? 'index.html' : u);
      if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) {
        r.writeHead(404); r.end(); return;
      }
      r.writeHead(200, { 'Content-Type': MIME[path.extname(f)] || 'application/octet-stream', 'Cache-Control': 'no-store' });
      fs.createReadStream(f).pipe(r);
    });
    srv.listen(port, '127.0.0.1', () => res(srv));
  });
}

async function openPage(port) {
  if (!CHROME) throw new Error('Chrome not found: install Google Chrome or set CHROME=/path/to/chrome');
  const prof = fs.mkdtempSync(path.join(os.tmpdir(), 'fs-cloud-'));
  const chromeArgs = [
    '--headless=new', '--remote-debugging-port=0', `--user-data-dir=${prof}`,
    '--no-first-run', '--no-default-browser-check', '--hide-scrollbars',
    '--window-size=1080,1920', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader',
    '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--disable-dev-shm-usage',
  ];
  if (process.platform === 'linux' || process.env.SOFTWARE_GL) {
    chromeArgs.push('--use-gl=angle', '--use-angle=swiftshader');
  }
  if (process.platform === 'linux' || process.getuid?.() === 0) {
    chromeArgs.push('--no-sandbox', '--disable-setuid-sandbox');
  }
  chromeArgs.push('about:blank');

  const chrome = spawn(CHROME, chromeArgs, { stdio: 'ignore' });
  let chromeExited = false;
  chrome.on('exit', () => { chromeExited = true; });

  let dbg;
  for (let i = 0; i < 250 && !dbg; i++) {
    if (chromeExited) throw new Error('Chrome exited before DevToolsActivePort was ready');
    try { dbg = fs.readFileSync(path.join(prof, 'DevToolsActivePort'), 'utf8').split('\n')[0].trim(); }
    catch { await sleep(80); }
  }
  if (!dbg) throw new Error('Chrome did not start');

  const qs = `capture=1${process.env.QS || ''}`;
  const r = await fetch(`http://127.0.0.1:${dbg}/json/new?${encodeURIComponent(`http://127.0.0.1:${port}/index.html?${qs}`)}`, { method: 'PUT' });
  const target = await r.json();
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });

  let id = 0;
  let closed = false;
  const pend = new Map(), logs = [];
  const rejectAll = (err) => {
    if (closed) return;
    closed = true;
    for (const p of pend.values()) p.rej(err);
    pend.clear();
  };

  ws.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.id && pend.has(m.id)) {
      const p = pend.get(m.id); pend.delete(m.id);
      m.error ? p.rej(new Error(m.error.message)) : p.res(m.result);
    } else if (m.method === 'Runtime.exceptionThrown') {
      logs.push('EXCEPTION ' + (m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text));
    } else if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') {
      logs.push('ERROR ' + m.params.args.map((a) => a.value ?? a.description).join(' '));
    }
  };
  ws.onclose = () => rejectAll(new Error('Chrome WebSocket closed unexpectedly'));
  ws.onerror = () => rejectAll(new Error('Chrome WebSocket error'));
  chrome.on('exit', (code, sig) => rejectAll(new Error(`Chrome exited unexpectedly (code=${code}, sig=${sig})`)));

  const send = (method, params = {}, timeoutMs = 45000) => new Promise((res, rej) => {
    if (closed) return rej(new Error('Chrome connection already closed'));
    const i = ++id;
    const timer = setTimeout(() => {
      if (pend.delete(i)) rej(new Error(`CDP ${method} timed out after ${timeoutMs}ms`));
    }, timeoutMs);
    pend.set(i, {
      res: (v) => { clearTimeout(timer); res(v); },
      rej: (e) => { clearTimeout(timer); rej(e); },
    });
    try {
      ws.send(JSON.stringify({ id: i, method, params }));
    } catch (err) {
      clearTimeout(timer);
      pend.delete(i);
      rej(err);
    }
  });
  const ev = async (expr, timeoutMs = 45000) => {
    const x = await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true }, timeoutMs);
    if (x.exceptionDetails) throw new Error(x.exceptionDetails.exception?.description || x.exceptionDetails.text);
    return x.result?.value;
  };
  await send('Runtime.enable');
  for (let i = 0; ; i++) {
    if (logs.length) throw new Error('boot error:\n' + logs.join('\n'));
    const st = await ev('window.OP ? (OP.bootError ? "ERR:" + OP.bootError : OP.ready) : false').catch(() => false);
    if (st === true) break;
    if (typeof st === 'string') throw new Error('boot failed: ' + st + '\n' + logs.join('\n'));
    if (i > 600) throw new Error('boot timeout\n' + logs.join('\n'));
    await sleep(80);
  }
  const close = () => {
    closed = true;
    for (const p of pend.values()) p.rej(new Error('Chrome closed'));
    pend.clear();
    try { ws.close(); } catch {}
    try { chrome.kill('SIGKILL'); } catch {}
    setTimeout(() => { try { fs.rmSync(prof, { recursive: true, force: true }); } catch {} }, 300);
  };
  return { ev, logs, close };
}

const b64ToBuf = (d) => Buffer.from(d.slice(d.indexOf(',') + 1), 'base64');
const FRAME = (t, q, stamp = false) => `(() => {
  const d = OP.frame(${t}, ${q});
  ${stamp ? `const cv = document.getElementById('cv'), c = cv.getContext('2d');
  c.setTransform(1,0,0,1,0,0); c.fillStyle = '#0F172A'; c.fillRect(0, 0, 220, 74);
  c.fillStyle = '#E2B33C'; c.font = '900 48px Inter, sans-serif'; c.textAlign = 'left'; c.textBaseline = 'middle';
  c.fillText('${(+t).toFixed(2)}', 14, 38); return cv.toDataURL('image/jpeg', ${q});` : 'return d;'}
})()`;

const srv = await serve(mode === 'preview' ? 8765 : 0);
const port = srv.address().port;

if (mode === 'preview') {
  console.log(`open http://127.0.0.1:${port}/  (Ctrl+C to stop)`);
} else {
  try {
    if (mode === 'check' || mode === 'cues' || mode === 'frames' || mode === 'sheet') {
      const P = await openPage(port);
      try {
        const dur = await P.ev('OP.duration()');
        if (mode === 'check') {
          console.log(`duration ${dur.toFixed(2)} s`);
          for (const s of await P.ev('OP.shots()')) {
            console.log(`${s.id.padEnd(5)} ${s.at.toFixed(2).padStart(7)} -> ${s.end.toFixed(2).padStart(7)}  (${(s.end - s.at).toFixed(2)}s)  ${s.note}`);
          }
          let bad = 0;
          for (let t = 0; t < dur; t += 1.0) {
            try { await P.ev(`OP.draw(${t})`); }
            catch (e) { bad++; console.log(`ERROR at ${t.toFixed(2)}: ${e.message.split('\n')[0]}`); }
          }
          if (P.logs.length) console.log(P.logs.join('\n'));
          console.log(bad || P.logs.length ? 'CHECK FAILED' : 'CHECK OK');
          if (bad || P.logs.length) process.exitCode = 1;
        } else if (mode === 'cues') {
          const cues = await P.ev('OP.cues()');
          fs.mkdirSync(path.join(ROOT, 'data'), { recursive: true });
          fs.writeFileSync(path.join(ROOT, 'data/cues.json'), JSON.stringify({ duration: dur, cues }, null, 1));
          console.log(`data/cues.json: ${cues.length} cues, ${dur.toFixed(2)} s`);
        } else if (mode === 'frames') {
          const dir = path.resolve(ROOT, rest[0] || 'review/frames');
          fs.mkdirSync(dir, { recursive: true });
          for (const t of (rest[1] || '0').split(',').map(Number)) {
            fs.writeFileSync(path.join(dir, `t${t.toFixed(2)}.jpg`), b64ToBuf(await P.ev(FRAME(t, 0.92))));
          }
          console.log(dir);
        } else if (mode === 'sheet') {
          const out = path.resolve(ROOT, rest[0] || 'review/all.jpg');
          const step = +(rest[1] || 1);
          const cols = +(rest[2] || 10);
          const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'fs-sheet-'));
          let n = 0;
          for (let t = Math.min(0.5, step / 2); t < dur; t += step) {
            fs.writeFileSync(path.join(tmp, `f${String(n++).padStart(4, '0')}.jpg`), b64ToBuf(await P.ev(FRAME(t, 0.80, true))));
          }
          const rows = Math.ceil(n / cols);
          fs.mkdirSync(path.dirname(out), { recursive: true });
          const r = spawnSync('ffmpeg', ['-v', 'error', '-y', '-framerate', '1', '-i', path.join(tmp, 'f%04d.jpg'), '-vf', `scale=270:480,tile=${cols}x${rows}:padding=4:color=black`, '-frames:v', '1', '-q:v', '3', out]);
          fs.rmSync(tmp, { recursive: true, force: true });
          if (r.status) throw new Error('ffmpeg: ' + r.stderr);
          console.log(`${out} (${n} frames, every ${step}s)`);
        }
      } finally {
        P.close();
      }
    } else if (mode === 'video') {
      const out = path.resolve(ROOT, rest[0] || 'renders/output.mp4');
      const reqWorkers = +(rest[1] || process.env.WORKERS || os.cpus().length || 2);
      const maxWorkers = (process.env.CI || process.platform === 'linux') ? 2 : 4;
      const workers = Math.max(1, Math.min(maxWorkers, reqWorkers));
      fs.mkdirSync(path.dirname(out), { recursive: true });

      const probe = await openPage(port);
      const dur = await probe.ev('OP.duration()');
      probe.close();

      const totalFrames = Math.round(dur * FPS);
      const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'fs-vid-'));
      const chunkSize = Math.ceil(totalFrames / workers);
      const t0 = Date.now();
      console.log(`Rendering ${totalFrames} frames (${dur.toFixed(2)}s @ ${FPS}fps) using ${workers} Chrome workers...`);

      const segPaths = [];
      await Promise.all(Array.from({ length: workers }, async (_, wIdx) => {
        const fStart = wIdx * chunkSize;
        const fEnd = Math.min(totalFrames, (wIdx + 1) * chunkSize);
        if (fStart >= fEnd) return;
        const segFile = path.join(tmpDir, `seg_${wIdx}.mp4`);
        segPaths[wIdx] = segFile;

        let P = await openPage(port);
        const ff = spawn('ffmpeg', [
          '-v', 'error', '-y', '-f', 'image2pipe', '-framerate', String(FPS), '-i', '-',
          '-c:v', 'libx264', '-preset', flags.has('--draft') ? 'ultrafast' : 'veryfast',
          '-crf', flags.has('--draft') ? '24' : '19', '-threads', '2', '-pix_fmt', 'yuv420p', segFile,
        ], { stdio: ['pipe', 'inherit', 'inherit'] });

        let ffErr = null;
        const ffDone = new Promise((r, rej) => {
          ff.on('error', (e) => { ffErr = e; rej(e); });
          ff.on('close', (code) => {
            if (code === 0) r();
            else { ffErr = new Error(`ffmpeg seg ${wIdx} exited ${code}`); rej(ffErr); }
          });
        });
        ffDone.catch(() => {});
        ff.stdin.on('error', (e) => { ffErr = ffErr || e; });

        let restarts = 0;
        const wCount = fEnd - fStart;
        const wT0 = Date.now();

        try {
          for (let f = fStart; f < fEnd; f++) {
            let dataUrl;
            try {
              dataUrl = await P.ev(FRAME(f / FPS, flags.has('--draft') ? 0.84 : 0.90));
            } catch (err) {
              if (restarts >= 2) throw new Error(`Worker ${wIdx} failed at frame ${f}: ${err.message}`);
              restarts++;
              console.log(`[Worker ${wIdx}] Frame ${f} error (${err.message}); restarting Chrome (${restarts}/2)...`);
              P.close();
              P = await openPage(port);
              dataUrl = await P.ev(FRAME(f / FPS, flags.has('--draft') ? 0.84 : 0.90));
            }
            const buf = b64ToBuf(dataUrl);
            if (ffErr) throw ffErr;
            if (!ff.stdin.write(buf)) {
              await Promise.race([
                new Promise((r) => ff.stdin.once('drain', r)),
                ffDone,
              ]);
            }
            const done = f - fStart + 1;
            if (done === 1 || done % 50 === 0 || done === wCount) {
              const sec = (Date.now() - wT0) / 1000;
              const rate = sec > 0 ? (done / sec).toFixed(2) : '0';
              console.log(`[Worker ${wIdx}] ${done}/${wCount} frames (${Math.round((done / wCount) * 100)}%) | ${sec.toFixed(1)}s | ${rate} fps`);
            }
          }
          ff.stdin.end();
          await ffDone;
        } finally {
          P.close();
          if (ff.exitCode === null && !ff.killed) {
            try { ff.kill('SIGKILL'); } catch {}
          }
        }
        console.log(`Worker ${wIdx} finished frames ${fStart}..${fEnd - 1}`);
      }));

      const listFile = path.join(tmpDir, 'concat.txt');
      fs.writeFileSync(listFile, segPaths.filter(Boolean).map((p) => `file '${p.replace(/\\/g, '/')}'`).join('\n'));
      const mix = path.join(ROOT, 'data/mix.wav');
      const hasMix = fs.existsSync(mix);

      const muxArgs = ['-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', listFile];
      if (hasMix) muxArgs.push('-i', mix, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest');
      else muxArgs.push('-c:v', 'copy');
      muxArgs.push('-movflags', '+faststart', out);

      const mr = spawnSync('ffmpeg', muxArgs, { stdio: 'inherit' });
      fs.rmSync(tmpDir, { recursive: true, force: true });
      if (mr.status !== 0) throw new Error('final mux failed');
      console.log(`${out} (${totalFrames} frames, ${((Date.now() - t0) / 1000).toFixed(1)}s)`);
    } else {
      throw new Error(`Unknown mode: ${mode}`);
    }
  } finally {
    srv.close();
  }
}
