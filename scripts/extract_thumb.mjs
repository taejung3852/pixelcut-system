import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

/**
 * Extracts a spoiler-free, high-CTR Shorts thumbnail frame from the 6.0s–8.0s window
 * right on an active knife-slice moment (glossy blocks + knife reflection + mystery silhouette).
 * Usage: node scripts/extract_thumb.mjs --episode episodes/01-example [--time 7.4]
 */
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const WORKSPACE = path.resolve(__dirname, '..');
const args = process.argv.slice(2);
const epIdx = args.indexOf('--episode');
const EP_DIR = epIdx >= 0 ? path.resolve(WORKSPACE, args[epIdx + 1]) : path.join(WORKSPACE, 'episodes', '01-example');
const timeIdx = args.indexOf('--time');

const config = JSON.parse(fs.readFileSync(path.join(EP_DIR, 'config.json'), 'utf8'));
const slug = config.slug || path.basename(EP_DIR);
const videoPath = path.join(WORKSPACE, 'exports', `${slug}-short.mp4`);
if (!fs.existsSync(videoPath)) {
  console.error(`Missing rendered video: ${videoPath}`);
  process.exit(1);
}

// Pick an active knife-impact moment in [6.0s, 8.0s] (target ~7.35s for ~192-224 mystery pixels + knife contact)
let thumbTime = 7.35;
if (timeIdx >= 0) {
  thumbTime = Number(args[timeIdx + 1]);
} else {
  const planPath = path.join(EP_DIR, 'build', 'plan.json');
  if (fs.existsSync(planPath)) {
    const plan = JSON.parse(fs.readFileSync(planPath, 'utf8'));
    const isTurbo = config.durationMode === 'turbo' || plan.totalDuration < 24;
    const winLo = isTurbo ? 4.4 : 6.2;
    const winHi = isTurbo ? 6.1 : 7.9;
    const winTarget = isTurbo ? 5.35 : 7.35;
    const inWindow = plan.cuts.filter((c) => c.time >= winLo && c.time <= winHi);
    if (inWindow.length > 0) {
      // Pick cut closest to target mystery window (~192-224 pixels, mid-slab knife contact)
      const best = inWindow.reduce((acc, cur) => {
        const curScore = Math.abs(cur.time - winTarget) + Math.abs(cur.normPos - 0.5) * 1.2;
        const accScore = Math.abs(acc.time - winTarget) + Math.abs(acc.normPos - 0.5) * 1.2;
        return curScore < accScore ? cur : acc;
      });
      thumbTime = Number((best.time + 0.02).toFixed(3));
    }
  }
}

const exportThumb = path.join(WORKSPACE, 'exports', `${slug}-thumb.jpg`);
const epThumb = path.join(EP_DIR, 'thumb.jpg');

execFileSync('ffmpeg', [
  '-y',
  '-ss', String(thumbTime),
  '-i', videoPath,
  '-frames:v', '1',
  '-q:v', '2',
  '-update', '1',
  exportThumb,
], { stdio: 'inherit' });

fs.copyFileSync(exportThumb, epThumb);
console.log(`[extract_thumb] Captured 6~8s spoiler-free thumbnail @ t=${thumbTime}s -> ${exportThumb} & ${epThumb}`);
