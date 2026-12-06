// 三斤狗变三伯公 —— 客语配音版（约 87 秒，16:9）
// 唯一的时间源：配音、歌曲采样、合成配乐、画面全部从这里读时间。
// 节拍统一到原曲《三斤狗》客家山歌的 122.56 BPM，片头片尾的歌曲采样落在同一套小节线上。
(function () {
  const node = typeof require !== 'undefined';
  const U = node ? require('./engine/util') : globalThis.U;
  const MU = node ? require('./engine/music') : globalThis.MUSIC;
  const VC = node ? require('./vo.js') : globalThis.VOCLIPS; // 每句配音的实际时长 + 10ms 音量包络（对口型用）
  const { m, makeClock, placeBar, makeChords } = MU;

  const FPS = 30;
  const FORMAT = U.pickFormat('16:9');
  const [W, H] = U.formatSize(FORMAT);
  const SAFE = U.safeArea(W, H);
  const WIDE = W / H > 1.2;
  const BPM = 122.56;
  const base = makeClock({ bpm: BPM, offset: 0.5 });
  // 码头镜头加长一小节：第 23 小节（敲门）及以后整体往后挪一小节。
  // 拍子网格不变，所以原曲采样、鼓点、画面上的跟拍仍然对齐。
  // 插进来的那一小节在小节号里写作 T(22, 4..8)。
  const INSERT_AT = 23;
  const T = (bar, beat = 0) => base.T(bar >= INSERT_AT ? bar + 1 : bar, beat);
  const eachStep = (b0, b1, steps, fn) => { for (let b = b0; b < b1; b++) for (let s = 0; s < steps; s++) fn(T(b) + (s * base.BAR) / steps, b, s); };
  const clock = { ...base, T, eachStep };
  const { BEAT } = clock;
  const DURATION = T(45);

  // ---------- 事件 ----------
  const ev = {
    title: T(0, 1),
    walkIn: T(3),
    // 笑点一：借米，门摔上
    knock1: [T(7, 0), T(7, 0.5), T(7, 1)], doorOpen: T(8, 2), noRice: T(9, 0), slam: T(9, 2),
    // 笑点二：金钗，滑进水沟
    accuse: T(10, 0), plank: T(12, 0), slip: T(13, 2), godSign: T(14, 0),
    // 笑点三：年三十暗晡赊肉，汤里撒灰
    newYear: T(15), meatGive: T(16, 2), meatBack: T(17, 0), soup: T(18, 0), ash: T(19, 0),
    scratch: T(19, 3),
    night: T(20), pier: T(22),
    knock2: [T(23, 0), T(23, 0.5), T(23, 1)], breath: T(23, 2),
    drop: T(24),
    altar: T(27), baskets: [T(28, 0), T(28, 2), T(29, 0)],
    rumor: T(29, 2),
    flatter: [T(31, 0), T(32, 0), T(33, 2)],
    smirk: T(36),
    end: T(39),
  };

  // ---------- 客语配音（台湾 VoxHakka 四县腔合成）：hak 是客语字幕，zh 是普通话翻译 ----------
  const VO = [
    ['01', T(3, 0.5), 'narr', '梅县松口，有只穷老头李三雄，瘦到像条狗。', '梅县松口有个穷老头李三雄，瘦得像条狗。'],
    ['17', T(6, 0), 'kid', '哈哈，三斤狗！', '哈哈，三斤狗！'],
    ['08', T(7, 2), 'sanjin', '伯姆，借兜米分𠊎啦。', '伯母，借点米给我吧。'],
    ['11', T(9, 0), 'ageng', '借米？无！', '借米？没有！'],
    ['12', T(10, 0.5), 'ageng', '𠊎个金钗，係毋係你偷个？', '我的金钗，是不是你偷的？'],
    ['09', T(12, 0.5), 'sanjin', '天地良心，毋係𠊎！', '天地良心，不是我！'],
    ['18', T(14, 0), 'v1', '神明显灵了！就係佢！', '神明显灵了！就是他！'],
    ['02', T(15, 0.5), 'narr', '年三十暗晡，佢去赊一块肉。', '大年夜，他去赊一块肉。'],
    ['14', T(17, 0.25), 'butcher', '肉还係拿转来好！', '肉还是拿回来吧！'],
    ['10', T(18, 0.25), 'sanjin', '该，食兜汤也好。', '那……喝点汤也好。'],
    ['03', T(20, 0.5), 'narr', '年三十暗晡，冷镬冷灶。', '大年夜，冷锅冷灶。'],
    ['20', T(22, 0.5), 'narr', '同一只暗晡，松口码头……', '同一天夜里，松口码头……'], // 码头镜头切进来半拍后开口，正常语速，敲门前一小节多说完
    ['16', T(24, 0.75), 'afa', '阿爸！𠊎转来了！', '阿爸！我回来了！'],
    ['04', T(25, 1), 'narr', '倈仔阿发从南洋挖矿转来，担转满满三畚箕花边！', '儿子阿发从南洋挖矿回来，挑回满满三畚箕银元！'],
    ['05', T(29, 2), 'narr', '消息一下就传开了。', '消息一下子就传开了。'],
    ['19', T(31, 0.25), 'v1', '三伯公！', '三伯公！'],
    ['15', T(32, 0.25), 'butcher', '三伯公！三伯公！', '三伯公！三伯公！'],
    ['13', T(33, 2.25), 'ageng', '哎哟三伯公，你老人家过年辛苦了！', '哎哟三伯公，您老人家过年辛苦啦！'],
    ['06', T(36, 0.5), 'narr', '昨晡日还係三斤狗，今晡日就变成三伯公了。', '昨天还是三斤狗，今天就成了三伯公。'],
    ['07', T(39, 2), 'narr', '穷莫失志，富莫欺人。', '穷莫失志，富莫欺人。'],
  ].map(([id, at, who, hak, zh]) => ({ id, at, who, hak, zh, dur: VC[id].dur, end: at + VC[id].dur, env: VC[id].env }));
  // 20 号旁白的字幕：码头镜头切进来就出现，说完 0.6 秒后收掉（离敲门还有半秒多）
  const v20end = VO.find((v) => v.id === '20').end;
  Object.assign(VO.find((v) => v.id === '20'), { capAt: T(22, 0.25), capEnd: v20end + 0.6 });
  // 某个角色此刻嘴有多张（0..1），由配音音量包络驱动
  const talk = (t, who) => {
    for (const v of VO) if (v.who === who && t >= v.at && t < v.end) { const k = Math.floor((t - v.at) / 0.01); return v.env[Math.min(v.env.length - 1, k)] || 0; }
    return -1;
  };
  // 不配音的画面字幕（码头那句已改成旁白配音 20，见上面 VO）
  const extraCaps = [];

  // ---------- 歌曲采样：《三斤狗》客家山歌 ----------
  // 原曲 7.686s 是第一个强拍：对到本片 T(0)；片尾用原曲 652.64s 那段合唱，对到 T(38)。
  const SONG = {
    file: 'assets/song.mp3',
    intro: { from: 7.686 - 0.5, at: 0, until: T(7, 1), fadeOut: T(6, 3) },
    outro: { from: 652.64, at: ev.end, until: DURATION, fadeIn: 0.08 },
  };

  // ---------- 和声（G 宫五声） ----------
  const prog = {
    story: ['Am', 'D', 'Em', 'C'], night: ['Em', 'Am'], joy: ['G', 'C', 'D', 'G'], smirk: ['Em', 'D', 'C', 'D'],
  };
  const rows = [];
  const fill = (b0, b1, seq) => { for (let b = b0; b < b1; b++) rows.push([b, 0, 4, seq[(b - b0) % seq.length]]); };
  fill(7, 19, prog.story); rows.push([19, 0, 3, 'D']); fill(20, 24, prog.night); rows.push([22, 4, 4, 'Am']); // 插入的码头小节 fill(24, 36, prog.joy); fill(36, 39, prog.smirk);
  const { chords, chordAt } = makeChords(clock, {
    G: { notes: ['G3', 'B3', 'D4'], bass: 'G2' }, Em: { notes: ['E3', 'G3', 'B3'], bass: 'E2' },
    C: { notes: ['G3', 'C4', 'E4'], bass: 'C2' }, D: { notes: ['F#3', 'A3', 'D4'], bass: 'D2' },
    Am: { notes: ['A3', 'C4', 'E4'], bass: 'A1' },
  }, rows);

  // ---------- 旋律（G 五声，8 分音符格） ----------
  const HOOK = {
    a: [['D5', 0, 2], ['E5', 2, 1], ['D5', 3, 1], ['B4', 4, 2], ['A4', 6, 2]],
    b: [['G4', 0, 2], ['A4', 2, 1], ['B4', 3, 1], ['D5', 4, 2], ['E5', 6, 1], ['D5', 7, 1]],
    c: [['B4', 0, 2], ['A4', 2, 1], ['G4', 3, 1], ['A4', 4, 4]],
    sad: [['E4', 0, 3], ['D4', 3, 1], ['B3', 4, 4]],
    hi: [['G5', 0, 2], ['E5', 2, 1], ['D5', 3, 1], ['E5', 4, 2], ['G5', 6, 2]],
    end: [['D5', 0, 2], ['B4', 2, 1], ['A4', 3, 1], ['G4', 4, 4]],
  };
  const seqBars = (b0, b1, names, tr = 0) => { const out = []; for (let b = b0; b < b1; b++) out.push(...placeBar(clock, HOOK[names[(b - b0) % names.length]], b, typeof tr === 'function' ? tr(b) : tr)); return out; };
  // 三次受辱：同一支小调，一次比一次低（借米 0 → 金钗 -2 → 肉汤 -5）
  const pluckLine = [...seqBars(7, 10, ['a', 'b', 'c']), ...seqBars(10, 15, ['a', 'b', 'a', 'c', 'c'], -2), ...seqBars(15, 19, ['a', 'b', 'a', 'c'], -5), ...seqBars(36, 39, ['a', 'b', 'c'])];
  const nightLine = [...seqBars(20, 22, ['sad', 'sad'])];
  const suonaLine = [...seqBars(24, 26, ['hi', 'b'], (b) => (b === 24 ? -12 : 0)), ...seqBars(26, 28, ['c', 'a']), ...seqBars(31, 36, ['a', 'b', 'hi', 'a', 'end'], (b) => (b === 33 ? -12 : 0))];
  const titleChars = '三斤狗变三伯公'.split('');
  const titleNotes = titleChars.map((ch, i) => ({ ch, t: T(0, 1 + i * 0.5), midi: m(['G4', 'A4', 'B4', 'D5', 'E5', 'G5', 'A5'][i]) }));

  // 鞭炮：每一响画面上一朵火花
  const rng = U.mulberry32(88);
  const crackers = [];
  for (let i = 0; i < 46; i++) { const t = ev.drop + 0.05 + Math.pow(rng(), 1.5) * (T(26) - ev.drop); crackers.push({ t, x: (0.08 + rng() * 0.84) * W, y: (0.12 + rng() * 0.3) * H, seed: i }); }
  for (const f of ev.flatter) for (let i = 0; i < 10; i++) crackers.push({ t: f + 0.05 + rng() * 0.6, x: (0.6 + rng() * 0.35) * W, y: (0.1 + rng() * 0.25) * H, seed: 100 + i + Math.round(f) });
  crackers.sort((a, b) => a.t - b.t);
  const coins = ev.baskets.flatMap((b, k) => Array.from({ length: 7 }, (_, i) => ({ t: b + 0.04 + i * 0.06, k, i })));

  // 章节印章
  const seals = [
    { t0: T(7), t1: T(10), n: '壹', w: '借米' },
    { t0: T(10), t1: T(15), n: '贰', w: '金钗' },
    { t0: T(15), t1: ev.scratch, n: '叁', w: '肉汤' },
  ];
  const endCard = { t: ev.end, lines: ['三斤狗变三伯公', '穷莫失志，富莫欺人', '广东梅县松口 · 客家民间故事', '客语配音：VoxHakka 四县腔语音合成　｜　音乐采样：客家山歌《三斤狗》'] };

  const markers = {
    title: ev.title,
    slam: { t: ev.slam, sync: 'av' },
    slip: { t: ev.slip, sync: 'av' },
    ash: { t: ev.ash, sync: 'av' },
    scratch: ev.scratch, pier: ev.pier,
    drop: { t: ev.drop, sync: 'av' },
    basket1: { t: ev.baskets[0], sync: 'av' },
    flatter3: { t: ev.flatter[2], sync: 'av' },
    smirk: ev.smirk, end: ev.end,
  };

  const SCORE = { FPS, FORMAT, W, H, SAFE, WIDE, DURATION, BPM, clock, T, BEAT, m, chords, chordAt, HOOK, ev, markers, VO, talk, extraCaps, SONG, pluckLine, nightLine, suonaLine, titleNotes, crackers, coins, seals, endCard };
  if (node) module.exports = SCORE; else globalThis.SCORE = SCORE;
})();
