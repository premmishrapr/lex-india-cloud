// Schedule gate for Lex India Wed & Sun 6:45 PM IST automation (+45 min grace window, strictly 1 video/day).
// Usage:
//   node longform/check_schedule_gate.mjs check
//   node longform/check_schedule_gate.mjs mark-done <srNo> <slug> <videoId> <url>
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.dirname(fileURLToPath(import.meta.url));
const LOG_PATH = path.join(ROOT, 'published_log.json');

function getISTParts(now = new Date()) {
  const fmt = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Kolkata',
    year: 'numeric', month: '2-digit', day: '2-digit',
    weekday: 'long', hour: '2-digit', minute: '2-digit', hour12: false,
  });
  const parts = Object.fromEntries(fmt.formatToParts(now).map((p) => [p.type, p.value]));
  const hour = Number(parts.hour === '24' ? '0' : parts.hour);
  const minute = Number(parts.minute);
  return {
    date: `${parts.year}-${parts.month}-${parts.day}`,
    weekday: parts.weekday,
    hour,
    minute,
    totalMinutes: hour * 60 + minute,
    hhmm: `${String(hour).padStart(2, '0')}:${String(minute).padStart(2, '0')}`,
  };
}

const cmd = process.argv[2] || 'check';
const ist = getISTParts();

if (cmd === 'mark-done') {
  const [, , , srNo, slug, videoId, url] = process.argv;
  const log = fs.existsSync(LOG_PATH) ? JSON.parse(fs.readFileSync(LOG_PATH, 'utf8')) : { published: [] };
  if (!log.published.some((p) => p.dateIST === ist.date && String(p.srNo) === String(srNo))) {
    log.published.push({
      srNo: String(srNo),
      slug,
      videoId,
      url,
      publishDay: ist.weekday,
      dateIST: ist.date,
      uploadedAtIST: `${ist.date}T${ist.hhmm}:00+05:30`,
    });
  }
  fs.writeFileSync(LOG_PATH, JSON.stringify(log, null, 2));
  const lockFile = path.join(ROOT, `.lock_${ist.date}.json`);
  if (fs.existsSync(lockFile)) fs.unlinkSync(lockFile);
  console.log(`LOGGED_DONE: date=${ist.date} srNo=${srNo} url=${url}`);
  process.exit(0);
}

// Default: check
if (ist.weekday !== 'Wednesday' && ist.weekday !== 'Sunday') {
  console.log(`SKIP: today is ${ist.weekday} (${ist.date} ${ist.hhmm} IST), not Wednesday or Sunday.`);
  process.exit(0);
}

// Target time: 18:45 IST (1125 min) + 45 min grace window -> up to 19:31 IST (1171 min)
const START_MIN = 18 * 60 + 45;
const END_MIN = 19 * 60 + 31;
if (ist.totalMinutes < START_MIN || ist.totalMinutes > END_MIN) {
  console.log(`SKIP: current IST time ${ist.hhmm} is outside the 18:45–19:30 IST window.`);
  process.exit(0);
}

const log = fs.existsSync(LOG_PATH) ? JSON.parse(fs.readFileSync(LOG_PATH, 'utf8')) : { published: [] };
if (log.published.some((p) => p.dateIST === ist.date)) {
  console.log(`SKIP: 1 video already published today (${ist.date} IST).`);
  process.exit(0);
}

const lockFile = path.join(ROOT, `.lock_${ist.date}.json`);
if (fs.existsSync(lockFile)) {
  const lock = JSON.parse(fs.readFileSync(lockFile, 'utf8'));
  const ageMs = Date.now() - (lock.startedAtMs || 0);
  if (ageMs < 90 * 60 * 1000) {
    console.log(`SKIP: run already in progress for ${ist.date} (started ${Math.round(ageMs / 60000)} min ago).`);
    process.exit(0);
  }
}

fs.writeFileSync(lockFile, JSON.stringify({ dateIST: ist.date, weekday: ist.weekday, startedAtMs: Date.now() }));
console.log(`RUN_ALLOWED: weekday=${ist.weekday} date=${ist.date} timeIST=${ist.hhmm}`);
