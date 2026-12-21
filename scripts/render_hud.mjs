import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawn } from 'node:child_process';
import { chromium } from 'playwright-core';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const WORKSPACE = path.resolve(__dirname, '..');
const args = process.argv.slice(2);
const epIdx = args.indexOf('--episode');
const EP_DIR = epIdx >= 0 ? path.resolve(WORKSPACE, args[epIdx + 1]) : path.join(WORKSPACE, 'episodes', '01-example');
const BUILD_DIR = path.join(EP_DIR, 'build');

const config = JSON.parse(fs.readFileSync(path.join(EP_DIR, 'config.json'), 'utf8'));
const planFile = config.mode === 'wax_scrape' ? 'wax_plan.json' : config.mode === 'voxel_evo' ? 'voxel_plan.json' : config.mode === 'paint_peel' ? 'peel_plan.json' : 'plan.json';
const plan = JSON.parse(fs.readFileSync(path.join(BUILD_DIR, planFile), 'utf8'));

async function main() {
  const browser = await chromium.launch({
    executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    headless: true,
    args: ['--no-sandbox', '--disable-dev-shm-usage', '--window-size=1080,1920'],
  });
  try {
    const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
    await page.setContent(fs.readFileSync(path.join(__dirname, 'hud.html'), 'utf8'), { waitUntil: 'load' });
    await page.evaluate((cfg) => window.initHud(cfg), { ...config, plan });

    const outMov = path.join(BUILD_DIR, 'hud_overlay.mov');
    const ffmpeg = spawn('ffmpeg', [
      '-y', '-f', 'image2pipe', '-vcodec', 'png', '-r', String(plan.fps), '-i', '-',
      '-c:v', 'qtrle', '-pix_fmt', 'argb', outMov,
    ], { stdio: ['pipe', 'inherit', 'inherit'] });

    const ffDone = new Promise((res, rej) => {
      ffmpeg.on('close', (c) => (c === 0 ? res() : rej(new Error(`ffmpeg exited ${c}`))));
    });

    const isWax = plan.mode === 'wax_scrape';
    const isVoxel = plan.mode === 'voxel_evo';
    const isPeel = plan.mode === 'paint_peel';
    const hasRadiantReveal = isPeel || !plan.mode;
    const fakeout = config.fakeout || null;
    const twT = fakeout ? (typeof fakeout.twistTime === 'number' ? fakeout.twistTime : 10.5) : -1;
    const revAnimDur = hasRadiantReveal ? 3.85 : (fakeout ? 0.80 : 0.46);

    const cache = new Map();
    const t0 = performance.now();
    for (let f = 0; f < plan.totalFrames; f++) {
      const t = f / plan.fps;
      let completed = 0;
      if (isWax) {
        for (let i = 0; i < plan.dots.length; i++) {
          if (plan.dots[i].popTime <= t) completed = i + 1;
          else break;
        }
      } else if (isVoxel) {
        for (let i = 0; i < plan.stages.length; i++) {
          if (plan.stages[i].tStart <= t) completed = i;
          else break;
        }
      } else if (isPeel) {
        let acc = 0, pidx = 0;
        for (let i = 0; i < plan.strips.length; i++) {
          const st = plan.strips[i];
          if (t >= st.tEnd) { acc += st.areaFrac; pidx = i + 1; }
          else if (t > st.tStart) {
            const u = Math.max(0, Math.min(1, (t - st.tStart) / Math.max(0.01, st.tEnd - st.tStart)));
            acc += st.areaFrac * u;
            pidx = i + 1;
          }
        }
        completed = pidx * 1000 + Math.min(100, Math.round(acc * 100));
      } else {
        for (let i = 0; i < plan.cuts.length; i++) {
          if (plan.cuts[i].time <= t) completed = i + 1;
          else break;
        }
      }
      let key;
      if (t < 0.32) key = `intro_${f}`;
      else if (fakeout && t >= twT && t < twT + 0.70) key = `twist_${f}`;
      else if (hasRadiantReveal && t >= plan.revealTime - 0.16) key = `radiant_rev_${f}`;
      else if (t < plan.revealTime) key = (fakeout && t >= twT) ? `cuts_tw_${completed}` : `cuts_${completed}`;
      else if (t < plan.revealTime + revAnimDur) key = `rev_${f}`;
      else key = 'rev_done';

      let buf = cache.get(key);
      if (!buf) {
        await page.evaluate((ts) => window.setHudTime(ts), t);
        buf = await page.screenshot({ type: 'png', omitBackground: true });
        cache.set(key, buf);
      }
      if (!ffmpeg.stdin.write(buf)) {
        await new Promise((r) => ffmpeg.stdin.once('drain', r));
      }
    }
    ffmpeg.stdin.end();
    await ffDone;
    console.log(`[render_hud] ${cache.size} unique states -> ${plan.totalFrames} frames in ${((performance.now() - t0) / 1000).toFixed(1)}s -> ${outMov}`);
  } finally {
    await browser.close();
  }
}

main().catch((e) => { console.error(e); process.exit(1); });
