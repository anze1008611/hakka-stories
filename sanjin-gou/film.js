// 画面：《三斤狗变三伯公》客语版。每一帧只是 t 的函数。
// 客家元素：围龙屋与半月塘、禾坪晒谷、竹丛与芭蕉、凉帽、春联福字、祖先牌位、畚箕、花边（银元）、松口码头火船、唢呐鞭炮。
(function () {
  const U = globalThis.U, G = globalThis.G, Ch = globalThis.Ch, Shots = globalThis.Shots, S = globalThis.SCORE, Studio = globalThis.Studio;
  const { clamp, lerp, ease, pulse } = U;
  const { T, ev, BEAT, clock } = S;
  const W = G.W, H = G.H;
  const GROUND = 900;
  const SERIF = '"Noto Serif CJK SC", "Noto Serif CJK TC", serif';
  const SANS = '"Noto Sans CJK SC", "Noto Sans CJK TC", sans-serif';

  // ---------- 角色 ----------
  const CAST = {
    sanjin: { outfit: 'kameez', shirt: '#4F6A86', trim: '#3B5068', bottoms: 'pants', shorts: '#2F3B4A', skin: '#C2925F', hairStyle: 'short', hair: '#CFCBC2', facialHair: 'stubble', build: 'slim', shoes: '#3A2A22' },
    sanjinRich: { outfit: 'kameez', shirt: '#8E2B2B', trim: '#E8B84B', bottoms: 'pants', shorts: '#2A2320', skin: '#C2925F', hairStyle: 'short', hair: '#CFCBC2', facialHair: 'stubble', build: 'slim', shoes: '#2A2320' },
    afa: { outfit: 'shirt', shirt: '#F1ECDF', bottoms: 'pants', shorts: '#5A4A3A', skin: '#A8744A', hairStyle: 'short', hair: '#1E1A18', build: 'broad', shoes: '#3A2A22' },
    ageng: { outfit: 'kameez', shirt: '#7B3F72', trim: '#E8B84B', bottoms: 'pants', shorts: '#2E2A3A', skin: '#D8A880', hairStyle: 'bun', hair: '#2A2320', build: 'heavy', bangles: '#E8B84B', shoes: '#2A2320' },
    butcher: { outfit: 'tee', shirt: '#EDE6D6', bottoms: 'pants', shorts: '#3B3B44', skin: '#B07A4E', hairStyle: 'buzz', hair: '#222222', facialHair: 'mustache', build: 'heavy', shoes: '#2A2320' },
    v1: { outfit: 'shirt', shirt: '#3E6E9E', bottoms: 'pants', shorts: '#24324A', skin: '#C99A6E', hairStyle: 'bun', hair: '#222222', shoes: '#2A2320' },
    v2: { outfit: 'tee', shirt: '#8A6A44', bottoms: 'pants', shorts: '#3A3A3A', skin: '#B98055', hairStyle: 'short', hair: '#222222', shoes: '#2A2320' },
    kid: { outfit: 'tee', shirt: '#D9643C', bottoms: 'shorts', shorts: '#3E5C7A', skin: '#C99A6E', hairStyle: 'short', hair: '#1A1A1A', shoes: '#2A2320' },
  };
  globalThis.CAST = CAST;

  // 画人，再在同一个坐标系里补上服饰细节（补丁、金钗、凉帽、围裙、草帽……）
  function P(ctx, o, ...extras) {
    Ch.person(ctx, o);
    if (!extras.length) return;
    const s = o.s || 1, seated = o.pose === 'sit' || o.pose === 'floor';
    ctx.save(); ctx.translate(o.x, o.y);
    if (o.pose === 'walk') ctx.translate(0, -Math.abs(Math.sin(2 * Math.PI * (o.walk || 0))) * 12 * s);
    ctx.scale(s * (o.sx || 1), s * (o.sy || 1)); ctx.rotate(o.rot || 0);
    const hip = seated ? 0 : -150, sh = hip - 172, head = [o.headX || 0, sh - 82 + (o.headY || 0)];
    for (const f of extras) if (f) f(ctx, { hip, sh, head, seed: o.seed || 1 });
    ctx.restore();
  }
  const X = {
    // 打着补丁的旧衫
    patches: (ctx, g) => {
      for (const [x, y, w, h, c, k] of [[18, g.sh + 64, 46, 40, '#7E91A6', 1], [-58, g.hip - 34, 42, 36, '#6A7C90', 2]]) {
        G.rrect(ctx, x, y, w, h, 4, { fill: c, lw: 2.5, seed: g.seed + k });
        for (let i = 0; i < 4; i++) G.line(ctx, [[x + 4 + i * (w - 8) / 3, y - 3], [x + 4 + i * (w - 8) / 3, y + 3]], { color: '#2A2320', lw: 1.6, seed: g.seed + 10 + i });
      }
    },
    // 有钱后的瓜皮帽
    skullcap: (ctx, g) => {
      const [hx, hy] = g.head;
      ctx.save(); ctx.beginPath(); ctx.ellipse(hx, hy - 46, 74, 46, 0, Math.PI, 2 * Math.PI); ctx.closePath(); ctx.fillStyle = '#1F1A1C'; ctx.fill(); ctx.lineWidth = 4; ctx.strokeStyle = '#141014'; ctx.stroke(); ctx.restore();
      G.rrect(ctx, hx - 74, hy - 52, 148, 12, 4, { fill: '#2C2428', lw: 2.5, seed: g.seed + 31 });
      G.ellipse(ctx, hx, hy - 96, 10, 9, { fill: '#C8312B', lw: 2.5, seed: g.seed + 32 });
    },
    // 阿梗伯母头上的金钗、耳环
    hairpin: (ctx, g) => {
      const [hx, hy] = g.head;
      G.line(ctx, [[hx - 58, hy - 92], [hx + 52, hy - 112]], { color: '#E8B84B', lw: 6, seed: g.seed + 41 });
      G.ellipse(ctx, hx + 56, hy - 113, 9, 9, { fill: '#D33B2F', lw: 2.5, seed: g.seed + 42 });
      G.ellipse(ctx, hx - 62, hy - 91, 7, 7, { fill: '#E8B84B', lw: 2, seed: g.seed + 43 });
    },
    earrings: (ctx, g) => { const [hx, hy] = g.head; for (const sd of [-1, 1]) G.ellipse(ctx, hx + sd * 74, hy + 22, 7, 9, { fill: '#E8B84B', lw: 2, seed: g.seed + 50 + sd }); },
    // 卖肉的围裙
    apron: (ctx, g) => {
      G.line(ctx, [[-40, g.sh + 6], [-36, g.sh + 52]], { color: '#8A8478', lw: 4, seed: g.seed + 61 });
      G.line(ctx, [[40, g.sh + 6], [36, g.sh + 52]], { color: '#8A8478', lw: 4, seed: g.seed + 62 });
      G.rrect(ctx, -64, g.sh + 50, 128, 200, 10, { fill: '#C9C2B2', lw: 3.5, seed: g.seed + 63, hatch: { color: 'rgba(120,40,40,0.18)', gap: 11 } });
      G.ellipse(ctx, 18, g.sh + 140, 14, 9, { fill: '#B5524A', lw: 0, seed: g.seed + 64 });
    },
    // 南洋草帽
    strawHat: (ctx, g) => {
      const [hx, hy] = g.head;
      G.ellipse(ctx, hx, hy - 54, 118, 20, { fill: '#E3C57E', lw: 3.5, seed: g.seed + 71, hatch: { color: 'rgba(120,80,30,0.3)', gap: 6 } });
      G.rrect(ctx, hx - 60, hy - 112, 120, 58, 18, { fill: '#E3C57E', lw: 3.5, seed: g.seed + 72, hatch: { color: 'rgba(120,80,30,0.3)', gap: 6 } });
      G.rrect(ctx, hx - 60, hy - 72, 120, 14, 3, { fill: '#2A2320', lw: 2, seed: g.seed + 73 });
    },
    // 客家凉帽：竹编平顶 + 垂下的蓝布帘（脸前留空）
    liangmao: (ctx, g) => {
      const [hx, hy0] = g.head, hy = hy0 - 52;
      for (const sd of [-1, 1]) G.poly(ctx, [[hx + sd * 70, hy + 6], [hx + sd * 132, hy + 4], [hx + sd * 126, hy + 96], [hx + sd * 76, hy + 88]], { fill: '#2E4A6E', lw: 3, seed: g.seed + 80 + sd, hatch: { color: 'rgba(0,0,0,0.25)', gap: 7, angle: 1.4 } });
      G.ellipse(ctx, hx, hy, 138, 23, { fill: '#D9B776', lw: 3.5, seed: g.seed + 83, hatch: { color: 'rgba(120,80,30,0.35)', gap: 6 } });
      G.ellipse(ctx, hx, hy - 2, 46, 10, { fill: '#C79E5B', lw: 2.5, seed: g.seed + 84 });
    },
  };

  // 对口型：配音的音量包络 → 嘴形
  const mouthOf = (t, who, base) => { const v = S.talk(t, who); if (v < 0) return base; return v > 0.42 ? 'open' : v > 0.14 ? 'o' : 'flat'; };
  const talking = (t, who) => S.talk(t, who) >= 0;
  const VOid = (id) => S.VO.find((v) => v.id === id);
  const bubVO = (ctx, t, id, x, y, tx, ty, size = 50) => { const v = VOid(id); G.bubble(ctx, v.hak, x, y, tx, ty, t, v.at - 0.05, v.end + 0.35, { size }); };
  const hop = (t, amp) => amp * Math.abs(Math.sin(Math.PI * clock.phase(t)));

  // ---------- 布景零件 ----------
  function sky(ctx, top = '#BFD9E6', bottom = '#EEF1E2') {
    const g = ctx.createLinearGradient(0, 0, 0, H); g.addColorStop(0, top); g.addColorStop(1, bottom);
    ctx.fillStyle = g; ctx.fillRect(-300, -300, W + 600, H + 600);
  }
  function hills(ctx, y0, seed, col = '#6FA07A', far = true) {
    if (far) G.poly(ctx, [[-100, y0 - 20], [300, y0 - 210], [640, y0 - 120], [1000, y0 - 250], [1400, y0 - 140], [1760, y0 - 230], [2020, y0 - 90], [2020, y0 + 300], [-100, y0 + 300]], { fill: '#A9C4B0', lw: 3, seed: seed + 50 });
    if (far) { ctx.save(); ctx.globalAlpha = 0.55; ctx.fillStyle = '#F2F3EC'; ctx.fillRect(-100, y0 - 110, W + 200, 60); ctx.restore(); }
    G.poly(ctx, [[-100, y0 + 40], [220, y0 - 120], [520, y0 - 30], [860, y0 - 170], [1200, y0 - 60], [1520, y0 - 150], [2020, y0 - 20], [2020, y0 + 300], [-100, y0 + 300]], { fill: col, lw: 4, seed, hatch: { color: 'rgba(0,0,0,0.12)', gap: 10 } });
  }
  function ground(ctx, y, col = '#E3D2AE', seed = 4) {
    G.poly(ctx, [[-120, y], [2040, y], [2040, H + 200], [-120, H + 200]], { fill: col, lw: 4, seed, hatch: { color: 'rgba(120,80,40,0.14)', gap: 9 } });
  }
  function couplet(ctx, x, y, h, text, seed) {
    G.rrect(ctx, x, y, 54, h, 3, { fill: '#C8312B', lw: 3, seed });
    const ch = text.split('');
    ch.forEach((c, i) => G.text(ctx, c, x + 27, y + 46 + i * (h - 30) / ch.length, { size: 34, fam: SERIF, color: '#F2C14E', align: 'center', boil: 0.3 }));
  }
  function lantern(ctx, x, y, s, t, seed, lit = true) {
    const sw = Math.sin(t * 2 + seed) * 0.06;
    ctx.save(); ctx.translate(x, y); ctx.rotate(sw); ctx.scale(s, s);
    if (lit) { const g = ctx.createRadialGradient(0, 30, 10, 0, 30, 150); g.addColorStop(0, 'rgba(255,190,90,0.35)'); g.addColorStop(1, 'rgba(255,190,90,0)'); ctx.fillStyle = g; ctx.fillRect(-150, -120, 300, 300); }
    G.line(ctx, [[0, -60], [0, -20]], { color: '#2A2320', lw: 3, seed });
    G.ellipse(ctx, 0, 30, 46, 52, { fill: '#D8352C', lw: 4, seed: seed + 1, hatch: { color: 'rgba(90,0,0,0.25)', gap: 8, angle: 1.57 } });
    G.rrect(ctx, -22, -24, 44, 10, 3, { fill: '#E8B84B', lw: 2.5, seed: seed + 2 });
    G.rrect(ctx, -22, 76, 44, 10, 3, { fill: '#E8B84B', lw: 2.5, seed: seed + 3 });
    for (let k = -1; k <= 1; k++) G.line(ctx, [[k * 8, 86], [k * 8, 120]], { color: '#E8B84B', lw: 3, seed: seed + 4 + k });
    ctx.restore();
  }
  function bamboo(ctx, x, y, h, t, seed) {
    for (let i = 0; i < 7; i++) {
      const bx = x + (i - 3) * 22 + G.rnd(i, seed) * 10, sw = Math.sin(t * 1.3 + i + seed) * 8, hh = h * (0.75 + G.rnd(i, seed + 1) * 0.35);
      G.line(ctx, [[bx, y], [bx + sw * 0.5, y - hh * 0.5], [bx + sw, y - hh]], { color: '#5E8A4A', lw: 7, seed: seed + i });
      for (let k = 1; k < 5; k++) G.line(ctx, [[bx - 5 + sw * k / 5, y - hh * k / 5], [bx + 5 + sw * k / 5, y - hh * k / 5]], { color: '#3E6A34', lw: 3, seed: seed + 20 + i * 5 + k });
      for (let k = 0; k < 4; k++) { const ly = y - hh * (0.55 + k * 0.13), lx = bx + sw * (0.55 + k * 0.13), d = k % 2 ? 1 : -1; G.poly(ctx, [[lx, ly], [lx + d * 60, ly - 14], [lx + d * 66, ly - 4]], { fill: '#6FA055', lw: 2.5, seed: seed + 40 + i * 4 + k }); }
    }
  }
  function banana(ctx, x, y, s, t, seed) {
    ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
    G.poly(ctx, [[-16, 0], [16, 0], [10, -260], [-10, -260]], { fill: '#8A9A5A', lw: 4, seed, hatch: { color: 'rgba(0,0,0,0.15)', gap: 9, angle: 1.57 } });
    for (let k = 0; k < 6; k++) {
      const a = -Math.PI / 2 + (k - 2.5) * 0.48 + Math.sin(t * 1.1 + k) * 0.04, L = 210 - Math.abs(k - 2.5) * 14;
      const ex = Math.cos(a) * L, ey = -260 + Math.sin(a) * L * 0.75 + 60;
      ctx.save(); ctx.translate(0, -260); ctx.rotate(a + Math.PI / 2);
      G.poly(ctx, [[0, 0], [-34, -L * 0.45], [-12, -L], [10, -L * 0.98], [34, -L * 0.4]], { fill: k % 2 ? '#7DB060' : '#6A9E50', lw: 3.5, seed: seed + k, hatch: { color: 'rgba(0,0,0,0.15)', gap: 12, angle: 0.4 } });
      ctx.restore(); void ex; void ey;
    }
    ctx.restore();
  }
  function chicken(ctx, x, y, t, seed, flip = 1) {
    const peck = Math.max(0, Math.sin(t * 5 + seed * 1.7)) ** 6;
    ctx.save(); ctx.translate(x, y); ctx.scale(flip, 1);
    G.ellipse(ctx, 0, -30, 34, 26, { fill: '#F4EEE0', lw: 3, seed });
    G.poly(ctx, [[-30, -40], [-52, -60], [-44, -28]], { fill: '#F4EEE0', lw: 3, seed: seed + 1 });
    const hx = 30 + peck * 10, hy = -54 + peck * 40;
    G.ellipse(ctx, hx, hy, 15, 15, { fill: '#F4EEE0', lw: 3, seed: seed + 2 });
    G.poly(ctx, [[hx - 4, hy - 14], [hx + 2, hy - 24], [hx + 8, hy - 13]], { fill: '#D8352C', lw: 2, seed: seed + 3 });
    G.poly(ctx, [[hx + 13, hy - 2], [hx + 26, hy + 3], [hx + 13, hy + 7]], { fill: '#E8B84B', lw: 2, seed: seed + 4 });
    for (const lx of [-8, 8]) G.line(ctx, [[lx, -6], [lx, 4]], { color: '#C99A3A', lw: 3, seed: seed + 5 + lx });
    ctx.restore();
  }
  function grainMat(ctx, x, y, w, seed) {
    G.poly(ctx, [[x, y], [x + w, y], [x + w + 40, y + 70], [x - 40, y + 70]], { fill: '#D7B25C', lw: 3.5, seed, hatch: { color: 'rgba(140,90,20,0.3)', gap: 6, angle: 0.2 } });
  }
  function smoke(ctx, x, y, t, seed) {
    for (let k = 0; k < 4; k++) { const a = ((t * 0.35 + k / 4 + seed) % 1); ctx.save(); ctx.globalAlpha = 0.45 * (1 - a); G.ellipse(ctx, x + Math.sin(a * 6 + seed) * 20 + a * 40, y - a * 180, 16 + a * 34, 12 + a * 22, { fill: '#F0F0EA', lw: 0, seed: seed + k }); ctx.restore(); }
  }
  function weilongwu(ctx, cx, y, t) {
    for (let k = 3; k >= 1; k--) {
      const r = 330 + k * 150;
      const pts = []; for (let i = 0; i <= 24; i++) { const a = Math.PI + (i / 24) * Math.PI; pts.push([cx + Math.cos(a) * r * 1.5, y - 160 + Math.sin(a) * r * 0.42]); }
      G.shape(ctx, [...pts, [cx + r * 1.5, y - 140], [cx - r * 1.5, y - 140]], { fill: k % 2 ? '#5C5F66' : '#6B6E74', lw: 4, seed: 200 + k, hatch: { color: 'rgba(0,0,0,0.2)', gap: 7, angle: 0.2 } });
      G.shape(ctx, pts.map(([x, yy]) => [x, yy + 26]), { fill: '#F2EEE3', lw: 3, seed: 210 + k, closed: false });
    }
    smoke(ctx, cx - 520, y - 360, t, 0.1); smoke(ctx, cx + 600, y - 380, t, 0.6);
    G.rrect(ctx, cx - 720, y - 250, 1440, 250, 4, { fill: '#F4F0E6', lw: 5, seed: 220, hatch: { color: 'rgba(120,100,70,0.1)', gap: 12 } });
    G.poly(ctx, [[cx - 760, y - 250], [cx - 700, y - 320], [cx + 700, y - 320], [cx + 760, y - 250]], { fill: '#55585F', lw: 5, seed: 221, hatch: { color: 'rgba(0,0,0,0.25)', gap: 6, angle: 1.4 } });
    G.poly(ctx, [[cx - 200, y - 300], [cx - 150, y - 380], [cx + 150, y - 380], [cx + 200, y - 300]], { fill: '#4A4D54', lw: 5, seed: 222, hatch: { color: 'rgba(0,0,0,0.3)', gap: 6, angle: 1.4 } });
    // 门楼翘角
    for (const sd of [-1, 1]) G.poly(ctx, [[cx + sd * 150, y - 380], [cx + sd * 212, y - 400], [cx + sd * 196, y - 372]], { fill: '#4A4D54', lw: 4, seed: 228 + sd });
    G.rrect(ctx, cx - 160, y - 300, 320, 300, 3, { fill: '#EAE3D2', lw: 4, seed: 223 });
    G.rrect(ctx, cx - 80, y - 210, 160, 210, 3, { fill: '#7A3B26', lw: 4, seed: 224, hatch: { color: 'rgba(0,0,0,0.2)', gap: 9, angle: 1.57 } });
    G.rrect(ctx, cx - 90, y - 285, 180, 50, 3, { fill: '#2A2A2E', lw: 3, seed: 225 });
    G.text(ctx, '李氏宗祠', cx, y - 247, { size: 30, fam: SERIF, color: '#E8C36A', align: 'center', boil: 0.3 });
    couplet(ctx, cx - 150, y - 220, 210, '耕读传家', 226); couplet(ctx, cx + 96, y - 220, 210, '忠厚继世', 227);
    lantern(ctx, cx - 120, y - 300, 0.55, t, 232, false); lantern(ctx, cx + 120, y - 300, 0.55, t, 236, false);
    for (const dx of [-560, -400, 400, 560]) G.rrect(ctx, cx + dx - 30, y - 200, 60, 60, 3, { fill: '#3A3C42', lw: 3, seed: 230 + dx });
  }
  function pond(ctx, cx, y, t) {
    const pts = []; for (let i = 0; i <= 30; i++) { const a = (i / 30) * Math.PI; pts.push([cx + Math.cos(a) * 820, y + Math.sin(a) * 120]); }
    G.shape(ctx, pts, { fill: '#7FB0B9', lw: 4, seed: 240, hatch: { color: 'rgba(255,255,255,0.35)', gap: 14, angle: 0.05 } });
    for (let k = 0; k < 2; k++) { const dx = cx - 300 + k * 140 + Math.sin(t * 0.6 + k) * 40, dy = y + 50 + k * 18; G.ellipse(ctx, dx, dy, 26, 12, { fill: '#F4EEE0', lw: 2.5, seed: 250 + k }); G.ellipse(ctx, dx + 22, dy - 14, 9, 9, { fill: '#2E7A5A', lw: 2, seed: 252 + k }); }
  }
  function villageSet(ctx, t) {
    sky(ctx); hills(ctx, 520, 10);
    bamboo(ctx, 110, 700, 420, t, 260); bamboo(ctx, 1830, 690, 380, t, 270);
    weilongwu(ctx, W / 2, 700, t);
    ground(ctx, 700, '#E3D2AE');
    pond(ctx, W / 2, 760, t);
    banana(ctx, 1720, 760, 0.9, t, 280);
    grainMat(ctx, 140, 790, 300, 290);
    chicken(ctx, 300, 790, t, 3); chicken(ctx, 430, 820, t + 0.7, 7, -1);
  }

  // ---------- 字幕、印章 ----------
  function subtitles(ctx, t) {
    let line = null, a0 = 0, a1 = 0;
    for (const v of S.VO) { const s0 = v.capAt ?? v.at - 0.05, s1 = v.capEnd ?? v.end + 0.3; if (t >= s0 && t < s1) { line = v.zh; a0 = s0; a1 = s1; } }
    for (const c of S.extraCaps) if (t >= c.t && t < c.end) { line = c.zh; a0 = c.t; a1 = c.end; }
    if (!line) return;
    const al = Math.min(clamp((t - a0) / 0.12), clamp((a1 - t) / 0.15));
    ctx.save(); ctx.globalAlpha = al;
    ctx.font = `500 38px ${SANS}`; const w = ctx.measureText(line).width + 56;
    ctx.fillStyle = 'rgba(25,18,12,0.62)';
    ctx.beginPath(); ctx.roundRect(W / 2 - w / 2, H - 98, w, 60, 12); ctx.fill();
    ctx.fillStyle = '#FFF6E0'; ctx.textAlign = 'center'; ctx.fillText(line, W / 2, H - 55);
    ctx.restore();
  }
  function narrCaptions(ctx, t) {
    for (const v of S.VO) if (v.who === 'narr') G.caption(ctx, { t: v.capAt ?? v.at - 0.1, end: v.capEnd ?? v.end + 0.6, text: v.hak, x: 70, y: 64, rot: -0.02, size: 50 }, t);
    for (const c of S.extraCaps) G.caption(ctx, { t: c.t, end: c.end, text: c.hak, x: 70, y: 64, rot: -0.02, size: 50 }, t);
  }
  function seals(ctx, t) {
    for (const s of S.seals) {
      if (t < s.t0 || t > s.t1) continue;
      const u = ease.outBack(clamp((t - s.t0 - 0.15) / 0.18), 2.4), out = clamp((s.t1 - t) / 0.2);
      if (u <= 0) continue;
      ctx.save(); ctx.globalAlpha = out; ctx.translate(W - 150, 140); ctx.rotate(0.06); ctx.scale(lerp(2, 1, u), lerp(2, 1, u));
      G.rrect(ctx, -62, -92, 124, 184, 10, { fill: '#B8282A', lw: 4, seed: 1600 + s.n.charCodeAt(0) % 7, hatch: { color: 'rgba(255,255,255,0.08)', gap: 7 } });
      ctx.strokeStyle = '#F4E2C8'; ctx.lineWidth = 3; ctx.strokeRect(-52, -82, 104, 164);
      G.text(ctx, s.n, 0, -10, { size: 76, fam: SERIF, color: '#F7EBD3', align: 'center' });
      G.text(ctx, s.w, 0, 56, { size: 36, fam: SERIF, color: '#F7EBD3', align: 'center' });
      ctx.restore();
    }
  }

  // ---------- 镜头 ----------
  function title(ctx, t) {
    ctx.fillStyle = '#F4EDE0'; ctx.fillRect(0, 0, W, H);
    G.hatch(ctx, [0, 0, W, H], { color: 'rgba(160,120,70,0.06)', gap: 16 });
    // 水墨远山 + 围屋剪影
    ctx.save(); ctx.globalAlpha = 0.22;
    G.poly(ctx, [[0, 860], [260, 700], [520, 790], [860, 640], [1200, 760], [1500, 660], [1920, 800], [1920, 1080], [0, 1080]], { fill: '#6E7F78', lw: 0, seed: 7 });
    const pts = []; for (let i = 0; i <= 20; i++) { const a = Math.PI + (i / 20) * Math.PI; pts.push([W / 2 + Math.cos(a) * 520, 900 + Math.sin(a) * 120]); }
    G.shape(ctx, pts, { fill: '#4A4D54', lw: 0, seed: 8 });
    ctx.restore();
    const n = S.titleNotes.length, gap = 220, x0 = W / 2 - ((n - 1) * gap) / 2;
    S.titleNotes.forEach((c, i) => {
      const a = t - c.t; if (a < 0) return;
      const sc = lerp(2.4, 1, ease.outBack(clamp(a / 0.16), 2.2));
      const rot = (G.rnd(i, 3) - 0.5) * 0.18;
      ctx.save(); ctx.translate(x0 + i * gap, 430); ctx.rotate(Math.PI / 4 + rot); ctx.scale(sc, sc);
      G.rrect(ctx, -82, -82, 164, 164, 6, { fill: i === 3 ? '#B8282A' : '#D33B2F', lw: 4, seed: 300 + i, hatch: { color: 'rgba(90,0,0,0.2)', gap: 9 } });
      ctx.rotate(-Math.PI / 4);
      G.text(ctx, c.ch, 0, 44, { size: 128, fam: SERIF, color: '#F5CE63', align: 'center', boil: 0.4 });
      ctx.restore();
    });
    const sa = clamp((t - T(1, 2)) / 0.5);
    if (sa > 0) {
      G.text(ctx, '广东梅县松口 · 客家民间故事', W / 2, 700, { size: 54, fam: SERIF, color: '#5A4636', align: 'center', alpha: sa });
      G.text(ctx, '客语版', W / 2, 780, { size: 40, fam: SERIF, color: '#B8282A', align: 'center', alpha: sa });
    }
  }

  // 村口：三斤狗走进来，细伢仔带头笑他
  function village(ctx, t) {
    villageSet(ctx, t);
    const w = Ch.walk(t, { x0: -150, speed: 230, t0: ev.walkIn, stride: 230 });
    const walking = w.x < 640, x = Math.min(w.x, 640);
    const laughing = t >= VOid('17').at;
    P(ctx, { x, y: GROUND + 60, s: 0.95, pose: walking ? 'walk' : 'stand', walk: w.walk, style: CAST.sanjin, brows: laughing ? 'worried' : 'neutral', mouth: laughing ? 'wavy' : 'flat', look: laughing ? 1 : 0, seed: 400 }, X.patches);
    const people = [['v1', 1250, 0.9, 1, X.liangmao], ['v2', 1470, 0.95, 2, null], ['kid', 1070, 0.62, 3, null]];
    for (const [who, px, s, i, ex] of people) {
      const l = laughing ? hop(t + i * 0.1, 12) : 0;
      P(ctx, { x: px, y: GROUND + 60 - l, s, sx: -1, pose: 'stand', style: CAST[who], gesture: laughing ? (who === 'kid' ? 'point' : 'clap') : null, eyes: laughing ? 'happy' : 'normal', mouth: who === 'kid' ? mouthOf(t, 'kid', laughing ? 'grin' : 'smile') : laughing ? 'grin' : 'smile', headRot: laughing ? Math.sin(t * 14 + i) * 0.06 : 0, seed: 420 + i * 30 }, ex);
    }
    bubVO(ctx, t, '17', 1000, 470, 1060, 560);
  }

  // 消息传开：乡亲们往三伯公家跑
  function rumor(ctx, t) {
    villageSet(ctx, t);
    const runners = [['v2', 0, 260], ['kid', 0.25, 330], ['butcher', 0.5, 240], ['v1', 0.8, 250]];
    runners.forEach(([who, d, sp], k) => {
      const w = Ch.walk(t, { x0: -200 - k * 60, speed: sp, t0: ev.rumor + d, stride: 200 });
      if (t < ev.rumor + d) return;
      P(ctx, { x: w.x, y: GROUND + 40 + k * 18, s: who === 'kid' ? 0.6 : 0.88, pose: 'walk', walk: w.walk * 1.4, style: CAST[who], eyes: 'wide', mouth: 'open', brows: 'up', look: 1, seed: 700 + k * 30 }, who === 'v1' ? X.liangmao : who === 'butcher' ? X.apron : null);
      const a = (t - ev.rumor - d) % 1;
      if (a < 0.5) G.text(ctx, '！', w.x + 40, GROUND - 330 + k * 18 - (who === 'kid' ? -110 : 0) - a * 30, { size: 70, fam: SERIF, color: '#C8312B', align: 'center', alpha: 1 - a * 2 });
    });
  }

  // 笑点一：借米，门摔上
  function door(ctx, t) {
    ctx.fillStyle = '#EDE6D6'; ctx.fillRect(-200, -200, W + 400, H + 400);
    G.hatch(ctx, [0, 0, W, H], { color: 'rgba(120,100,70,0.1)', gap: 14 });
    G.poly(ctx, [[-50, 0], [W + 50, 0], [W + 50, 120], [-50, 120]], { fill: '#55585F', lw: 5, seed: 500, hatch: { color: 'rgba(0,0,0,0.3)', gap: 6, angle: 1.4 } });
    ground(ctx, 960, '#CDBB98', 501);
    // 墙角的咸菜坛、晒着的菜干
    for (const [jx, s] of [[180, 1], [280, 0.8]]) { G.ellipse(ctx, jx, 900 - 50 * s, 60 * s, 70 * s, { fill: '#7A5A3A', lw: 4, seed: 505 + jx, hatch: { color: 'rgba(0,0,0,0.2)', gap: 8 } }); G.rrect(ctx, jx - 30 * s, 900 - 130 * s, 60 * s, 22 * s, 6, { fill: '#5A4028', lw: 3, seed: 506 + jx }); }
    G.line(ctx, [[60, 220], [520, 240]], { color: '#5A4028', lw: 3, seed: 507 });
    for (let i = 0; i < 6; i++) G.rrect(ctx, 90 + i * 72, 228 + i * 3, 24, 90 + (i % 3) * 18, 8, { fill: '#8A7A3A', lw: 2.5, seed: 508 + i });
    const dx = 1150, dy = 260, dw = 440, dh = 700;
    G.rrect(ctx, dx - 30, dy - 30, dw + 60, dh + 30, 4, { fill: '#5E3A22', lw: 5, seed: 502 });
    const open = t < ev.doorOpen ? 0 : t < ev.slam ? ease.outCubic(clamp((t - ev.doorOpen) / 0.3)) : 1 - ease.inCubic(clamp((t - ev.slam + 0.08) / 0.08));
    ctx.save(); ctx.beginPath(); ctx.rect(dx, dy, dw, dh); ctx.clip();
    ctx.fillStyle = '#3A2A22'; ctx.fillRect(dx, dy, dw, dh);
    if (open > 0.05 && t < ev.slam + 0.05) {
      P(ctx, { x: dx + dw / 2, y: dy + dh + 40, s: 1.1, sx: -1, pose: 'stand', style: CAST.ageng, crossArms: true, brows: 'determined', mouth: mouthOf(t, 'ageng', 'flat'), headRot: talking(t, 'ageng') ? Math.sin(t * 18) * 0.08 : 0, seed: 520 }, X.hairpin, X.earrings);
    }
    ctx.restore();
    for (const sd of [0, 1]) {
      const pw = (dw / 2) * (1 - open * 0.85);
      const x = sd === 0 ? dx : dx + dw - pw;
      G.rrect(ctx, x, dy, pw, dh, 3, { fill: '#8E4B2A', lw: 4, seed: 530 + sd, hatch: { color: 'rgba(0,0,0,0.18)', gap: 10, angle: 1.57 } });
      if (pw > 120) {
        ctx.save(); ctx.translate(x + pw / 2, dy + 230); ctx.rotate(Math.PI / 4);
        G.rrect(ctx, -60, -60, 120, 120, 4, { fill: '#D33B2F', lw: 3, seed: 540 + sd }); ctx.rotate(-Math.PI / 4);
        G.text(ctx, '福', 0, 30, { size: 84, fam: SERIF, color: '#F5CE63', align: 'center', boil: 0.3 }); ctx.restore();
      }
    }
    const slammed = t >= ev.slam;
    P(ctx, { x: 560, y: GROUND + 60, s: 1.05, pose: 'stand', style: CAST.sanjin, handR: [190, -300], eyes: slammed ? 'wide' : 'normal', brows: slammed ? 'worried' : 'up', mouth: mouthOf(t, 'sanjin', slammed ? 'o' : 'smile'), look: 1, sweat: slammed ? 0.8 : 0, seed: 400, sy: slammed ? 1 - 0.08 * pulse(t, ev.slam, 6) : 1 }, X.patches);
    G.ellipse(ctx, 762, 628, 60, 26, { fill: '#F3F0E8', lw: 4, seed: 550 });
    G.ellipse(ctx, 762, 620, 48, 10, { fill: '#D6D0C2', lw: 2.5, seed: 551 });
    for (const k of ev.knock1) { const a = t - k; if (a >= 0 && a < 0.3) G.text(ctx, '咚', dx - 70 + (k - ev.knock1[0]) * 120, dy + 120 - a * 60, { size: 60, fam: SERIF, color: '#5E3A22', align: 'center', alpha: 1 - a / 0.3 }); }
    if (slammed && t < ev.slam + 0.5) { const a = t - ev.slam; ctx.save(); ctx.translate(dx + dw / 2, dy + 100); ctx.scale(1 + a, 1 + a); G.text(ctx, '砰！', 0, 0, { size: 150, fam: SERIF, color: '#C8312B', align: 'center', stroke: '#2A2320', strokeW: 10, alpha: 1 - a * 1.8 }); ctx.restore(); }
    bubVO(ctx, t, '08', 560, 300, 580, 420);
    bubVO(ctx, t, '11', 1250, 200, 1330, 400);
  }

  // 笑点二：金钗，滑进水沟
  function ditch(ctx, t) {
    sky(ctx, '#C9DDE3', '#EFF0E2'); hills(ctx, 480, 12, '#7CA77F');
    bamboo(ctx, 1840, 640, 360, t, 610);
    ground(ctx, 640, '#D9C69E', 600);
    G.poly(ctx, [[760, 640], [1160, 640], [1200, H + 50], [720, H + 50]], { fill: '#6E9FAE', lw: 4, seed: 601, hatch: { color: 'rgba(255,255,255,0.3)', gap: 16, angle: 0.1 } });
    G.rrect(ctx, 700, 830, 520, 30, 8, { fill: '#9A7048', lw: 4, seed: 602, hatch: { color: 'rgba(60,30,10,0.2)', gap: 8 } });
    // 阿梗伯母：头上没了金钗
    P(ctx, { x: 300, y: GROUND + 40, s: 1, pose: 'stand', style: CAST.ageng, gesture: t >= ev.accuse ? 'point' : 'akimbo', brows: 'determined', mouth: mouthOf(t, 'ageng', t >= ev.godSign ? 'grin' : 'smirk'), headRot: talking(t, 'ageng') ? Math.sin(t * 16) * 0.06 : 0, seed: 520 }, X.earrings);
    let x, y, rot = 0, pose = 'stand', walk = 0, eyes = 'normal', mouth = mouthOf(t, 'sanjin', 'flat'), brows = 'worried';
    if (t < ev.plank) { x = 640; y = GROUND - 30; }
    else if (t < ev.slip) { const u = (t - ev.plank) / (ev.slip - ev.plank); x = lerp(640, 930, u); y = 840; pose = 'walk'; walk = (t - ev.plank) * 2.2; brows = 'determined'; }
    else { const a = t - ev.slip; x = 960 + Math.min(a, 0.5) * 60; /* 掉进水沟后只漂一小段，不漂出沟外 */ y = 880 + Math.min(1, a / 0.35) ** 2 * 260; rot = 0.45 + Math.min(1, a / 0.3) * 0.35; eyes = 'wide'; mouth = 'o'; }
    if (t >= ev.slip) {
      // 只在水沟里（和地平线以上）画：身子不会穿到岸上
      ctx.save(); ctx.beginPath(); ctx.rect(-100, -100, W + 200, 740); ctx.moveTo(760, 600); ctx.lineTo(1160, 600); ctx.lineTo(1185, 900); ctx.lineTo(735, 900); ctx.closePath(); ctx.clip();
      P(ctx, { x, y, s: 0.95, rot, pose, walk, style: CAST.sanjin, eyes, mouth, brows, handL: [-160, -380], handR: [160, -390], seed: 400 }, X.patches);
      ctx.restore();
      const a = t - ev.slip - 0.25;
      if (a > 0) for (let i = 0; i < 12; i++) { const vx = (G.rnd(i, 7) - 0.5) * 700, vy = -500 - G.rnd(i, 8) * 400; const px = 960 + vx * a, py = 960 + vy * a + 1400 * a * a; if (py < 1100) G.ellipse(ctx, px, py, 14, 18, { fill: '#BFE0EA', lw: 2.5, seed: 610 + i }); }
    } else {
      P(ctx, { x, y, s: 0.95, rot, pose, walk, style: CAST.sanjin, eyes, mouth, brows, look: -0.6, gesture: t < ev.plank && t > T(11, 2) ? 'shrug' : null, seed: 400 }, X.patches);
    }
    if (t >= ev.slip && t < ev.slip + 0.6) { const a = t - ev.slip; ctx.save(); ctx.translate(1060, 520); ctx.rotate(-0.12); const sc = lerp(1.6, 1, ease.outBack(clamp(a / 0.12), 2)); ctx.scale(sc, sc); G.text(ctx, '哧溜！', 0, 0, { size: 150, fam: SERIF, color: '#2F6E9E', align: 'center', stroke: '#F4EDE0', strokeW: 12, alpha: 1 - clamp((a - 0.4) / 0.2) }); ctx.restore(); }
    const sign = t >= ev.godSign;
    // 三个乡亲拉开站位；最右边的 v2 指天（“神明显灵”），手臂不会横穿 v1 的身子
    for (const [who, px, i, s, ex] of [['v2', 1805, 1, 0.95, null], ['v1', 1590, 0, 0.95, X.liangmao], ['kid', 1270, 2, 0.6, null]]) {
      const l = sign ? hop(t + i * 0.15, 14) : 0;
      P(ctx, { x: px, y: GROUND + 40 - l, s, sx: -1, pose: 'stand', style: CAST[who], gesture: sign ? (who === 'v2' ? 'pointUp' : 'point') : t >= ev.slip ? 'clap' : null, eyes: sign ? 'wide' : 'normal', mouth: who === 'v1' ? mouthOf(t, 'v1', sign ? 'open' : 'flat') : sign ? 'open' : 'flat', seed: 620 + i * 30 }, ex);
    }
    bubVO(ctx, t, '12', 560, 250, 380, 420);
    bubVO(ctx, t, '09', 780, 330, 870, 470);
    bubVO(ctx, t, '18', 1500, 250, 1480, 420);
  }

  // 笑点三：年三十暗晡，赊肉
  function stall(ctx, t) {
    ctx.fillStyle = '#E6D7BC'; ctx.fillRect(-200, -200, W + 400, H + 400);
    G.hatch(ctx, [0, 0, W, H], { color: 'rgba(120,90,50,0.1)', gap: 14 });
    G.poly(ctx, [[-50, 60], [W + 50, 60], [W + 50, 170], [-50, 200]], { fill: '#6B4A2E', lw: 5, seed: 700, hatch: { color: 'rgba(0,0,0,0.25)', gap: 8, angle: 1.4 } });
    lantern(ctx, 300, 260, 0.9, t, 710); lantern(ctx, 1640, 260, 0.9, t, 720);
    couplet(ctx, 1780, 300, 420, '生意兴隆', 730);
    // 挂着的一串鞭炮
    G.line(ctx, [[1520, 180], [1520, 520]], { color: '#5A2A1A', lw: 3, seed: 735 });
    for (let i = 0; i < 11; i++) for (const sd of [-1, 1]) G.rrect(ctx, 1520 + sd * 16 - 9, 200 + i * 30, 18, 26, 3, { fill: '#D33B2F', lw: 2, seed: 736 + i * 2 + sd });
    for (let i = 0; i < 4; i++) {
      const hx = 1000 + i * 130, sw = Math.sin(t * 2.4 + i) * 4;
      G.line(ctx, [[hx, 180], [hx + sw, 260]], { color: '#2A2320', lw: 3, seed: 740 + i });
      G.rrect(ctx, hx - 45 + sw, 260, 90, 150 - (i % 2) * 30, 22, { fill: '#E49A8C', lw: 4, seed: 750 + i, hatch: { color: 'rgba(160,50,50,0.25)', gap: 8 } });
      G.rrect(ctx, hx - 45 + sw, 260, 90, 34, 12, { fill: '#F5E6D6', lw: 3, seed: 760 + i });
    }
    const backT = ev.meatBack, ashT = ev.ash;
    P(ctx, { x: 1250, y: GROUND + 40, s: 1.05, sx: -1, pose: 'stand', style: CAST.butcher, handL: t >= ashT - 0.5 && t < ashT + 0.4 ? [lerp(160, 330, ease.outCubic(clamp((t - ashT + 0.3) / 0.3))), -340] : [150, -270], eyes: t >= backT ? 'normal' : 'happy', brows: t >= backT ? 'determined' : 'neutral', mouth: mouthOf(t, 'butcher', t >= ashT ? 'smirk' : t >= backT ? 'flat' : 'smile'), seed: 770 }, X.apron);
    G.rrect(ctx, 820, 700, 760, 60, 8, { fill: '#B7905E', lw: 5, seed: 780, hatch: { color: 'rgba(80,40,10,0.2)', gap: 9 } });
    G.rrect(ctx, 860, 760, 680, 280, 4, { fill: '#8E6A44', lw: 5, seed: 781 });
    // 案板上的砧板和刀
    G.ellipse(ctx, 1380, 690, 110, 22, { fill: '#C9A66E', lw: 4, seed: 782 });
    G.poly(ctx, [[1330, 670], [1420, 660], [1424, 690], [1334, 694]], { fill: '#C9CED3', lw: 3, seed: 783 });
    G.rrect(ctx, 1420, 668, 50, 16, 5, { fill: '#5A3A22', lw: 2.5, seed: 784 });
    const sad = t >= backT;
    P(ctx, { x: 470, y: GROUND + 40, s: 1.05, pose: 'stand', style: CAST.sanjin, handR: [230, -290], eyes: t >= ashT ? 'wide' : t >= ev.meatGive && !sad ? 'happy' : 'normal', brows: sad ? 'worried' : 'up', mouth: mouthOf(t, 'sanjin', t >= ashT ? 'o' : sad ? 'wavy' : 'smile'), look: 1, seed: 400 }, X.patches);
    const bx = 715, by = 600;
    G.ellipse(ctx, bx, by, 66, 28, { fill: '#F3F0E8', lw: 4, seed: 790 });
    G.ellipse(ctx, bx, by - 10, 52, 11, { fill: t >= ashT + 0.15 ? '#8D8A84' : '#E8D9A8', lw: 2.5, seed: 791 });
    let mx, my;
    if (t < ev.meatGive) { mx = 1000; my = 680; }
    else if (t < backT) { const u = ease.outBack(clamp((t - ev.meatGive) / 0.3), 1.5); mx = lerp(1000, bx, u); my = lerp(680, by - 30, u) - Math.sin(u * Math.PI) * 140; }
    else { const u = ease.inOutCubic(clamp((t - backT) / 0.25)); mx = lerp(bx, 1000, u); my = lerp(by - 30, 680, u) - Math.sin(u * Math.PI) * 140; }
    G.rrect(ctx, mx - 42, my - 22, 84, 44, 14, { fill: '#E49A8C', lw: 4, seed: 792 }); G.rrect(ctx, mx - 42, my - 22, 84, 14, 7, { fill: '#F5E6D6', lw: 2.5, seed: 793 });
    if (t >= ev.meatGive && t < backT) for (let k = 0; k < 3; k++) G.line(ctx, [[bx - 30 + k * 30, by - 70 - ((t * 60 + k * 20) % 50)], [bx - 34 + k * 30, by - 110 - ((t * 60 + k * 20) % 50)]], { color: 'rgba(255,255,255,0.8)', lw: 4, seed: 794 + k });
    const a = t - ashT;
    if (a > -0.35 && a < 1.4) {
      for (let i = 0; i < 22; i++) {
        const u = clamp((a + 0.35) / 0.35);
        const px = lerp(1170, bx + (G.rnd(i, 1) - 0.5) * 160, u) + (a > 0 ? (G.rnd(i, 2) - 0.5) * a * 420 : 0);
        const py = lerp(560, by - 30, u) - Math.sin(u * Math.PI) * 120 - (a > 0 ? a * 160 * G.rnd(i, 3) : 0);
        const r = 14 + G.rnd(i, 4) * 26 + Math.max(0, a) * 60;
        ctx.save(); ctx.globalAlpha = 0.75 * (1 - clamp(a / 1.4)); G.ellipse(ctx, px, py, r, r * 0.8, { fill: '#9C978E', lw: 2, seed: 800 + i }); ctx.restore();
      }
    }
    if (t >= ashT - 0.02 && t < ashT + 0.6) { const k = t - ashT; ctx.save(); ctx.translate(bx + 120, by - 190); ctx.rotate(0.1); const sc = lerp(1.7, 1, ease.outBack(clamp(k / 0.12), 2)); ctx.scale(sc, sc); G.text(ctx, '噗！', 0, 0, { size: 140, fam: SERIF, color: '#5A564E', align: 'center', stroke: '#F4EDE0', strokeW: 12, alpha: 1 - clamp((k - 0.4) / 0.2) }); ctx.restore(); }
    if (t >= ashT - 0.02 && t < ashT + 0.1) { ctx.save(); ctx.globalAlpha = 0.55 * (1 - clamp((t - ashT) / 0.1)); ctx.fillStyle = '#5A564E'; ctx.fillRect(-200, -200, W + 400, H + 400); ctx.restore(); }
    bubVO(ctx, t, '14', 1330, 300, 1260, 420);
    bubVO(ctx, t, '10', 470, 300, 480, 420);
  }

  // 屋里：神桌、油灯、咸菜坛、窗外月光
  function room(ctx, t, { lit = 0 } = {}) {
    ctx.fillStyle = lit ? '#E9D6B4' : '#3A3F5C'; ctx.fillRect(-200, -200, W + 400, H + 400);
    G.hatch(ctx, [0, 0, W, H], { color: lit ? 'rgba(120,80,40,0.08)' : 'rgba(0,0,0,0.18)', gap: 14 });
    // 木格窗
    G.rrect(ctx, 1180, 220, 220, 200, 4, { fill: lit ? '#BFD9E6' : '#1E2440', lw: 5, seed: 890 });
    if (!lit) { G.ellipse(ctx, 1330, 280, 30, 30, { fill: '#F2EAC8', lw: 2, seed: 891 }); ctx.save(); ctx.globalAlpha = 0.12; ctx.fillStyle = '#E8E4C8'; ctx.beginPath(); ctx.moveTo(1180, 420); ctx.lineTo(1400, 420); ctx.lineTo(1100, 860); ctx.lineTo(820, 860); ctx.fill(); ctx.restore(); }
    for (let k = 1; k < 4; k++) { G.line(ctx, [[1180 + k * 55, 220], [1180 + k * 55, 420]], { color: '#4A3020', lw: 4, seed: 892 + k }); G.line(ctx, [[1180, 220 + k * 50], [1400, 220 + k * 50]], { color: '#4A3020', lw: 4, seed: 896 + k }); }
    ground(ctx, 860, lit ? '#C9A97C' : '#2C2F45', 900);
    G.rrect(ctx, 220, 560, 560, 40, 6, { fill: lit ? '#7A3B26' : '#3E2A24', lw: 5, seed: 901 });
    for (const lx of [250, 720]) G.rrect(ctx, lx, 600, 30, 260, 4, { fill: lit ? '#6A3220' : '#33231E', lw: 4, seed: 902 + lx });
    G.rrect(ctx, 440, 330, 120, 230, 6, { fill: lit ? '#B8322A' : '#5A2A2A', lw: 4, seed: 905 });
    G.text(ctx, '李', 500, 420, { size: 54, fam: SERIF, color: lit ? '#F2C14E' : '#8A6A3A', align: 'center', boil: 0.3 });
    G.text(ctx, '氏', 500, 480, { size: 54, fam: SERIF, color: lit ? '#F2C14E' : '#8A6A3A', align: 'center', boil: 0.3 });
    const fl = 1 + 0.08 * Math.sin(t * 17) + 0.05 * Math.sin(t * 29);
    G.rrect(ctx, 300, 520, 50, 40, 6, { fill: '#6E5A44', lw: 3, seed: 906 });
    G.ellipse(ctx, 325, 505 - 6 * fl, 10 * fl, 18 * fl, { fill: '#FFC65A', lw: 2, seed: 907 });
    if (!lit) { const g = ctx.createRadialGradient(325, 500, 10, 325, 500, 520); g.addColorStop(0, 'rgba(255,200,110,0.35)'); g.addColorStop(1, 'rgba(255,200,110,0)'); ctx.fillStyle = g; ctx.fillRect(0, 0, W, H); }
    // 灶台、空镬、咸菜坛
    G.rrect(ctx, 960, 640, 360, 220, 6, { fill: lit ? '#BCA58A' : '#4A4A5A', lw: 5, seed: 910, hatch: { color: 'rgba(0,0,0,0.15)', gap: 10 } });
    G.ellipse(ctx, 1140, 640, 150, 30, { fill: '#2A2A30', lw: 4, seed: 911 });
    for (const [jx, s] of [[90, 0.9], [170, 0.7]]) G.ellipse(ctx, jx, 860 - 52 * s, 56 * s, 64 * s, { fill: lit ? '#7A5A3A' : '#3A3040', lw: 4, seed: 912 + jx });
    return { doorX: 1560, doorY: 300, doorW: 260, doorH: 560 };
  }
  function night(ctx, t) {
    const d = room(ctx, t);
    const knocked = t >= ev.knock2[0];
    const shake = ev.knock2.some((k) => t >= k && t < k + 0.12) ? Math.sin(t * 120) * 6 : 0;
    G.rrect(ctx, d.doorX - 20, d.doorY - 20, d.doorW + 40, d.doorH + 20, 4, { fill: '#2A2020', lw: 5, seed: 920 });
    G.rrect(ctx, d.doorX + shake, d.doorY, d.doorW, d.doorH, 3, { fill: '#5A3A28', lw: 4, seed: 921, hatch: { color: 'rgba(0,0,0,0.3)', gap: 10, angle: 1.57 } });
    if (knocked) { ctx.save(); ctx.globalAlpha = 0.35 + 0.5 * clamp((t - ev.knock2[0]) / (ev.drop - ev.knock2[0])); ctx.fillStyle = '#F7E3A8'; ctx.fillRect(d.doorX + d.doorW / 2 - 3, d.doorY, 6, d.doorH); ctx.restore(); }
    for (const k of ev.knock2) { const a = t - k; if (a >= 0 && a < 0.3) G.text(ctx, '咚', d.doorX - 70, d.doorY + 140 + (k - ev.knock2[0]) * 160, { size: 64, fam: SERIF, color: '#F2E6C8', align: 'center', alpha: 1 - a / 0.3 }); }
    G.rrect(ctx, 760, 790, 140, 22, 4, { fill: '#6E5A44', lw: 3, seed: 930 });
    for (const lx of [770, 870]) G.rrect(ctx, lx, 810, 18, 60, 3, { fill: '#5A4836', lw: 3, seed: 931 + lx });
    P(ctx, { x: 830, y: 790, s: 0.95, pose: 'sit', style: CAST.sanjin, eyes: knocked ? 'wide' : 'normal', brows: 'worried', mouth: knocked ? 'o' : 'flat', look: knocked ? 1 : 0, headRot: knocked ? 0 : 0.12, seed: 400, handL: [-60, -120], handR: [60, -120] }, X.patches);
    if (!knocked) for (let k = 0; k < 2; k++) { const a = ((t * 0.7 + k * 0.5) % 1); ctx.save(); ctx.globalAlpha = 0.4 * (1 - a); G.ellipse(ctx, 870 + a * 50, 520 - a * 60, 14 + a * 20, 10 + a * 14, { fill: '#DDE4F0', lw: 0, seed: 940 + k }); ctx.restore(); }
  }
  // 同一夜，松口码头：火船靠岸，阿发提着藤箱下船
  function pier(ctx, t) {
    sky(ctx, '#141A36', '#33406A');
    for (let i = 0; i < 40; i++) { const tw = 0.5 + 0.5 * Math.sin(t * 3 + i * 1.7); G.ellipse(ctx, G.rnd(i, 91) * W, G.rnd(i, 92) * 420, 2.5, 2.5, { fill: `rgba(255,250,220,${0.4 + 0.5 * tw})`, lw: 0, seed: 1700 + i }); }
    G.ellipse(ctx, 1560, 170, 62, 62, { fill: '#F4ECC6', lw: 3, seed: 1750 });
    G.poly(ctx, [[-100, 560], [260, 420], [560, 500], [900, 380], [1300, 480], [1640, 400], [2020, 520], [2020, 700], [-100, 700]], { fill: '#1F2848', lw: 3, seed: 1751 });
    // 梅江
    G.poly(ctx, [[-100, 640], [2020, 640], [2020, H + 50], [-100, H + 50]], { fill: '#24345E', lw: 3, seed: 1752 });
    for (let i = 0; i < 14; i++) { const y = 690 + i * 26, w0 = 60 + G.rnd(i, 3) * 80; ctx.save(); ctx.globalAlpha = 0.5; G.line(ctx, [[1560 - w0 + Math.sin(t * 2 + i) * 20, y], [1560 + w0 + Math.sin(t * 2 + i) * 20, y]], { color: '#F4ECC6', lw: 4, seed: 1760 + i }); ctx.restore(); }
    // 火船
    const bob = Math.sin(t * 1.6) * 5;
    ctx.save(); ctx.translate(0, bob);
    G.poly(ctx, [[960, 690], [1600, 690], [1540, 790], [1010, 790]], { fill: '#3A2A22', lw: 4, seed: 1770 });
    G.rrect(ctx, 1060, 590, 400, 100, 6, { fill: '#E9DCC0', lw: 4, seed: 1771 });
    for (let k = 0; k < 5; k++) G.rrect(ctx, 1085 + k * 75, 612, 46, 40, 4, { fill: '#F7C766', lw: 3, seed: 1772 + k });
    G.rrect(ctx, 1290, 470, 50, 120, 4, { fill: '#2A2A2E', lw: 4, seed: 1778 });
    for (let k = 0; k < 4; k++) { const a = ((t * 0.4 + k / 4) % 1); ctx.save(); ctx.globalAlpha = 0.5 * (1 - a); G.ellipse(ctx, 1315 + a * 120, 450 - a * 200, 22 + a * 40, 16 + a * 26, { fill: '#9AA2B8', lw: 0, seed: 1780 + k }); ctx.restore(); }
    lantern(ctx, 1100, 560, 0.45, t, 1790); lantern(ctx, 1420, 560, 0.45, t, 1795);
    ctx.restore();
    // 木码头 + 招牌
    G.rrect(ctx, -40, 760, 1100, 40, 4, { fill: '#6A4A30', lw: 4, seed: 1800, hatch: { color: 'rgba(0,0,0,0.25)', gap: 26, angle: 1.57 } });
    for (let k = 0; k < 6; k++) G.rrect(ctx, 40 + k * 190, 800, 24, 220, 3, { fill: '#4A3020', lw: 3, seed: 1801 + k });
    G.rrect(ctx, 120, 420, 30, 340, 3, { fill: '#4A3020', lw: 3, seed: 1810 });
    G.rrect(ctx, 40, 360, 300, 90, 6, { fill: '#2A2020', lw: 4, seed: 1811 });
    G.text(ctx, '松口码头', 190, 422, { size: 54, fam: SERIF, color: '#E8C36A', align: 'center' });
    lantern(ctx, 330, 470, 0.7, t, 1812);
    // 阿发：草帽、藤箱，往岸上走
    const w = Ch.walk(t, { x0: 980, speed: -150, t0: ev.pier + 0.3, stride: 200 });
    const ax = t < ev.pier + 0.3 ? 980 : w.x;
    P(ctx, { x: ax, y: 770, s: 0.85, sx: -1, pose: t < ev.pier + 0.3 ? 'stand' : 'walk', walk: w.walk, style: CAST.afa, handR: [150, -150], eyes: 'happy', mouth: 'smile', seed: 960 }, X.strawHat);
    G.rrect(ctx, ax - 150 * 0.85 - 70, 770 - 150 * 0.85 - 20, 110, 80, 8, { fill: '#B58A4E', lw: 4, seed: 1820, hatch: { color: 'rgba(90,60,20,0.35)', gap: 6, angle: 0.8 } });
  }
  // 爆点：门一开，阿发回来了
  function arrival(ctx, t) {
    const a = t - ev.drop;
    const d = room(ctx, t, { lit: 1 });
    G.rrect(ctx, d.doorX - 20, d.doorY - 20, d.doorW + 40, d.doorH + 20, 4, { fill: '#2A2020', lw: 5, seed: 920 });
    ctx.fillStyle = '#FFF1C4'; ctx.fillRect(d.doorX, d.doorY, d.doorW, d.doorH);
    G.rays(ctx, 1300, 620, { n: 30, r0: 200, r1: 1800, color: 'rgba(245,200,80,0.55)', lw: 18, seed: 5, spin: a * 0.25 });
    P(ctx, { x: 1300, y: GROUND + 20 - (a < 0.5 ? Math.sin(Math.PI * a / 0.5) * 60 : 0), s: 1.05, sx: -1, pose: 'stand', style: CAST.afa, gesture: 'cheer', eyes: 'happy', mouth: mouthOf(t, 'afa', 'grin'), seed: 960 }, X.strawHat);
    for (const [bx, open] of [[1080, true], [1500, false]]) {
      G.rrect(ctx, bx - 110, 760, 220, 140, 8, { fill: '#B58A4E', lw: 5, seed: 970 + bx, hatch: { color: 'rgba(90,60,20,0.35)', gap: 6, angle: 0.8 } });
      G.rrect(ctx, bx - 110, 800, 220, 16, 3, { fill: '#7A5A30', lw: 3, seed: 975 + bx });
      if (open) { for (let i = 0; i < 9; i++) G.ellipse(ctx, bx - 80 + (i % 5) * 40, 760 - (i > 4 ? 18 : 0), 22, 10, { fill: '#E9EEF2', lw: 2.5, seed: 980 + i }); G.rrect(ctx, bx - 110, 640, 220, 26, 6, { fill: '#B58A4E', lw: 4, seed: 990 }); }
    }
    const j = clamp(a / 0.6);
    P(ctx, { x: 760, y: GROUND + 20 - 4 * 160 * j * (1 - j), s: 1, pose: 'stand', style: CAST.sanjin, eyes: a < 0.6 ? 'wide' : 'happy', mouth: 'open', brows: 'up', gesture: a > 0.6 ? 'cheer' : null, handL: a <= 0.6 ? [-150, -420] : undefined, handR: a <= 0.6 ? [150, -420] : undefined, look: 1, seed: 400 }, X.patches);
    bubVO(ctx, t, '16', 1430, 230, 1340, 360);
    sparks(ctx, t);
  }
  function sparks(ctx, t) {
    for (const c of S.crackers) {
      const a = t - c.t; if (a < 0 || a > 0.45) continue;
      const k = a / 0.45;
      ctx.save(); ctx.globalAlpha = 1 - k;
      G.rays(ctx, c.x, c.y, { n: 8, r0: 6 + k * 30, r1: 26 + k * 70, color: c.seed % 2 ? '#F2B84B' : '#E8503C', lw: 5, seed: c.seed });
      ctx.restore();
    }
  }
  function altar(ctx, t) {
    ctx.fillStyle = '#E9D2A8'; ctx.fillRect(-200, -200, W + 400, H + 400);
    G.hatch(ctx, [0, 0, W, H], { color: 'rgba(120,80,40,0.08)', gap: 14 });
    G.rrect(ctx, 820, 120, 280, 460, 8, { fill: '#B8322A', lw: 5, seed: 1000 });
    G.text(ctx, '李氏', 960, 280, { size: 90, fam: SERIF, color: '#F2C14E', align: 'center', boil: 0.3 });
    G.text(ctx, '祖先', 960, 400, { size: 90, fam: SERIF, color: '#F2C14E', align: 'center', boil: 0.3 });
    for (const cx of [560, 1360]) { G.rrect(ctx, cx - 18, 420, 36, 160, 6, { fill: '#D8352C', lw: 4, seed: 1010 + cx }); G.ellipse(ctx, cx, 404 - 4 * Math.sin(t * 15 + cx), 12, 22, { fill: '#FFC65A', lw: 2, seed: 1012 + cx }); }
    // 香炉 + 三炷香
    G.rrect(ctx, 900, 560, 120, 60, 12, { fill: '#8A6A3A', lw: 4, seed: 1015 });
    for (let k = -1; k <= 1; k++) { G.line(ctx, [[960 + k * 22, 560], [960 + k * 26, 470]], { color: '#8A3A2A', lw: 4, seed: 1016 + k }); const a = (t * 0.5 + k * 0.3) % 1; ctx.save(); ctx.globalAlpha = 0.35 * (1 - a); G.ellipse(ctx, 960 + k * 26 + Math.sin(a * 8) * 10, 460 - a * 120, 8 + a * 14, 6 + a * 10, { fill: '#EDE6DA', lw: 0, seed: 1019 + k }); ctx.restore(); }
    G.rrect(ctx, 120, 640, 1680, 60, 8, { fill: '#7A3B26', lw: 6, seed: 1020, hatch: { color: 'rgba(0,0,0,0.2)', gap: 10 } });
    G.rrect(ctx, 160, 700, 1600, 400, 4, { fill: '#6A3220', lw: 6, seed: 1021 });
    const xs = [520, 960, 1400];
    ev.baskets.forEach((bt, k) => {
      const a = t - bt;
      if (a < -0.35) return;
      const y = a < 0 ? lerp(-250, 640, ease.inQuad(clamp((a + 0.35) / 0.35))) : 640;
      const sq = a >= 0 ? 1 - 0.12 * pulse(t, bt, 8) : 1;
      ctx.save(); ctx.translate(xs[k], y); ctx.scale(1 / sq, sq);
      G.poly(ctx, [[-180, 0], [180, 0], [200, -130], [-200, -130]], { fill: '#C49A5A', lw: 5, seed: 1030 + k, hatch: { color: 'rgba(90,60,20,0.35)', gap: 9, angle: 0.8 } });
      for (let i = 0; i < 16; i++) G.ellipse(ctx, -150 + (i % 8) * 43, -140 - Math.floor(i / 8) * 22 - (i % 3) * 4, 28, 12, { fill: '#E9EEF2', lw: 2.5, seed: 1040 + i + k * 20, hatch: { color: 'rgba(80,90,110,0.25)', gap: 6 } });
      ctx.restore();
      if (a > 0 && a < 1) for (const c of S.coins.filter((q) => q.k === k)) {
        const ca = t - c.t; if (ca < 0) continue;
        const vx = (G.rnd(c.i, k) - 0.5) * 700, vy = -600 - G.rnd(c.i, k + 9) * 300;
        const px = xs[k] + vx * ca, py = 500 + vy * ca + 1800 * ca * ca;
        if (py < 660) G.ellipse(ctx, px, py, 16, 16 * Math.abs(Math.cos(ca * 20)), { fill: '#F0F3F6', lw: 2, seed: 1100 + c.i });
      }
      if (a >= 0 && a < 0.5) { ctx.save(); ctx.globalAlpha = 1 - a / 0.5; G.rays(ctx, xs[k], 540, { n: 12, r0: 120, r1: 260, color: '#FFF2B0', lw: 6, seed: 1110 + k }); ctx.restore(); }
    });
  }
  // 三拨乡亲登门
  function flatter(ctx, t) {
    room(ctx, t, { lit: 1 });
    couplet(ctx, 120, 160, 420, '金玉满堂', 1200); couplet(ctx, 840, 160, 420, '富贵吉祥', 1201);
    lantern(ctx, 1150, 120, 0.8, t, 1210); lantern(ctx, 1450, 120, 0.8, t, 1220);
    G.rrect(ctx, 380, 520, 260, 280, 10, { fill: '#6A3220', lw: 5, seed: 1230 });
    G.rrect(ctx, 360, 760, 300, 40, 8, { fill: '#7A3B26', lw: 5, seed: 1231 });
    for (const lx of [380, 610]) G.rrect(ctx, lx, 800, 28, 80, 4, { fill: '#5A2A1A', lw: 4, seed: 1232 + lx });
    P(ctx, { x: 510, y: 770, s: 1, pose: 'sit', style: CAST.sanjinRich, crossArms: t >= ev.flatter[1], eyes: 'happy', mouth: t >= ev.flatter[2] ? 'smirk' : 'smile', headRot: -0.08, knee: [0.4, 0], seed: 400 }, X.skullcap);
    P(ctx, { x: 760, y: GROUND + 20, s: 0.95, pose: 'stand', style: CAST.afa, gesture: 'akimbo', eyes: 'happy', mouth: 'smile', seed: 960 });
    const gifts = [
      (x, y) => { G.ellipse(ctx, x, y - 30, 90, 40, { fill: '#C49A5A', lw: 4, seed: 1240 }); for (let i = 0; i < 6; i++) G.ellipse(ctx, x - 60 + i * 24, y - 70 - (i % 2) * 14, 18, 18, { fill: i % 2 ? '#F29A2E' : '#E8503C', lw: 3, seed: 1241 + i }); },
      (x, y) => { G.ellipse(ctx, x, y - 70, 140, 70, { fill: '#E8A8A0', lw: 5, seed: 1250, hatch: { color: 'rgba(160,60,60,0.2)', gap: 9 } }); G.ellipse(ctx, x + 120, y - 90, 50, 44, { fill: '#E8A8A0', lw: 5, seed: 1251 }); G.ellipse(ctx, x + 150, y - 82, 14, 10, { fill: '#C97A72', lw: 3, seed: 1252 }); G.rrect(ctx, x - 120, y - 140, 26, 26, 6, { fill: '#C8312B', lw: 3, seed: 1253 }); },
      (x, y) => { G.ellipse(ctx, x, y - 40, 70, 50, { fill: '#F3E9D6', lw: 4, seed: 1260 }); G.ellipse(ctx, x + 60, y - 100, 26, 30, { fill: '#F3E9D6', lw: 4, seed: 1261 }); G.poly(ctx, [[x + 60, y - 136], [x + 74, y - 150], [x + 80, y - 128]], { fill: '#D8352C', lw: 3, seed: 1262 }); G.poly(ctx, [[x + 84, y - 104], [x + 104, y - 98], [x + 84, y - 92]], { fill: '#F2B84B', lw: 2.5, seed: 1263 }); },
    ];
    const visitors = [['v1', 1150, 0.95, X.liangmao], ['butcher', 1420, 1.0, X.apron], ['ageng', 1700, 1.0, X.hairpin]];
    visitors.forEach(([who, slotX, s, ex], k) => {
      const f = ev.flatter[k];
      if (t < f - 0.6) return;
      const u = ease.outCubic(clamp((t - (f - 0.6)) / 0.55));
      const x = lerp(W + 300, slotX, u);
      const bow = t >= f ? (0.32 + 0.1 * k) * Math.max(pulse(t, f, 3), 0.35 + 0.25 * Math.abs(Math.sin(Math.PI * clock.phase(t)))) : 0;
      P(ctx, { x, y: GROUND + 20, s, sx: -1, rot: bow, pose: t < f ? 'walk' : 'stand', walk: (t - f) * 3, style: CAST[who], gesture: 'adab', eyes: 'happy', mouth: mouthOf(t, who, 'grin'), brows: 'up', seed: 1300 + k * 40 }, ex, who === 'ageng' ? X.earrings : null);
    });
    const spots = [[170, 900], [215, 1010], [960, 1000]];
    gifts.forEach((g, k) => { if (t >= ev.flatter[k]) g(spots[k][0], spots[k][1]); });
    bubVO(ctx, t, '19', 1180, 320, 1150, 460);
    bubVO(ctx, t, '15', 1400, 250, 1420, 440);
    bubVO(ctx, t, '13', 1240, 210, 1620, 430, 46);
    sparks(ctx, t);
  }
  function smirk(ctx, t) {
    ctx.fillStyle = '#B8322A'; ctx.fillRect(-200, -200, W + 400, H + 400);
    G.rays(ctx, W / 2, 700, { n: 24, r0: 300, r1: 1600, color: 'rgba(242,193,78,0.35)', lw: 22, seed: 7, spin: (t - ev.smirk) * 0.1 });
    for (let i = 0; i < 5; i++) { ctx.save(); ctx.translate(200 + i * 380, 240 + (i % 2) * 30); ctx.rotate(Math.PI / 4); G.rrect(ctx, -40, -40, 80, 80, 4, { fill: '#D9473A', lw: 3, seed: 1400 + i }); ctx.rotate(-Math.PI / 4); G.text(ctx, '福', 0, 22, { size: 52, fam: SERIF, color: '#F5CE63', align: 'center', boil: 0.3 }); ctx.restore(); }
    P(ctx, { x: W / 2, y: 1380, s: 2.1, pose: 'stand', style: CAST.sanjinRich, crossArms: true, eyes: Math.floor(t * 2) % 3 === 0 && t > ev.smirk + 1 ? 'closed' : 'happy', mouth: 'smirk', headRot: -0.1 + 0.05 * Math.sin(Math.PI * clock.beatPos(t) * 0.5), brows: 'up', seed: 400 }, X.skullcap);
  }
  function endCard(ctx, t) {
    ctx.fillStyle = '#F4EDE0'; ctx.fillRect(-200, -200, W + 400, H + 400);
    G.hatch(ctx, [0, 0, W, H], { color: 'rgba(160,120,70,0.06)', gap: 16 });
    lantern(ctx, 260, 160, 1.1, t, 1500); lantern(ctx, W - 260, 160, 1.1, t, 1510);
    const e = S.endCard;
    const a1 = clamp((t - e.t) / 0.4), a2 = clamp((t - e.t - BEAT * 2) / 0.6), a3 = clamp((t - T(40, 2)) / 0.6), a4 = clamp((t - T(41)) / 0.8);
    if (a1 > 0) { ctx.save(); ctx.translate(W / 2, 330); const sc = ease.outBack(a1, 2); ctx.scale(sc, sc); G.text(ctx, e.lines[0], 0, 0, { size: 140, fam: SERIF, color: '#B8282A', align: 'center' }); ctx.restore(); }
    if (a2 > 0) { ctx.save(); ctx.globalAlpha = a2; G.rrect(ctx, W / 2 - 520, 430, 1040, 150, 10, { fill: '#D33B2F', lw: 5, seed: 1520 }); G.text(ctx, e.lines[1], W / 2, 532, { size: 84, fam: SERIF, color: '#F5CE63', align: 'center' }); ctx.restore(); }
    if (a3 > 0) G.text(ctx, e.lines[2], W / 2, 700, { size: 50, fam: SERIF, color: '#5A4636', align: 'center', alpha: a3 });
    if (a4 > 0) G.text(ctx, e.lines[3], W / 2, 820, { size: 30, fam: SANS, color: '#7A6656', align: 'center', alpha: a4 });
  }
  function freeze(ctx, t) {
    ctx.save(); ctx.filter = 'grayscale(1) contrast(1.15)';
    const z = 1 + 0.06 * clamp((t - ev.scratch) / 1);
    ctx.translate(W / 2, H / 2); ctx.scale(z, z); ctx.translate(-W / 2, -H / 2);
    stall(ctx, ev.scratch);
    ctx.restore();
    G.text(ctx, '……', 530, 300, { size: 90, fam: SERIF, color: '#2A2320', align: 'center' });
  }

  const film = Shots.film([
    { at: 0, draw: title },
    { at: T(3), draw: village, in: 'paper', cam: Shots.push(1.0, 1.04) },
    { at: T(7), draw: door, in: 'cut', cam: Shots.shake(24, ev.slam, 6) },
    { at: T(10), draw: ditch, in: 'cut', cam: Shots.shake(20, ev.slip + 0.3, 6) },
    { at: T(15), draw: stall, in: 'cut', cam: Shots.combine(Shots.push(1, 1.05), Shots.shake(22, ev.ash, 6)) },
    { at: ev.scratch, draw: freeze, in: 'cut' },
    { at: ev.night, draw: night, in: 'dip', cam: Shots.push(1, 1.06) },
    { at: ev.pier, draw: pier, in: 'cut', cam: Shots.push(1.04, 1.0) },
    { at: T(23), draw: night, in: 'cut', cam: Shots.push(1.06, 1.1) },
    { at: ev.drop, draw: arrival, in: 'flash', cam: Shots.shake(26, ev.drop, 5) },
    { at: ev.altar, draw: altar, in: 'cut', cam: Shots.shake(12, ev.baskets[0], 7) },
    { at: ev.rumor, draw: rumor, in: 'cut' },
    { at: ev.flatter[0] - 0.75, draw: flatter, in: 'paper' },
    { at: ev.smirk, draw: smirk, in: 'cut', cam: Shots.push(1, 1.08) },
    { at: ev.end, draw: endCard, in: 'dip' },
  ]);

  Studio.film({
    post: { paper: 0.45, vignette: 0.3, grain: 0.05 },
    fadeOut: 1.5,
    init() {
      const f0 = G.font;
      G.font = (size, fam = 'Caveat', weight = 700) => f0(size, fam, weight).replace('system-ui', '"Noto Serif CJK SC", system-ui');
    },
    draw(ctx, t) {
      film(ctx, t);
      seals(ctx, t);
      narrCaptions(ctx, t);
      subtitles(ctx, t);
    },
  });
})();
