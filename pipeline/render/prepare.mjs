// Build Remotion props from a video's timeline.json (voice timings) and scenes.json (visual plan).
// Usage: node prepare.mjs <videoDir> [--fake]
// --fake builds a timeline from script.md at 150 words per minute, for render tests without audio.
import fs from "node:fs";
import path from "node:path";

const videoDir = path.resolve(process.argv[2]);
const fake = process.argv.includes("--fake");
const norm = (w) => w.toLowerCase().replace(/[^a-z0-9$%.]/g, "").replace(/\.$/, "");

function fakeTimeline() {
  const body = fs.readFileSync(path.join(videoDir, "script.md"), "utf8").split("\n---\n")[1];
  const words = [];
  let t = 0.3;
  for (const line of body.split("\n")) {
    const l = line.trim();
    if (!l || l.startsWith("#") || l.startsWith("[")) continue;
    for (const w of l.split(/\s+/)) {
      words.push({ w, s: +t.toFixed(3), e: +(t + 0.34).toFixed(3) });
      t += 0.4;
    }
  }
  return { duration: t + 1, sections: [{ words }] };
}

const timeline = fake ? fakeTimeline() : JSON.parse(fs.readFileSync(path.join(videoDir, "build/timeline.json"), "utf8"));
const words = timeline.sections.flatMap((s) => s.words);
const normWords = words.map((w) => norm(w.w));
const plan = JSON.parse(fs.readFileSync(path.join(videoDir, "scenes.json"), "utf8"));

let cursor = 0;
const starts = plan.scenes.map((sc, i) => {
  if (i === 0 && !sc.at) return 0;
  const needle = sc.at.split(/\s+/).map(norm);
  for (let k = cursor; k <= normWords.length - needle.length; k++) {
    if (needle.every((n, j) => normWords[k + j] === n)) {
      cursor = k + 1;
      return Math.max(0, words[k].s - 0.2);
    }
  }
  throw new Error(`Anchor not found (scene ${i}): "${sc.at}"`);
});

// Footage from pipeline/footage/fetch.py, if it ran.
const out = path.join(path.dirname(new URL(import.meta.url).pathname), "public");
const footagePath = path.join(out, "footage.json");
const footage = fs.existsSync(footagePath) ? JSON.parse(fs.readFileSync(footagePath, "utf8")) : {};

const END_HOLD = 18; // seconds kept for YouTube end-screen elements
const narrationEnd = timeline.duration;
const scenes = plan.scenes.map((sc, i) => ({
  from: starts[i],
  to: i + 1 < starts.length ? starts[i + 1] : narrationEnd,
  type: sc.type,
  props: sc.props || {},
  broll: footage[String(i)] || [],
}));
scenes.push({ from: narrationEnd, to: narrationEnd + END_HOLD, type: "endscreen", props: {}, broll: [] });

// Chapter tags at each section start (title without the "(m:ss)" suffix), skipping the cold open.
const chapters = (timeline.sections || [])
  .slice(1)
  .filter((s) => s.title && s.words && s.words.length)
  .map((s) => ({ at: s.words[0].s, title: s.title.replace(/\s*\(\d+:\d+\)\s*$/, "") }));

const props = {
  duration: narrationEnd + END_HOLD,
  audio: fake ? null : "narration.mp3",
  sfx: fs.existsSync(path.join(out, "sfx/whoosh.wav")),
  scenes,
  words,
  chapters,
};
fs.mkdirSync(out, { recursive: true }); // public dir
fs.writeFileSync(path.join(out, "props.json"), JSON.stringify(props));
if (!fake) fs.copyFileSync(path.join(videoDir, "build/narration.mp3"), path.join(out, "narration.mp3"));
console.log(`${scenes.length} scenes, ${timeline.duration.toFixed(1)}s`);
for (const s of scenes) if (s.to - s.from < 2) console.log(`warning: short scene ${s.type} at ${s.from.toFixed(1)}s`);
