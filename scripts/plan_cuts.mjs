import fs from 'node:fs';
import path from 'node:path';

/**
 * Generates the exact 222-cut strict H<->V alternating binary subdivision timeline
 * (1x1 -> 96x128 = 12,288 pixels) for PixelCut Shorts.
 */
export function buildCutPlan(options = {}) {
  const cols = options.cols ?? 96;
  const rows = options.rows ?? 128;
  const fps = options.fps ?? 30;

  let rowIntervals = [[0, rows]];
  let colIntervals = [[0, cols]];

  // Strictly alternate Horizontal & Vertical across all 14 passes (ZERO consecutive same-axis passes!):
  // H(1), V(1), H(2), V(2), H(4), V(4), H(8), V(8), H(16), V(16), H(32), V(32), H(64), V(32)
  const passes = [];
  let nextAxis = 'H';

  while (rowIntervals.length < rows || colIntervals.length < cols) {
    if (nextAxis === 'H' && rowIntervals.length < rows) {
      const cutsInPass = [];
      const newRows = [];
      for (let i = 0; i < rowIntervals.length; i++) {
        const [a, b] = rowIntervals[i];
        if (b - a > 1) {
          const mid = a + Math.floor((b - a) / 2);
          cutsInPass.push({ axis: 'H', gridPos: mid, normPos: mid / rows, idxInPass: cutsInPass.length });
          newRows.push([a, mid], [mid, b]);
        } else {
          newRows.push([a, b]);
        }
      }
      passes.push({ axis: 'H', cuts: cutsInPass });
      rowIntervals = newRows;
      nextAxis = colIntervals.length < cols ? 'V' : 'H';
    } else if (colIntervals.length < cols) {
      const cutsInPass = [];
      const newCols = [];
      for (let i = 0; i < colIntervals.length; i++) {
        const [a, b] = colIntervals[i];
        if (b - a > 1) {
          const mid = a + Math.floor((b - a) / 2);
          cutsInPass.push({ axis: 'V', gridPos: mid, normPos: mid / cols, idxInPass: cutsInPass.length });
          newCols.push([a, mid], [mid, b]);
        } else {
          newCols.push([a, b]);
        }
      }
      passes.push({ axis: 'V', cuts: cutsInPass });
      colIntervals = newCols;
      nextAxis = rowIntervals.length < rows ? 'H' : 'V';
    }
  }

  const rawCuts = [];
  let curRows = 1;
  let curCols = 1;
  passes.forEach((p, passIdx) => {
    p.cuts.forEach((c, j) => {
      if (p.axis === 'H') curRows += 1;
      else curCols += 1;
      rawCuts.push({
        index: rawCuts.length + 1,
        passIdx,
        passAxis: p.axis,
        passChanged: j === 0 && passIdx > 0 && passes[passIdx - 1].axis !== p.axis,
        axis: c.axis,
        gridPos: c.gridPos,
        normPos: c.normPos,
        rowsAfter: curRows,
        colsAfter: curCols,
        pixelsAfter: curRows * curCols,
      });
    });
  });

  const totalCuts = rawCuts.length;
  const isTurbo = options.durationMode === 'turbo';
  const firstCutTime = options.firstCutTime ?? (isTurbo ? 0.38 : 0.52);
  const targetLastCutTime = options.targetLastCutTime ?? (isTurbo ? 16.40 : 22.80);
  const expRate = options.expRate ?? (isTurbo ? 2.05 : 2.15);

  const rawDts = [];
  for (let i = 0; i < totalCuts; i++) {
    if (i === 0) {
      rawDts.push(0);
      continue;
    }
    const u0 = (i - 1) / (totalCuts - 1);
    const u1 = i / (totalCuts - 1);
    const t0 = Math.log(1 + u0 * (Math.exp(expRate) - 1)) / expRate;
    const t1 = Math.log(1 + u1 * (Math.exp(expRate) - 1)) / expRate;
    let dt = t1 - t0;
    if (rawCuts[i].passChanged) {
      dt += Math.max(0.0020, 0.0075 * (1 - u1 * 0.72));
    }
    rawDts.push(dt);
  }

  const rawSum = rawDts.reduce((a, b) => a + b, 0);
  const span = targetLastCutTime - firstCutTime;
  let tAcc = firstCutTime;
  const cuts = rawCuts.map((c, i) => {
    if (i > 0) tAcc += (rawDts[i] / rawSum) * span;
    return { ...c, time: Number(tAcc.toFixed(4)) };
  });

  for (let i = 0; i < cuts.length; i++) {
    cuts[i].dtPrev = i === 0 ? 0.55 : Number((cuts[i].time - cuts[i - 1].time).toFixed(4));
    cuts[i].dtNext = i === cuts.length - 1 ? 0.6 : Number((cuts[i + 1].time - cuts[i].time).toFixed(4));
  }

  const lastCutTime = cuts[cuts.length - 1].time;
  const knifeExitEnd = Number((lastCutTime + (isTurbo ? 0.45 : 0.55)).toFixed(3));
  const revealTime = Number((lastCutTime + (isTurbo ? 0.85 : 1.05)).toFixed(3));
  const totalDuration = Number((revealTime + (isTurbo ? 2.00 : 3.80)).toFixed(3));

  return {
    cols,
    rows,
    fps,
    totalCuts,
    finalPixels: cols * rows,
    firstCutTime,
    lastCutTime,
    knifeExitEnd,
    revealTime,
    totalDuration,
    totalFrames: Math.ceil(totalDuration * fps),
    cuts,
  };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const args = process.argv.slice(2);
  const epIdx = args.indexOf('--episode');
  const epDir = epIdx >= 0 ? path.resolve(process.cwd(), args[epIdx + 1]) : process.cwd();
  const cfgPath = path.join(epDir, 'config.json');
  const cfg = fs.existsSync(cfgPath) ? JSON.parse(fs.readFileSync(cfgPath, 'utf8')) : {};
  const fps = cfg.fps || 30;
  const buildDir = path.join(epDir, 'build');
  fs.mkdirSync(buildDir, { recursive: true });
  const plan = buildCutPlan({
    fps,
    durationMode: cfg.durationMode,
    firstCutTime: cfg.firstCutTime,
    targetLastCutTime: cfg.targetLastCutTime,
  });
  fs.writeFileSync(path.join(buildDir, 'plan.json'), JSON.stringify(plan, null, 2));
  console.log(`[plan_cuts] ${plan.totalCuts} cuts, ${plan.finalPixels} pixels, ${plan.totalDuration}s (${plan.totalFrames} frames @ ${fps}fps) -> ${path.join(buildDir, 'plan.json')}`);
}
