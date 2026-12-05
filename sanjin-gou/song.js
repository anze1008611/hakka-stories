// 声音：客语配音 + 原曲采样（片头、片尾）+ 中段合成配乐与音效。全部时间来自 score.js。
//   node song.js   (STEMS=1 输出分轨, LUFS=-14 设定响度)
const path = require('path');
const { SR, Bus, reverb, pingpong } = require('./engine/audio/dsp');
const I = require('./engine/audio/instruments');
const MIX = require('./engine/audio/mix');
const U = require('./engine/util');
const sc = require('./score');
const { T, BEAT, DURATION, m, ev, clock } = sc;

const N = Math.ceil(DURATION * SR);
const bus = () => new Bus(N);
const drums = bus(), bass = bus(), pad = bus(), pluck = bus(), suona = bus(), fx = bus(), crack = bus(), vo = bus(), song = bus();
const verb = bus(), dly = bus(), voVerb = bus();
const rng = U.mulberry32(21);
const synthFrom = T(7) - 0.05, synthTo = ev.end;

// ---------- 客语配音 ----------
const PAN = { narr: 0, sanjin: -0.25, ageng: 0.25, butcher: 0.2, afa: 0.2, v1: 0.3, kid: 0.3 };
for (const v of sc.VO) {
  const b = MIX.loadAudio(path.join(__dirname, 'assets/vo', v.id + '.wav'));
  const p = PAN[v.who] || 0, gl = Math.cos((p + 1) * Math.PI / 4) * 1.41, gr = Math.sin((p + 1) * Math.PI / 4) * 1.41;
  const g = v.who === 'narr' ? 0.9 : 1.0, off = Math.round(v.at * SR);
  for (let i = 0; i < b.n && off + i < N; i++) {
    const x = (b.L[i] + b.R[i]) * 0.5 * g;
    vo.L[off + i] += x * gl; vo.R[off + i] += x * gr;
    if (v.who !== 'narr') { voVerb.L[off + i] += x * 0.12; voVerb.R[off + i] += x * 0.12; }
  }
}

// ---------- 原曲采样：片头（前奏接第一段）与片尾（最后的合唱） ----------
{
  const full = MIX.loadAudio(path.join(__dirname, sc.SONG.file));
  const place = (from, at, until, fadeIn, fadeOutAt) => {
    const i0 = Math.round(at * SR), i1 = Math.min(N, Math.round(until * SR)), src = Math.round(from * SR);
    for (let i = Math.max(0, i0); i < i1; i++) {
      const t = i / SR; let g = 1;
      if (fadeIn) g *= Math.min(1, (t - at) / fadeIn);
      if (fadeOutAt != null && t > fadeOutAt) g *= Math.max(0, 1 - (t - fadeOutAt) / (until - fadeOutAt));
      const j = src + (i - i0); if (j < 0 || j >= full.n) continue;
      song.L[i] += full.L[j] * g; song.R[i] += full.R[j] * g;
    }
  };
  const A = sc.SONG.intro, B = sc.SONG.outro;
  place(A.from, A.at, A.until, 0, A.fadeOut);
  place(B.from, B.at, B.until, B.fadeIn, DURATION - 3);
}

// ---------- 片头七个字：每一字一声拨弦，叠在原曲前奏上 ----------
for (const n of sc.titleNotes) {
  const g = I.guitar(n.midi, 0.9, { bright: 0.9, seed: n.midi });
  pluck.addMono(g, n.t, 0.35, (n.ch.charCodeAt(0) % 7 - 3) * 0.1); verb.addMono(g, n.t, 0.2);
  fx.addMono(I.woodTick(1.3), n.t, 0.12);
}

// ---------- 梆子 + 低鼓：三段受辱 ----------
clock.eachStep(7, 20, 8, (t, b, s) => {
  if (t >= ev.scratch) return;
  if (s % 2 === 0) drums.addMono(I.woodTick(s % 4 === 0 ? 1 : 1.35), t, s % 4 === 0 ? 0.3 : 0.18, s % 4 === 0 ? -0.25 : 0.25);
  if (s === 0 || (b >= 10 && s === 5)) drums.addMono(I.tom(95 - (b - 7) * 2, 0.3), t, 0.4);
});

// ---------- 低音与弦乐垫 ----------
for (const c of sc.chords) {
  const quiet = c.t0 >= ev.scratch && c.t0 < ev.drop;
  const dur = Math.min(c.t1, c.t0 < ev.scratch && c.t1 > ev.scratch ? ev.scratch : c.t1) - c.t0;
  bass.addMono(I.bass(c.bass + 12, Math.min(dur, BEAT * 1.6), { bright: 0.2, sub: 0.7 }), c.t0, quiet ? 0.25 : 0.5);
  if (c.t0 >= ev.drop) bass.addMono(I.bass(c.bass + 19, BEAT * 0.8, { bright: 0.3 }), c.t0 + BEAT * 2, 0.35);
  for (const n of c.notes) { const s = I.strings(n, dur, { attack: 0.3, release: 0.6, seed: n }); pad.addStereo(s.L, s.R, c.t0, quiet ? 0.05 : 0.07); }
}

// ---------- 拨弦小调 ----------
for (const n of sc.pluckLine) {
  const g = I.guitar(n.midi, n.dur + 0.15, { bright: 0.8, seed: Math.round(n.t * 10) });
  pluck.addMono(g, n.t, 0.4, 0.1); verb.addMono(g, n.t, 0.15); dly.addMono(g, n.t, 0.05);
}
for (const n of sc.nightLine) {
  const g = I.guitar(n.midi, n.dur + 0.6, { bright: 0.5, seed: n.midi });
  pluck.addMono(g, n.t, 0.4, -0.1); verb.addMono(g, n.t, 0.35);
}

// ---------- 唢呐：翻身之后 ----------
{
  let line = [];
  const flush = () => {
    if (!line.length) return;
    const t0 = line[0].t;
    const x = I.shehnaiLine(line.map((n) => ({ t: n.t - t0, dur: n.dur, midi: n.midi })), { vib: 0.28, bright: 1.15, seed: Math.round(t0 * 10) });
    suona.addMono(x, t0, 0.36, 0.05); verb.addMono(x, t0, 0.12);
    line = [];
  };
  for (const n of sc.suonaLine) { const last = line[line.length - 1]; if (last && n.t - (last.t + last.dur) > 0.12) flush(); line.push(n); }
  flush();
}

// ---------- 爆点之后：大鼓、镲、锣 ----------
clock.eachStep(24, 36, 8, (t, b, s) => {
  if (s === 0 || s === 4) drums.addMono(I.dhol('dagga', { seed: b * 8 + s }), t, 0.5);
  if (s === 2 || s === 6) drums.addMono(I.dhol('tilli', { seed: b * 8 + s }), t, 0.28, 0.2);
  if (s === 4) drums.addMono(I.crash(30 + b), t, 0.08, -0.3);
  if (s % 2 === 1 && b >= 31) drums.addMono(I.woodTick(1.5), t, 0.1, 0.35);
});
// 三伯公的小曲：轻一点的梆子
clock.eachStep(36, 39, 8, (t, b, s) => { if (s % 2 === 0) drums.addMono(I.woodTick(s % 4 ? 1.35 : 1), t, 0.16, s % 4 ? 0.25 : -0.25); });
const gong = (t, g) => { const x = I.bell(98, 3.2, 2.2, 1.41); drums.addMono(x, t, g); verb.addMono(x, t, g * 0.4); };
gong(ev.drop, 0.55);
drums.addMono(I.crash(7), ev.drop, 0.45);
fx.addMono(I.subBoom(1.8, 80, 32), ev.drop, 0.6);
drums.addMono(I.timpani(m('G2')), ev.drop, 0.6);

// ---------- 鞭炮 ----------
for (const c of sc.crackers) crack.addMono(I.pop(1.6 + (c.seed % 5) * 0.25), c.t, 0.28 + rng() * 0.15, (c.x / sc.W - 0.5) * 1.4);

// ---------- 银元落桌 ----------
for (const b of ev.baskets) fx.addMono(I.thud(110, 0.1), b, 0.75);
for (const c of sc.coins) fx.addMono(I.bell(2400 + c.i * 230 + c.k * 120, 0.35, 1.2, 2.76), c.t, 0.08, (c.k - 1) * 0.4);

// ---------- 笑点音效 ----------
for (const t of ev.knock1) fx.addMono(I.woodTick(0.7), t, 0.5, 0.3);
fx.addMono(I.paperFwip(0.6), ev.doorOpen, 0.2);
fx.addMono(I.thwack(), ev.slam, 0.9); fx.addMono(I.thud(70, 0.12), ev.slam, 0.7);
fx.addMono(I.boing(), ev.slip - 0.02, 0.45);
fx.addMono(I.noiseSweep(0.5, 2500, 300, { q: 0.8, pink: true }), ev.slip, 0.5);
fx.addMono(I.thud(60, 0.1), ev.slip, 0.6);
fx.addMono(I.pop(1.2), ev.meatGive, 0.3);
fx.addMono(I.bwomp(), ev.meatBack, 0.45);
fx.addMono(I.noiseSweep(0.7, 600, 120, { q: 0.6, pink: true }), ev.ash, 0.7);
fx.addMono(I.thud(55, 0.14), ev.ash, 0.75);
fx.addMono(I.scratch(0.34), ev.scratch, 0.5);
// 码头：水声 + 汽笛
fx.addMono(I.noiseSweep(T(23) - ev.pier, 500, 350, { q: 0.4, pink: true, shape: (x) => Math.sin(Math.PI * x) }), ev.pier, 0.18);
{ const h = I.brassNote(m('D3'), 1.4, { bright: 0.6, seed: 5 }); fx.addMono(h, T(22, 1), 0.22, 0.4); verb.addMono(h, T(22, 1), 0.3); }
for (const t of ev.knock2) fx.addMono(I.woodTick(0.65), t, 0.55, 0.35);
for (const f of ev.flatter) fx.addMono(I.thud(90, 0.08), f, 0.4);
for (const c of [...sc.VO.filter((v) => v.who === 'narr').map((v) => ({ at: v.capAt ?? v.at })), ...sc.extraCaps.map((c) => ({ at: c.t }))]) fx.addMono(I.paperFwip(0.9, Math.round(c.at * 10)), c.at - 0.08, 0.1, -0.3);

// ---------- 混音 ----------
const music = [drums, bass, pad, pluck, suona];
for (const b of [...music, crack, dly]) { MIX.gate(b, 0, synthFrom - 0.01, 0.005); }
for (const b of [...music, crack]) MIX.gate(b, ev.scratch + 0.05, ev.night, 0.01); // 唱片刮停：静
for (const b of [...music, crack]) MIX.gate(b, ev.breath, ev.drop, 0.005); // 敲门后屏息
// 配音时把音乐和歌曲压下去
MIX.duck([drums, bass, pad, pluck, suona, crack], vo, { depth: 0.55, attack: 0.02, release: 0.35, threshold: 0.03 });
MIX.duck([song], vo, { depth: 0.8, attack: 0.02, release: 0.5, threshold: 0.03 });
const stems = {
  vo, song, drums, bass, pad, pluck, suona, fx, crack,
  verb: reverb(verb, { room: 0.78, damp: 0.35 }),
  voVerb: reverb(voVerb, { room: 0.35, damp: 0.5 }),
  dly: pingpong(dly, BEAT * 0.75, 0.3, 3500),
};
MIX.gate(stems.verb, ev.breath, ev.drop, 0.005);
MIX.gate(stems.dly, ev.breath, ev.drop, 0.005);
const GAIN = { vo: 1.6, song: 0.7, drums: 0.55, bass: 0.55, pad: 1.1, pluck: 1.0, suona: 1.8, fx: 0.85, crack: 7, verb: 1, voVerb: 1, dly: 1 };
const out = path.join(__dirname, 'out');
const mix = MIX.mixdown(stems, GAIN, { stemDir: process.env.STEMS ? out : null });
MIX.highpass(mix, 28);
MIX.fadeOut(mix, DURATION - 2.5, DURATION);
const M = MIX.master(mix, 0.8, undefined, { lufs: process.env.LUFS ? parseFloat(process.env.LUFS) : -14 });
MIX.writeWav(path.join(out, 'music.wav'), mix);
console.log(`wrote out/music.wav (${DURATION.toFixed(2)}s, ${M.lufs.toFixed(1)} LUFS)`);
