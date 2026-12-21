import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

/**
 * PixelCut Silky-Warm Wood-Tapping ASMR Audio Builder (A2-1 Default)
 * - 12 verified clean isolated wooden cutting-board taps (assets/sfx/board_tapping.wav)
 * - Dynamic warmth crossfade (4600Hz crisp early -> 2350Hz velvety late + 3kHz ear-fatigue dip)
 * - Subtle -8dB Sleepy Cat BGM (bgmBase=0.026) during 222 cuts -> warm bloom (0.095) on reveal
 * Usage: node scripts/generate_audio.mjs --episode episodes/01-example
 */
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const WORKSPACE = path.resolve(__dirname, '..');
const args = process.argv.slice(2);
const epIdx = args.indexOf('--episode');
const EP_DIR = epIdx >= 0 ? path.resolve(WORKSPACE, args[epIdx + 1]) : path.join(WORKSPACE, 'episodes', '01-example');
const BUILD_DIR = path.join(EP_DIR, 'build');
const SFX_DIR = path.join(WORKSPACE, 'assets', 'sfx');

const plan = JSON.parse(fs.readFileSync(path.join(BUILD_DIR, 'plan.json'), 'utf8'));
const configPath = path.join(EP_DIR, 'config.json');
const config = fs.existsSync(configPath) ? JSON.parse(fs.readFileSync(configPath, 'utf8')) : {};
const fakeout = config.fakeout || null;
const twistTime = fakeout ? (typeof fakeout.twistTime === 'number' ? fakeout.twistTime : 10.5) : -1;
const bgmBase = typeof config.bgmBase === 'number' ? config.bgmBase : 0.026;
const bgmReveal = typeof config.bgmReveal === 'number' ? config.bgmReveal : 0.095;

const SR = 48000;
const duration = plan.totalDuration;
const totalSamples = Math.ceil(duration * SR);

let seed = 20261220;
function rand() {
  seed |= 0;
  seed = (seed + 0x6d2b79f5) | 0;
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}
const randRange = (a, b) => a + rand() * (b - a);

function readWav(filePath) {
  const buf = fs.readFileSync(filePath);
  let pos = 12, channels = 2, sampleRate = 48000, dataStart = 44, dataLen = 0;
  while (pos + 8 <= buf.length) {
    const id = buf.toString('ascii', pos, pos + 4);
    const size = buf.readUInt32LE(pos + 4);
    if (id === 'fmt ') {
      channels = buf.readUInt16LE(pos + 10);
      sampleRate = buf.readUInt32LE(pos + 12);
    } else if (id === 'data') {
      dataStart = pos + 8;
      dataLen = size;
      break;
    }
    pos += 8 + size + (size % 2);
  }
  const numFrames = Math.floor(dataLen / (channels * 2));
  const L = new Float32Array(numFrames);
  const R = new Float32Array(numFrames);
  for (let i = 0; i < numFrames; i++) {
    const off = dataStart + i * channels * 2;
    const sL = buf.readInt16LE(off) / 32768;
    const sR = channels > 1 ? buf.readInt16LE(off + 2) / 32768 : sL;
    L[i] = sL;
    R[i] = sR;
  }
  return { L, R, sampleRate, length: numFrames };
}

function biquad(buf, type, freq, Q, gainDb = 0) {
  const w0 = (2 * Math.PI * freq) / SR;
  const cosW = Math.cos(w0);
  const sinW = Math.sin(w0);
  const alpha = sinW / (2 * Q);
  const A = Math.pow(10, gainDb / 40);
  let b0, b1, b2, a0, a1, a2;
  if (type === 'highpass') {
    b0 = (1 + cosW) / 2; b1 = -(1 + cosW); b2 = (1 + cosW) / 2;
    a0 = 1 + alpha; a1 = -2 * cosW; a2 = 1 - alpha;
  } else if (type === 'peaking') {
    b0 = 1 + alpha * A; b1 = -2 * cosW; b2 = 1 - alpha * A;
    a0 = 1 + alpha / A; a1 = -2 * cosW; a2 = 1 - alpha / A;
  } else {
    b0 = (1 - cosW) / 2; b1 = 1 - cosW; b2 = (1 - cosW) / 2;
    a0 = 1 + alpha; a1 = -2 * cosW; a2 = 1 - alpha;
  }
  b0 /= a0; b1 /= a0; b2 /= a0; a1 /= a0; a2 /= a0;
  let x1 = 0, x2 = 0, y1 = 0, y2 = 0;
  for (let i = 0; i < buf.length; i++) {
    const x0 = buf[i];
    const y0 = b0 * x0 + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2;
    x2 = x1; x1 = x0;
    y2 = y1; y1 = y0;
    buf[i] = y0;
  }
}

function extractTap(wav, peakSec, preSec, postSec, hpFreq, lpFreq, warmFreq, warmDb, dipFreq, dipDb) {
  const peakIdx = Math.round(peakSec * wav.sampleRate);
  const preN = Math.round(preSec * SR);
  const postN = Math.round(postSec * SR);
  const len = preN + postN;
  const mono = new Float32Array(len);
  for (let i = 0; i < len; i++) {
    const src = peakIdx - preN + i;
    if (src >= 0 && src < wav.length) mono[i] = (wav.L[src] + wav.R[src]) * 0.5;
  }
  biquad(mono, 'highpass', hpFreq, 0.707);
  if (warmDb !== 0) biquad(mono, 'peaking', warmFreq, 0.85, warmDb);
  if (dipDb !== 0) biquad(mono, 'peaking', dipFreq, 1.1, dipDb);
  biquad(mono, 'lowpass', lpFreq, 0.68);
  const fi = Math.round(0.004 * SR);
  const fo = Math.round(0.018 * SR);
  for (let i = 0; i < fi; i++) mono[i] *= i / fi;
  for (let i = 0; i < fo; i++) mono[len - 1 - i] *= i / fo;
  let maxAbs = 0;
  for (let i = 0; i < len; i++) if (Math.abs(mono[i]) > maxAbs) maxAbs = Math.abs(mono[i]);
  const norm = maxAbs > 0.001 ? 0.90 / maxAbs : 1.0;
  for (let i = 0; i < len; i++) mono[i] *= norm;
  return { data: mono, peakOffset: preN };
}

function mixResampled(dstL, dstR, sample, timeSec, rate, maxPreSec, maxPostSec, gain, pan) {
  const outPreN = Math.round(maxPreSec * SR);
  const outPostN = Math.round(maxPostSec * SR);
  const outLen = outPreN + outPostN;
  const startIdx = Math.round(timeSec * SR) - outPreN;
  const gL = Math.cos(((pan + 1) * Math.PI) / 4);
  const gR = Math.sin(((pan + 1) * Math.PI) / 4);
  const fi = Math.round(0.0035 * SR);
  const fo = Math.round(0.014 * SR);
  for (let i = 0; i < outLen; i++) {
    const outIdx = startIdx + i;
    if (outIdx < 0 || outIdx >= totalSamples) continue;
    const rel = i - outPreN;
    const srcPos = sample.peakOffset + rel * rate;
    const s0 = Math.floor(srcPos);
    if (s0 < 0 || s0 + 1 >= sample.data.length) continue;
    const frac = srcPos - s0;
    let v = sample.data[s0] * (1 - frac) + sample.data[s0 + 1] * frac;
    if (i < fi) v *= i / fi;
    if (i > outLen - fo) v *= (outLen - i) / fo;
    v *= gain;
    dstL[outIdx] += v * gL;
    dstR[outIdx] += v * gR;
  }
}

function overlayWav(dstL, dstR, wav, srcStartSec, srcEndSec, dstStartSec, gain, fadeInSec = 0.01, fadeOutSec = 0.08) {
  const s0 = Math.max(0, Math.round(srcStartSec * wav.sampleRate));
  const s1 = Math.min(wav.length, Math.round(srcEndSec * wav.sampleRate));
  const len = s1 - s0;
  const d0 = Math.round(dstStartSec * SR);
  const fi = Math.max(1, Math.round(fadeInSec * SR));
  const fo = Math.max(1, Math.round(fadeOutSec * SR));
  for (let i = 0; i < len; i++) {
    const outIdx = d0 + i;
    if (outIdx < 0 || outIdx >= totalSamples) continue;
    let env = 1.0;
    if (i < fi) env *= i / fi;
    if (i > len - fo) env *= (len - i) / fo;
    dstL[outIdx] += wav.L[s0 + i] * gain * env;
    dstR[outIdx] += wav.R[s0 + i] * gain * env;
  }
}

const wavTap = readWav(path.join(SFX_DIR, 'board_tapping.wav'));
const tapTimes = [10.657, 13.032, 15.046, 16.984, 18.733, 25.624, 26.047, 26.594, 28.428, 31.063, 31.318, 32.674];
const earlyTaps = tapTimes.map((t) => extractTap(wavTap, t, 0.012, 0.068, 130, 4600, 920, 1.5, 3200, -1.8));
const fastTaps  = tapTimes.map((t) => extractTap(wavTap, t, 0.012, 0.062, 120, 2350, 780, 2.2, 3000, -3.5));

const chopL = new Float32Array(totalSamples);
const chopR = new Float32Array(totalSamples);
const bgmL = new Float32Array(totalSamples);
const bgmR = new Float32Array(totalSamples);
const sfxL = new Float32Array(totalSamples);
const sfxR = new Float32Array(totalSamples);

let lastPick = -1;
for (let i = 0; i < plan.cuts.length; i++) {
  const c = plan.cuts[i];
  const progress = i / (plan.cuts.length - 1);
  const speedFactor = Math.min(1, Math.max(0, (0.15 - c.dtPrev) / 0.11));
  const warmBlend = Math.min(1, Math.max(0, speedFactor * 0.72 + Math.max(0, progress - 0.35) * 0.65));

  let pick = Math.floor(rand() * tapTimes.length);
  if (pick === lastPick) pick = (pick + 1) % tapTimes.length;
  lastPick = pick;

  const tapRate = randRange(0.95, 1.04) * (0.98 + progress * 0.035);
  const tapPost = 0.060 - speedFactor * 0.032;
  const dynGain = randRange(0.88, 1.08) * (1.0 - speedFactor * 0.34) * (1.0 - Math.max(0, progress - 0.65) * 0.25);
  const pan = c.axis === 'V' ? (c.normPos - 0.5) * 0.42 : randRange(-0.07, 0.07);

  if (warmBlend < 0.99) {
    mixResampled(chopL, chopR, earlyTaps[pick], c.time, tapRate, 0.011, tapPost, dynGain * (1.0 - warmBlend), pan);
  }
  if (warmBlend > 0.01) {
    mixResampled(chopL, chopR, fastTaps[pick], c.time, tapRate, 0.011, tapPost, dynGain * warmBlend, pan);
  }
}

biquad(chopL, 'peaking', 3300, 1.0, -2.0);
biquad(chopR, 'peaking', 3300, 1.0, -2.0);
biquad(chopL, 'lowpass', 4800, 0.707);
biquad(chopR, 'lowpass', 4800, 0.707);

const wavBgm = readWav(path.join(SFX_DIR, 'bgm_sleepy_cat.wav'));
for (let i = 0; i < totalSamples && i < wavBgm.length; i++) {
  const t = i / SR;
  let bgmGain = bgmBase;
  if (t >= plan.revealTime - 0.12) {
    const swell = Math.min(1, (t - (plan.revealTime - 0.12)) / 0.45);
    bgmGain = bgmBase + swell * (bgmReveal - bgmBase);
  }
  const fadeIn = t < 0.40 ? t / 0.40 : 1.0;
  const fadeOut = t > duration - 1.2 ? Math.max(0, (duration - t) / 1.2) : 1.0;
  let twistDuck = 1.0;
  if (fakeout && bgmBase > 0 && t >= twistTime - 0.05 && t <= twistTime + 0.30) {
    const dt = t - twistTime;
    twistDuck = dt < 0.0 ? 1.0 - ((dt + 0.05) / 0.05) * 0.65
      : dt < 0.14 ? 0.35
      : 0.35 + ((dt - 0.14) / 0.16) * 0.65;
  }
  bgmL[i] = wavBgm.L[i] * bgmGain * fadeIn * fadeOut * twistDuck;
  bgmR[i] = wavBgm.R[i] * bgmGain * fadeIn * fadeOut * twistDuck;
}

const wavImpact = readWav(path.join(SFX_DIR, 'reveal_impact_2918.wav'));
const wavPop = readWav(path.join(SFX_DIR, 'reveal_pop_3005.wav'));
const wavSparkle = readWav(path.join(SFX_DIR, 'reveal_sparkle_2350.wav'));

overlayWav(sfxL, sfxR, wavImpact, 2.82, 3.65, plan.revealTime - 0.215, 0.32, 0.06, 0.35);
overlayWav(sfxL, sfxR, wavPop, 0.0, 0.18, plan.revealTime - 0.034, 0.56, 0.004, 0.03);
overlayWav(sfxL, sfxR, wavSparkle, 0.04, 1.80, plan.revealTime - 0.06, 0.44, 0.03, 0.42);

if (fakeout && twistTime > 0 && twistTime < plan.revealTime) {
  overlayWav(sfxL, sfxR, wavPop, 0.0, 0.14, twistTime - 0.015, 0.46, 0.003, 0.02);
  const durSec = 0.24;
  const nSamp = Math.round(durSec * SR);
  const chirp = new Float32Array(nSamp);
  let phase = 0;
  for (let i = 0; i < nSamp; i++) {
    const u = i / nSamp;
    const freq = u < 0.36 ? 380 + (u / 0.36) * 380 : 760 - ((u - 0.36) / 0.64) * 270;
    phase += (2 * Math.PI * freq) / SR;
    const env = Math.sin(Math.min(1, u / 0.08) * Math.PI * 0.5) * Math.exp(-u * 3.8);
    chirp[i] = (Math.sin(phase) * 0.72 + Math.sin(phase * 2.0) * 0.22 + Math.sin(phase * 3.0) * 0.06) * env * 0.32;
  }
  biquad(chirp, 'lowpass', 2800, 0.707);
  const d0 = Math.round((twistTime + 0.01) * SR);
  for (let i = 0; i < nSamp; i++) {
    const outIdx = d0 + i;
    if (outIdx >= 0 && outIdx < totalSamples) {
      sfxL[outIdx] += chirp[i];
      sfxR[outIdx] += chirp[i];
    }
  }
  overlayWav(sfxL, sfxR, wavPop, 0.0, 0.14, plan.revealTime + 0.11, 0.40, 0.004, 0.025);
}

const outPCM = Buffer.alloc(totalSamples * 4);
for (let i = 0; i < totalSamples; i++) {
  const L = Math.tanh((chopL[i] * 1.18 + bgmL[i] + sfxL[i]) * 1.03) * 0.94;
  const R = Math.tanh((chopR[i] * 1.18 + bgmR[i] + sfxR[i]) * 1.03) * 0.94;
  outPCM.writeInt16LE(Math.max(-32767, Math.min(32767, Math.round(L * 32767))), i * 4);
  outPCM.writeInt16LE(Math.max(-32767, Math.min(32767, Math.round(R * 32767))), i * 4 + 2);
}

const header = Buffer.alloc(44);
header.write('RIFF', 0);
header.writeUInt32LE(36 + outPCM.length, 4);
header.write('WAVE', 8);
header.write('fmt ', 12);
header.writeUInt32LE(16, 16);
header.writeUInt16LE(1, 20);
header.writeUInt16LE(2, 22);
header.writeUInt32LE(SR, 24);
header.writeUInt32LE(SR * 4, 28);
header.writeUInt16LE(4, 32);
header.writeUInt16LE(16, 34);
header.write('data', 36);
header.writeUInt32LE(outPCM.length, 40);

const rawWav = path.join(BUILD_DIR, 'audio_raw.wav');
fs.writeFileSync(rawWav, Buffer.concat([header, outPCM]));
console.log(`[generate_audio] Built A2-1 Wood-Tapping ASMR (${duration}s, ${plan.totalCuts} chops, bgmBase=${bgmBase}) -> ${rawWav}`);
