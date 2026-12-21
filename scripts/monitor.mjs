import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const WORKSPACE = path.resolve(__dirname, '..');
const args = process.argv.slice(2);
const epIdx = args.indexOf('--episode');
const EP_DIR = epIdx >= 0 ? path.resolve(WORKSPACE, args[epIdx + 1]) : path.join(WORKSPACE, 'episodes', '01-example');

const FRAMES_DIR = path.join(EP_DIR, 'build', 'blender_frames');
const PLAN = JSON.parse(fs.readFileSync(path.join(EP_DIR, 'build', 'plan.json'), 'utf8'));
const PORT = Number(process.env.PORT || 8787);

function isCompletePng(filePath) {
  try {
    const stat = fs.statSync(filePath);
    if (stat.size < 20000) return false;
    const fd = fs.openSync(filePath, 'r');
    const tail = Buffer.alloc(12);
    fs.readSync(fd, tail, 0, 12, stat.size - 12);
    fs.closeSync(fd);
    return tail.includes(Buffer.from('IEND'));
  } catch {
    return false;
  }
}

function getCompletedFrames() {
  if (!fs.existsSync(FRAMES_DIR)) return [];
  const files = fs.readdirSync(FRAMES_DIR).filter((f) => /^frame_\d{4}\.png$/.test(f)).sort();
  while (files.length > 0 && !isCompletePng(path.join(FRAMES_DIR, files[files.length - 1]))) files.pop();
  return files;
}

const HTML = `<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8" />
<title>PixelCut — Live Blender Cycles Monitor</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: #0e0e11; color: #f3f3f5; font-family: -apple-system, 'Apple SD Gothic Neo', sans-serif; height: 100vh; display: flex; overflow: hidden; }
  .stage { flex: 1; display: flex; align-items: center; justify-content: center; padding: 20px; background: radial-gradient(circle at center, #1a1816 0%, #0b0b0e 100%); }
  #preview { max-height: calc(100vh - 40px); max-width: 100%; border-radius: 14px; box-shadow: 0 24px 70px rgba(0,0,0,0.65); border: 1px solid rgba(255,255,255,0.08); }
  .panel { width: 340px; padding: 26px 24px; background: #141418; border-left: 1px solid rgba(255,255,255,0.08); display: flex; flex-direction: column; gap: 20px; }
  .badge { display: inline-flex; align-items: center; gap: 8px; font-size: 12px; font-weight: 700; letter-spacing: 0.6px; color: #ffd639; text-transform: uppercase; }
  .dot { width: 9px; height: 9px; border-radius: 50%; background: #34d399; box-shadow: 0 0 10px #34d399; animation: pulse 1.6s infinite; }
  @keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: 0.35; } }
  h1 { font-size: 20px; font-weight: 800; line-height: 1.3; }
  .card { background: #1c1c22; border-radius: 12px; padding: 16px; border: 1px solid rgba(255,255,255,0.06); }
  .row { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 8px; }
  .row:last-child { margin-bottom: 0; }
  .label { color: #9a9aa6; font-size: 13px; }
  .val { font-size: 17px; font-weight: 800; font-variant-numeric: tabular-nums; }
  .big { font-size: 28px; color: #ffd639; }
  .bar-bg { height: 10px; border-radius: 99px; background: #2a2a33; overflow: hidden; margin-top: 10px; }
  .bar-fill { height: 100%; width: 0%; border-radius: 99px; background: linear-gradient(90deg, #f59e0b, #ffd639); transition: width 0.4s ease; }
  .strip-title { font-size: 12px; color: #8c8c99; font-weight: 700; margin-bottom: 10px; }
  .strip { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; }
  .strip img { width: 100%; aspect-ratio: 9/16; object-fit: cover; border-radius: 6px; border: 1px solid rgba(255,255,255,0.1); cursor: pointer; }
  .foot { margin-top: auto; font-size: 12px; color: #757582; line-height: 1.5; }
</style>
</head>
<body>
  <div class="stage"><img id="preview" alt="Latest Blender Cycles Render" /></div>
  <div class="panel">
    <div>
      <div class="badge"><span class="dot" id="dot"></span><span id="status-text">LIVE CYCLES METAL GPU</span></div>
      <h1 style="margin-top:8px;">PixelCut<br/>실시간 렌더 모니터</h1>
    </div>
    <div class="card">
      <div class="row"><span class="label">진행률 (실질 렌더)</span><span class="val big" id="pct">0%</span></div>
      <div class="bar-bg"><div class="bar-fill" id="bar"></div></div>
      <div class="row" style="margin-top:12px;"><span class="label">프레임</span><span class="val" id="frame">- / 830</span></div>
      <div class="row"><span class="label">타임코드</span><span class="val" id="tc">0.00s / 27.65s</span></div>
      <div class="row"><span class="label">현재 컷 / 픽셀</span><span class="val" id="cuts">0 / 1 px</span></div>
      <div class="row"><span class="label">예상 남은 시간</span><span class="val" id="eta">계산 중...</span></div>
    </div>
    <div>
      <div class="strip-title">최근 완료 프레임</div>
      <div class="strip" id="strip"></div>
    </div>
    <div class="foot">1.5초마다 자동 갱신 · Blender GPU 성능 영향 0%</div>
  </div>
<script>
  let lastFile = '';
  async function poll() {
    try {
      const res = await fetch('/api/status', { cache: 'no-store' });
      const d = await res.json();
      if (d.latest && d.latest !== lastFile) {
        const img = new Image();
        img.onload = () => { document.getElementById('preview').src = img.src; lastFile = d.latest; };
        img.src = '/frames/' + d.latest + '?t=' + Date.now();
      }
      document.getElementById('pct').textContent = d.pct.toFixed(1) + '%';
      document.getElementById('bar').style.width = d.pct + '%';
      document.getElementById('frame').textContent = d.count + ' / ' + d.totalFrames;
      document.getElementById('tc').textContent = d.timeSec.toFixed(2) + 's / ' + d.duration.toFixed(2) + 's';
      document.getElementById('cuts').textContent = d.cuts + ' cuts · ' + d.pixels.toLocaleString() + ' px';
      document.getElementById('eta').textContent = d.done ? '완료!' : ('약 ' + d.etaMin.toFixed(1) + '분');
      if (d.done) { document.getElementById('status-text').textContent = 'RENDER COMPLETE'; document.getElementById('dot').style.background = '#ffd639'; }
      const strip = document.getElementById('strip');
      if (d.recent.join(',') !== strip.dataset.key) {
        strip.dataset.key = d.recent.join(',');
        strip.innerHTML = d.recent.map(f => '<img src="/frames/' + f + '" onclick="document.getElementById(\\'preview\\').src=this.src" />').join('');
      }
    } catch {}
  }
  poll(); setInterval(poll, 1500);
</script>
</body>
</html>`;

http.createServer((req, res) => {
  const urlPath = (req.url || '/').split('?')[0];
  if (urlPath === '/') { res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); res.end(HTML); return; }
  if (urlPath === '/api/status') {
    const files = getCompletedFrames();
    const count = files.length;
    const latest = count > 0 ? files[count - 1] : null;
    const frameIdx = latest ? Number(latest.slice(6, 10)) : 0;
    const timeSec = frameIdx / PLAN.fps;
    let cuts = 0;
    for (const c of PLAN.cuts) { if (c.time <= timeSec) cuts++; else break; }
    const pixels = cuts === 0 ? 1 : PLAN.cuts[cuts - 1].pixelsAfter;
    const uniqueFrames = Math.ceil((PLAN.revealTime + 0.48) * PLAN.fps);
    const done = count >= PLAN.totalFrames;
    const pct = done ? 100 : Math.min(99.9, (count / uniqueFrames) * 100);
    const etaMin = (Math.max(0, uniqueFrames - count) * 4.0) / 60;
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ count, totalFrames: PLAN.totalFrames, latest, recent: files.slice(-4).reverse(), timeSec, duration: PLAN.totalDuration, cuts, pixels, pct, etaMin, done }));
    return;
  }
  if (urlPath.startsWith('/frames/')) {
    const fpath = path.join(FRAMES_DIR, path.basename(urlPath));
    if (fs.existsSync(fpath)) { res.writeHead(200, { 'Content-Type': 'image/png', 'Cache-Control': 'no-store' }); fs.createReadStream(fpath).pipe(res); return; }
  }
  res.writeHead(404); res.end('Not found');
}).listen(PORT, '127.0.0.1', () => console.log(`PixelCut Monitor (${path.basename(EP_DIR)}) -> http://127.0.0.1:${PORT}`));
