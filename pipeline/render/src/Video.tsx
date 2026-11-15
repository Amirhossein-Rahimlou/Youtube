import React from "react";
import {
  AbsoluteFill, Audio, OffthreadVideo, Sequence, staticFile, useCurrentFrame, useVideoConfig, interpolate,
} from "remotion";
import { C, fontFamily } from "./theme";
import { SceneView, Scene } from "./scenes";

export type Word = { w: string; s: number; e: number };
export type Chapter = { at: number; title: string };
export type VideoProps = {
  duration: number;
  audio: string | null;
  sfx?: boolean;
  scenes: (Scene & { broll?: string[] })[];
  words: Word[];
  chapters?: Chapter[];
};

const CLIP_SECONDS = 4.5; // visual change cadence inside a scene (retention standard: 3 to 5 s)
const DATA_TYPES = ["bars", "line", "balance", "split", "timeline", "cards", "shrink", "counter"];

const Grid: React.FC = () => {
  const f = useCurrentFrame();
  const shift = (f * 0.3) % 80;
  return (
    <AbsoluteFill style={{ background: `radial-gradient(ellipse at 30% 20%, ${C.bg2} 0%, ${C.bg} 70%)` }}>
      <AbsoluteFill
        style={{
          backgroundImage: `linear-gradient(${C.grid} 1px, transparent 1px), linear-gradient(90deg, ${C.grid} 1px, transparent 1px)`,
          backgroundSize: "80px 80px",
          backgroundPosition: `${shift}px ${shift}px`,
        }}
      />
    </AbsoluteFill>
  );
};

// One b-roll clip with a slow Ken Burns move.
const Clip: React.FC<{ src: string; dur: number; dir: number }> = ({ src, dur, dir }) => {
  const f = useCurrentFrame();
  const scale = interpolate(f, [0, dur], dir > 0 ? [1.0, 1.12] : [1.12, 1.0]);
  const x = interpolate(f, [0, dur], [0, dir * 30]);
  const fade = interpolate(f, [0, 6], [0, 1], { extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ opacity: fade, transform: `scale(${scale}) translateX(${x}px)` }}>
      <OffthreadVideo src={staticFile(src)} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
    </AbsoluteFill>
  );
};

// Rotates the scene's clips every CLIP_SECONDS. Data scenes get a blurred, dark background
// so the chart stays readable; text scenes show the footage more clearly.
const BRoll: React.FC<{ clips: string[]; durationInFrames: number; data: boolean }> = ({ clips, durationInFrames, data }) => {
  const { fps } = useVideoConfig();
  const seg = Math.round(CLIP_SECONDS * fps);
  const n = Math.ceil(durationInFrames / seg);
  return (
    <AbsoluteFill style={{ filter: data ? "blur(14px) brightness(0.32) saturate(0.8)" : "brightness(0.5) saturate(0.9)" }}>
      {Array.from({ length: n }).map((_, k) => (
        <Sequence key={k} from={k * seg} durationInFrames={Math.min(seg, durationInFrames - k * seg)}>
          <Clip src={clips[k % clips.length]} dur={seg} dir={k % 2 ? -1 : 1} />
        </Sequence>
      ))}
      {!data ? (
        <AbsoluteFill style={{ background: "linear-gradient(90deg, rgba(11,16,32,0.85) 0%, rgba(11,16,32,0.35) 60%, rgba(11,16,32,0.15) 100%)" }} />
      ) : null}
    </AbsoluteFill>
  );
};

// Bottom caption: current phrase of up to 6 words, active word highlighted.
const Captions: React.FC<{ words: Word[] }> = ({ words }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = f / fps;
  const idx = words.findIndex((w) => w.s <= t && t < w.e + 0.25);
  if (idx < 0) return null;
  const start = Math.floor(idx / 6) * 6;
  const chunk = words.slice(start, start + 6);
  return (
    <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center", paddingBottom: 60 }}>
      <div style={{ fontFamily, fontSize: 52, fontWeight: 800, color: C.fg, background: "rgba(5,8,18,0.78)", padding: "12px 28px", borderRadius: 14, maxWidth: 1600, textAlign: "center" }}>
        {chunk.map((w, i) => (
          <span key={i} style={{ color: start + i === idx ? C.accent : C.fg }}>{w.w} </span>
        ))}
      </div>
    </AbsoluteFill>
  );
};

const ChapterTag: React.FC<{ title: string; index: number }> = ({ title, index }) => {
  const f = useCurrentFrame();
  const x = interpolate(f, [0, 12, 78, 90], [-700, 0, 0, -700], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <div style={{ position: "absolute", top: 60, left: 0, transform: `translateX(${x}px)`, fontFamily, display: "flex", alignItems: "center" }}>
      <div style={{ background: C.accent, color: C.bg, fontWeight: 800, fontSize: 30, padding: "14px 22px" }}>{String(index).padStart(2, "0")}</div>
      <div style={{ background: "rgba(5,8,18,0.85)", color: C.fg, fontWeight: 600, fontSize: 30, padding: "14px 26px" }}>{title}</div>
    </div>
  );
};

const Brand: React.FC = () => (
  <div style={{ position: "absolute", top: 36, right: 48, fontFamily, fontWeight: 800, fontSize: 26, color: C.fg, opacity: 0.6, letterSpacing: 1 }}>
    PRICED <span style={{ color: C.accent }}>IN</span>
  </div>
);

export const Video: React.FC<VideoProps> = ({ audio, sfx, scenes, words, chapters = [] }) => {
  const { fps } = useVideoConfig();
  return (
    <AbsoluteFill style={{ backgroundColor: C.bg }}>
      <Grid />
      {scenes.map((s, i) => {
        const from = Math.round(s.from * fps);
        const dur = Math.max(1, Math.round(s.to * fps) - from);
        const clips = s.broll || [];
        return (
          <Sequence key={i} from={from} durationInFrames={dur}>
            {clips.length ? <BRoll clips={clips} durationInFrames={dur} data={DATA_TYPES.includes(s.type)} /> : null}
            <SceneView scene={s} durationInFrames={dur} />
            {sfx && i > 0 ? <Audio src={staticFile("sfx/whoosh.wav")} volume={0.35} /> : null}
            {sfx && s.type === "counter" ? (
              <Sequence from={44}><Audio src={staticFile(String(s.props?.color || "").includes("ff5a5f") ? "sfx/hit.wav" : "sfx/tick.wav")} volume={0.5} /></Sequence>
            ) : null}
          </Sequence>
        );
      })}
      {chapters.map((c, i) => (
        <Sequence key={`c${i}`} from={Math.round(c.at * fps)} durationInFrames={90}>
          <ChapterTag title={c.title} index={i + 1} />
        </Sequence>
      ))}
      <Brand />
      <Captions words={words} />
      {audio ? <Audio src={staticFile(audio)} /> : null}
    </AbsoluteFill>
  );
};
