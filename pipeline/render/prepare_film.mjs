// Build Remotion props for the Film composition from a video's edit decision list.
// Usage: node prepare_film.mjs <videoDir> [--fake] [--allow-pending-3d]
//   <videoDir>/build/timeline.json  voice timings (words with start/end seconds)
//   <videoDir>/shots.json           the edit: shots anchored to narration words, music cues
//   public/assets.lock.json         fetched assets (pipeline/assets/fetch.py), "@id" references resolve here
//   public/audio.lock.json          sound library (pipeline/audio/library.py)
// Writes public/props.json and public/plan.json (resolved timings, used by pipeline/review/gates.py).
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { applyTheme } from "./theme.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const pub = path.join(here, "public");
const videoDir = path.resolve(process.argv[2]);
const fake = process.argv.includes("--fake");
const FPS = 30;
let END_HOLD = 18; // long-form end screen; a Short ends on its loop line (docs/22)

const norm = (w) => w.toLowerCase().replace(/[’']/g, "'").replace(/[^a-z0-9$%.']/g, "").replace(/\.$/, "");
const timeline = JSON.parse(fs.readFileSync(path.join(videoDir, "build/timeline.json"), "utf8"));
const words = timeline.sections.flatMap((s) => s.words);
const nw = words.map((w) => norm(w.w));
const edit = JSON.parse(fs.readFileSync(path.join(videoDir, "shots.json"), "utf8"));
// A vertical Short (docs/22): shots.json "format": "short". No end screen (the last frame cuts back into the first
// for the loop), word captions and the on-mute hook line go into the props, Remotion renders the Short composition.
const SHORT = edit.format === "short";
if (SHORT) END_HOLD = edit.end_hold ?? 0.3;
const assets = fs.existsSync(path.join(pub, "assets.lock.json")) ? JSON.parse(fs.readFileSync(path.join(pub, "assets.lock.json"), "utf8")) : {};

// Anchor "words here" -> start time of the first word. "words here+1.5" adds seconds. Searches forward only,
// so a phrase that repeats resolves to the next occurrence after the previous shot.
let cursor = 0;
function anchor(at, label) {
  if (typeof at === "number") return at;
  const m = String(at).match(/^(.*?)(?:([+-]\d+(?:\.\d+)?))?$/);
  const phrase = m[1].trim();
  const off = m[2] ? parseFloat(m[2]) : 0;
  if (phrase === "") return off;
  const needle = phrase.split(/\s+/).map(norm);
  for (let k = cursor; k <= nw.length - needle.length; k++) {
    if (needle.every((n, j) => nw[k + j] === n)) {
      cursor = k;
      // Lead in by up to 0.08 s, never back into the previous word (a cut or music change there lands mid-word).
      const lead = k > 0 ? Math.min(0.08, Math.max(0, words[k].s - words[k - 1].e)) : 0.08;
      return Math.max(0, words[k].s - lead + off);
    }
  }
  throw new Error(`Anchor not found for ${label}: "${phrase}" (after word ${cursor}: "${words[cursor]?.w}")`);
}

// Replace "@assetId" strings in props with the local file; add a credit line when the shot shows a third-party asset.
const used = new Set();
function resolve(v, credits) {
  if (typeof v === "string" && v.startsWith("@")) {
    const id = v.slice(1);
    const a = assets[id];
    if (!a) {
      if (fake) return "test.jpg";
      throw new Error(`Asset not fetched: ${id}`);
    }
    used.add(id);
    if (a.credit_short) credits.push(a.credit_short);
    return a.file;
  }
  if (Array.isArray(v)) return v.map((x) => resolve(x, credits));
  if (v && typeof v === "object") return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, resolve(x, credits)]));
  return v;
}

const idx3d = fs.existsSync(path.join(pub, "3d/index.json")) ? JSON.parse(fs.readFileSync(path.join(pub, "3d/index.json"), "utf8")) : {};
const allow3d = process.argv.includes("--allow-pending-3d"); // first pass: plan timings so render.py knows each 3D shot's length
const theme = applyTheme(videoDir); // channels/<channel>/channel.yaml theme -> src/film/theme.gen.ts

const narrationEnd = timeline.duration;
const raw = edit.shots.map((s, i) => ({ ...s, start: i === 0 && !s.at ? 0 : anchor(s.at, s.id || `shot ${i}`) }));
for (let i = 1; i < raw.length; i++) {
  // Two anchors can land on the same time when the voice aligner had to guess word times (unheard words).
  // Nudge the later shot instead of failing the run; the plan gates still report any shot that ends up too short.
  if (raw[i].start <= raw[i - 1].start) {
    const to = raw[i - 1].start + 1.0;
    console.warn(`warning: ${raw[i].id} starts at or before ${raw[i - 1].id} (${raw[i].start.toFixed(2)} s); moved to ${to.toFixed(2)} s`);
    raw[i].start = to;
  }
}
const shots = raw.map((s, i) => {
  const credits = [];
  const props = resolve(s.props || {}, credits);
  if (s.kind === "photo" && (props.style === "print" || props.style === "pair") && !props.bg) {
    const id = String((s.props || {}).img || "").slice(1);
    if (assets[id]?.bg) props.bg = assets[id].bg;
  }
  if (fake && s.kind === "clip" && !assets[String((s.props || {}).video || "").slice(1)]) props.video = "test.mp4";
  if (s.kind === "scene3d") {
    // 3D shots come from pipeline/render3d/render.py (public/3d/index.json). The set and camera stay out of the
    // Remotion props; only the rendered video and its label anchors go in. A missing render is a hard stop.
    const e = idx3d[s.id || `s${String(i + 1).padStart(3, "0")}`];
    for (const k of ["set", "story", "look", "cam", "labels", "engine", "samples", "dur"]) delete props[k];
    if (e && e.done && fs.existsSync(path.join(pub, e.anchors))) {
      props.video = e.video;
      props.anchors = JSON.parse(fs.readFileSync(path.join(pub, e.anchors), "utf8"));
    } else if (fake || allow3d) props.pending = true;
    else throw new Error(`3D shot not rendered: ${s.id || i + 1} (run python pipeline/render3d/render.py ${process.argv[2]})`);
  }
  if (credits.length && props.credit === undefined) props.credit = [...new Set(credits)].join(" · ");
  return {
    id: s.id || `s${String(i + 1).padStart(3, "0")}`,
    from: +s.start.toFixed(3),
    to: +(i + 1 < raw.length ? raw[i + 1].start : narrationEnd).toFixed(3),
    kind: s.kind, in: s.in || "cut", props,
    reveal: !!s.reveal, match: s.match || null, shows: s.shows || "", assets: [...new Set(JSON.stringify(s.props || {}).match(/"@[a-z0-9-]+"/g) || [])].map((x) => x.slice(2, -1)),
  };
});
if (SHORT) shots[shots.length - 1].to = +(narrationEnd + END_HOLD).toFixed(3);
else shots.push({ id: "end", from: narrationEnd, to: narrationEnd + END_HOLD, kind: "endcard", in: "dip", props: edit.endcard || {}, reveal: false, match: "own", shows: "end screen", assets: [] });
const duration = narrationEnd + END_HOLD;

// ---------- sound design ----------
const sfx = [];
const add = (id, at, vol = 0.5) => { if (at >= 0) sfx.push({ id, at: +at.toFixed(3), vol }); };
const IN_SFX = { whip: ["whip", 0.5], whipL: ["whip", 0.5], zoom: ["whoosh", 0.45], push: ["whoosh2", 0.4], flash: ["shutter", 0.45] };
const SRC_BY_ID = Object.fromEntries(edit.shots.map((e, i) => [e.id || `s${String(i + 1).padStart(3, "0")}`, e]));
const FX_SFX = { fire: ["fire", 2, 0.4], alarm: ["alarm", 3, 0.35], gas: ["hiss", 4, 0.3], mud: ["rumble", 0, 0.45],
  dark: ["creak", 8, 0.3], slick: ["waves", 2, 0.3] };
const drops = [];
for (const s of shots) {
  const t = s.from;
  const fr = (n) => t + n / FPS;
  if (IN_SFX[s.in]) add(IN_SFX[s.in][0], t - 0.12, IN_SFX[s.in][1]);
  const p = s.props;
  switch (s.kind) {
    case "number": add("impact", fr((p.land ?? 26) - 1), 0.5); break; // one hit when the number lands, nothing else
    case "docket": add("typewriter", fr(2), 0.35); if (p.stamp) add("hit", fr((p.stampAt ?? 46) - 1), 0.6); break;
    case "ledger": (p.rows || []).forEach((r, i) => add("hit", fr((r.at ?? 20 + i * 30) - 1), 0.45)); break;
    case "headline": add("paper", fr(0), 0.55); break;
    case "chapter": add("boom", fr(0), 0.5); break;
    // Pins and marks land 0.2-0.27 s apart: alternate pop/tick so the same effect never stacks within 0.3 s (G6e).
    case "map": add("whoosh2", fr(6), 0.35); (p.pins || []).forEach((_, i) => add(i % 2 ? "tick" : "pop", fr(42 + i * 8), 0.4)); break;
    case "logo": if (p.right) add("hit", fr(9), 0.5); break;
    case "timeline": (p.events || []).forEach((_, i) => add("tick", fr(5 + i * (p.every || Math.max(18, Math.floor(((s.to - s.from) * FPS - 20) / p.events.length)))), 0.35)); break;
    case "photo": if (p.style === "print" || p.style === "pair") add("paper", fr(0), 0.3); break;
    case "bars": add("whoosh2", fr(16), 0.25); break;
    case "line": add("whoosh2", fr(8), 0.2); break;
    // A cut inside the same 3D world is a film cut: silent (the scene's own sound carries it). Only entering the
    // world from another kind of shot gets a soft whoosh (owner feedback 2026-11-25: too many transition sounds).
    case "scene3d": {
      const i3 = shots.indexOf(s), pv = shots[i3 - 1];
      if (!(pv && pv.kind === "scene3d" && pv.props?.set === p.set)) add("whoosh2", fr(1), 0.25);
      // Film mode: the scene's own sound (docs/23). A new effect in the scene sounds on the cut; while it lasts it
      // returns every third shot, so the world keeps breathing without a sound on every cut.
      const lk = (sh) => (sh && SRC_BY_ID[sh.id]?.props?.look) || {};  // look is stripped from render props
      const fx = lk(s).fx, pfx = lk(pv).fx;
      if (FX_SFX[fx] && (fx !== pfx || i3 % 3 === 0)) add(FX_SFX[fx][0], fr(FX_SFX[fx][1]), FX_SFX[fx][2]);
      break;
    }
    case "plan": add("whoosh2", fr(2), 0.3); if ((p.active || []).length) add("tick", fr(15), 0.4); (p.marks || []).forEach((_, i) => add(i % 2 ? "tick" : "pop", fr(24 + i * 6), 0.3)); break;
  }
  if (s.reveal) { add("riser", t - 1.6, 0.4); drops.push(t); }
}
for (const [i, s] of edit.shots.entries()) for (const x of s.sfx || []) add(x[0], shots[i].from + (x[1] || 0), x[2] ?? 0.5);

// ---------- story clock (shots.json "clock": [{at, label, sub}], Minute Zero signature) ----------
cursor = 0;
const stamps = (edit.clock || []).map((c) => ({ from: anchor(c.at, `clock ${c.label}`), label: c.label, sub: c.sub || "" }));
const clock = stamps.map((c, i) => ({ ...c, from: +c.from.toFixed(3), to: +(i + 1 < stamps.length ? stamps[i + 1].from : narrationEnd).toFixed(3) }));

// ---------- music: story roles, levels relative to the voice, ducking, drops before reveals ----------
// docs/10 section 5d. Songs come from <videoDir>/music.json (pipeline/audio/music.py pick): song, story role, start
// offset in the song, and the loudness of the part that plays. Every song file is normalized to -16 LUFS with a cut
// in the voice band (pipeline/audio/library.py fetch). Levels below are in LU relative to the narration, measured,
// so "bed at -24" means the same for a piano piece and an orchestra (owner feedback 2026-11-20: 002's music was too
// epic and too loud under the explanation).
const LEVEL = { hook: -18, bed: -25, build: -22, peak: -19, outro: -21 }; // under speech
// A Short has no explaining bed: hook then peak (docs/22). The peak must lift over the hook (gate R8d), and the
// whole Short sits a little lower because its captions and cuts are denser.
if (SHORT) Object.assign(LEVEL, { hook: -21, peak: -18, outro: -22 });
const GAP_LIFT = 7;     // dB the music comes up in pauses >= 0.6 s, and in the planned breaths after reveals
const SOLO_LIFT = 13;   // dB before the first word and over the end card (music alone)
const CEIL = -6;        // music never goes above voice - 6 LU, even alone
const FADE = { hook: 0.6, bed: 2.0, build: 1.5, peak: 0.35, outro: 2.5 }; // crossfade into a cue (s); a peak hits
cursor = 0;
const mj = path.join(videoDir, "music.json");
const picks = fs.existsSync(mj) ? JSON.parse(fs.readFileSync(mj, "utf8")).cues : [];
if (!fake && picks.length !== (edit.music || []).length) throw new Error("music.json missing or stale: run python pipeline/audio/music.py pick <videoDir>");
let voiceLufs = -16;
if (!fake) {
  // The narration's integrated loudness: the reference for every music level.
  const { spawnSync } = await import("node:child_process");
  const r = spawnSync("ffmpeg", ["-hide_banner", "-nostats", "-i", path.join(videoDir, "build/narration.mp3"), "-af", "ebur128", "-f", "null", "-"], { encoding: "utf8" });
  const m = [...String(r.stderr || "").matchAll(/I:\s+(-?[\d.]+) LUFS/g)].pop();
  if (m) voiceLufs = parseFloat(m[1]); else console.warn("warning: could not measure the narration loudness; assuming -16 LUFS");
}
// Speech map: a frame is speech from 0.12 s before a word to 0.2 s after it; gaps shorter than 0.6 s stay speech.
const N = Math.ceil(duration * FPS);
const speech = new Uint8Array(N);
for (const w of words) for (let f = Math.floor((w.s - 0.12) * FPS); f <= Math.ceil((w.e + 0.2) * FPS); f++) if (f >= 0 && f < N) speech[f] = 1;
const rawSpeech = speech.slice();
for (let f = 0, g0 = -1; f <= N; f++) {
  if (f < N && !speech[f]) { if (g0 < 0) g0 = f; continue; }
  if (g0 > 0 && f < N && f - g0 < 0.6 * FPS) speech.fill(1, g0, f);
  g0 = -1;
}
const firstWord = words.length ? words[0].s : 0;
// A cue change lands in a pause, never mid-word: the nearest non-speech frame up to 2.5 s before (or 0.5 s after).
function snap(t) {
  const f0 = Math.round(t * FPS);
  for (let d = 0; d <= 2.5 * FPS; d++) {
    if (f0 - d > 0 && f0 - d < N && !rawSpeech[f0 - d]) return (f0 - d) / FPS;
    if (d <= 0.5 * FPS && f0 + d < N && !rawSpeech[f0 + d]) return (f0 + d) / FPS;
  }
  return t;
}
const cues = (edit.music || []).map((c, i) => {
  const p = picks[i] || {};
  const role = p.role || (i === 0 ? "hook" : "bed");
  const at = anchor(c.at, `music ${c.track}`);
  const segLufs = p.seg_lufs ?? -16;
  const base = voiceLufs + (LEVEL[role] ?? -24) - segLufs;
  return {
    track: p.song || c.track, mood: c.track, role, offset: p.offset || 0,
    from: i === 0 ? at : snap(at), anchor: at,
    gain: +Math.min(1, Math.pow(10, base / 20)).toFixed(4),
    cap: +Math.min(1, Math.pow(10, (voiceLufs + CEIL - segLufs) / 20)).toFixed(4),
    fin: FADE[role] ?? 1.2,
  };
});
cues.sort((a, b) => a.from - b.from);
const music = cues.map((c, i) => ({ ...c, fout: i + 1 < cues.length ? cues[i + 1].fin : 3, to: i + 1 < cues.length ? cues[i + 1].from + cues[i + 1].fin : duration }));
// duck[f]: multiplier on every cue's speech level. 1 under speech, GAP_LIFT in pauses, SOLO_LIFT alone; fast attack
// (music gets out of the way of a word in ~0.1 s), slow release (~0.6 s back up); silence 0.75 s before a reveal.
const duck = new Array(N);
const lin = (db) => Math.pow(10, db / 20);
let level = lin(SOLO_LIFT);
for (let f = 0; f < N; f++) {
  const t = f / FPS;
  const solo = t < firstWord - 0.15 || t >= narrationEnd + 0.3;
  const target = speech[f] ? 1 : lin(solo ? SOLO_LIFT : GAP_LIFT);
  level += (target - level) * (target < level ? 0.45 : 0.06);
  let g = level;
  for (const d of drops) { if (t > d - 0.75 && t < d + 0.05) g = 0; else if (t >= d + 0.05 && t < d + 0.6) g *= (t - d) / 0.6; }
  duck[f] = Math.round(g * 1000) / 1000;
}

// ---------- effect takes and levels (owner feedback 2026-11-25: transitions too "bold" and too repetitive) ----------
// Every take is normalized to -20 LUFS (pipeline/audio/library.py SFX_LUFS). The level of an effect is set relative
// to the measured narration, like the music: transitions are felt, not heard over the voice; accents (a number
// landing, a stamp) are clearly audible but still under the voice. Under a word every effect drops UNDER_WORD more.
// The `vol` a shot asks for (0.2-0.6 in the old fixed table) now only nudges the level by up to +-3 dB.
const SFX_FILE_LUFS = -20;
const SFX_LU = { whoosh: -12, whoosh2: -13, whip: -12, riser: -12, boom: -10, impact: -8, hit: -9, stamp: -7, gavel: -8,
  paper: -11, page: -11, typewriter: -13, shutter: -10, click: -12, pop: -11, tick: -14, cash: -9, coins: -10,
  glitch: -11, static: -14, fire: -14, phone: -8, notify: -10,
  alarm: -14, engine: -16, explosion: -9, rumble: -14, hiss: -16, creak: -15, beep: -15, radio: -14, helicopter: -14,
  splash: -12, waves: -17, door: -11 }; // LU relative to the narration (R10 checks the result)
const UNDER_WORD = -4;
const REUSE_GAP = 20; // seconds before the same take may play again (gate G6f)
const alock = fs.existsSync(path.join(pub, "audio.lock.json")) ? JSON.parse(fs.readFileSync(path.join(pub, "audio.lock.json"), "utf8")) : { sfx: {} };
const lastUse = {}; // "id-k" -> last time
let seed = 7;
const rnd = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646; // deterministic: same plan, same mix
sfx.sort((a, b) => a.at - b.at);
for (const x of sfx) {
  const it = alock.sfx?.[x.id] || {};
  const n = Math.max(1, it.n || (it.variants || []).length || 1);
  // Least recently used take; ties broken by the seeded random so the order never becomes a fixed cycle.
  const ks = [...Array(n).keys()].sort((a, b) => ((lastUse[`${x.id}-${a}`] ?? -1e9) - (lastUse[`${x.id}-${b}`] ?? -1e9)) || rnd() - 0.5);
  const k = ks[0];
  // Every take of this effect played in the last REUSE_GAP seconds: skip this hit rather than repeat a take (G6f).
  if (n > 1 && lastUse[`${x.id}-${k}`] !== undefined && x.at - lastUse[`${x.id}-${k}`] < REUSE_GAP) { x.skip = true; continue; }
  lastUse[`${x.id}-${k}`] = x.at;
  x.v = n > 1 || it.n ? k : undefined;
  x.len = (it.variants?.[k]?.seconds ?? it.seconds) ?? 1.0;
  // Small pitch and level variation per hit (+-1 semitone, +-1.5 dB): the same take never sounds identical twice.
  x.rate = +(Math.pow(2, (rnd() * 2 - 1) / 12)).toFixed(3);
  // Under a word anywhere in the effect's own length (not only at its start): R10a measures the whole tail.
  const f0 = Math.max(0, Math.round(x.at * FPS)), f1 = Math.min(N, Math.ceil((x.at + x.len / x.rate) * FPS));
  let under = 0;
  for (let f = f0; f < f1; f++) if (rawSpeech[f]) { under = UNDER_WORD; break; }
  if (SHORT) under -= 1.5; // dense captions and cuts: effects stay further back
  const nudge = Math.max(-3, Math.min(3, 20 * Math.log10((x.vol || 0.5) / 0.45)));
  const db = voiceLufs + (SFX_LU[x.id] ?? -18) - SFX_FILE_LUFS + under + nudge + (rnd() * 3 - 1.5);
  x.vol = +Math.min(1, Math.pow(10, db / 20)).toFixed(4);
}
for (let i = sfx.length - 1; i >= 0; i--) if (sfx[i].skip) sfx.splice(i, 1);
// ---------- Short captions (docs/22): 1-3 words per card, numbers as figures, accent on figures and key words ----------
// shots.json "captions": {"map": {"thirteen point three billion": "$13.3B"}, "hi": ["never"]}. A mapped phrase
// becomes one card in the accent colour. A card ends at a comma or full stop, after 3 words, or at 0.9 s.
const captions = [];
if (SHORT) {
  const cmap = Object.entries((edit.captions || {}).map || {}).map(([k, v]) => [k.split(/\s+/).map(norm), v]).sort((a, b) => b[0].length - a[0].length);
  const hiSet = new Set(((edit.captions || {}).hi || []).map(norm));
  const toks = [];
  for (let k = 0; k < words.length; ) {
    const m = cmap.find(([ws]) => ws.every((n, j) => nw[k + j] === n));
    if (m) { const last = words[k + m[0].length - 1]; toks.push({ t: m[1] + (/[,.!?]$/.test(last.w) ? last.w.slice(-1) : ""), s: words[k].s, e: last.e, hi: true }); k += m[0].length; continue; }
    const w = words[k];
    toks.push({ t: w.w.replace(/\*/g, ""), s: w.s, e: w.e, hi: /[0-9$%]/.test(w.w) || hiSet.has(nw[k]) || /^\*.*\*[,.!?]?$/.test(w.w) });
    k++;
  }
  let cur = null;
  const flush = () => { if (cur) { captions.push({ t: cur.ws.map((x) => x.t).join(" ").replace(/[,.]$/, ""), from: +cur.s.toFixed(3), to: +cur.e.toFixed(3), hi: cur.ws.some((x) => x.hi) }); cur = null; } };
  for (const x of toks) {
    if (cur && (x.s - cur.e > 0.35 || cur.ws.length >= 3 || x.e - cur.s > 0.9 || x.hi || cur.ws.some((y) => y.hi))) flush();
    cur = cur ? { ...cur, e: x.e, ws: [...cur.ws, x] } : { s: x.s, e: x.e, ws: [x] };
    if (/[,.!?;:]$/.test(x.t)) flush();
  }
  flush();
  // Each card stays until the next one starts (no flicker in short gaps), the last one until the end.
  for (let i = 0; i < captions.length; i++) captions[i].to = +Math.max(captions[i].to, Math.min(i + 1 < captions.length ? captions[i + 1].from : duration, captions[i].to + 0.35)).toFixed(3);
}
const hook = SHORT && edit.hook && edit.hook.text ? { text: edit.hook.text, to: edit.hook.to ?? 2.6 } : null;
const props = { duration, voice: fake ? null : "narration.mp3", ...(SHORT ? { captions, hook } : {}), shots: shots.map(({ id, from, to, kind, props, in: tin }) => ({ id, from, to, kind, props, in: tin })), sfx, music, duck, drops, clock };
// Music stem (no voice, no effects): the render gates measure it against the narration (R8) after the render.
fs.mkdirSync(pub, { recursive: true });
fs.writeFileSync(path.join(pub, "props-music.json"), JSON.stringify({ ...props, voice: null, sfx: [] }));
// Effects stem (no voice, no music): R10 measures the effects against the narration.
fs.writeFileSync(path.join(pub, "props-sfx.json"), JSON.stringify({ ...props, voice: null, music: [] }));
fs.writeFileSync(path.join(pub, "props.json"), JSON.stringify(props));
fs.writeFileSync(path.join(pub, "plan.json"), JSON.stringify({ format: SHORT ? "short" : "long", duration, narrationEnd, firstWord, voiceLufs, theme, shots, sfx, music, drops, clock, captions, hook, assetsUsed: [...used] }, null, 1));
if (!fake) fs.copyFileSync(path.join(videoDir, "build/narration.mp3"), path.join(pub, "narration.mp3"));
const lens = (SHORT ? shots : shots.slice(0, -1)).map((s) => s.to - s.from).sort((a, b) => a - b);
console.log(`theme ${theme}, ${clock.length} clock stamps, ${shots.length} shots, ${duration.toFixed(1)} s, median shot ${lens[Math.floor(lens.length / 2)].toFixed(2)} s, max ${lens[lens.length - 1].toFixed(2)} s, ${sfx.length} sfx, ${music.length} music cues, ${drops.length} drops`);
