import React from "react";
import { AbsoluteFill, Audio, Sequence, staticFile, useCurrentFrame, useVideoConfig, interpolate } from "remotion";
import { C, fontFamily } from "./theme";
import { SceneView, Scene } from "./scenes";

export type Word = { w: string; s: number; e: number };
export type VideoProps = { duration: number; audio: string | null; scenes: Scene[]; words: Word[] };

const Background: React.FC = () => {
  const f = useCurrentFrame();
  const shift = (f * 0.3) % 80;
  return (
    <AbsoluteFill
      style={{
        background: `radial-gradient(ellipse at 30% 20%, ${C.bg2} 0%, ${C.bg} 70%)`,
      }}
    >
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

// Bottom caption: current phrase of up to 7 words, active word highlighted.
const Captions: React.FC<{ words: Word[] }> = ({ words }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = f / fps;
  const idx = words.findIndex((w) => w.s <= t && t < w.e + 0.25);
  if (idx < 0) return null;
  const start = Math.floor(idx / 7) * 7;
  const chunk = words.slice(start, start + 7);
  return (
    <AbsoluteFill style={{ justifyContent: "flex-end", alignItems: "center", paddingBottom: 56 }}>
      <div
        style={{
          fontFamily,
          fontSize: 40,
          fontWeight: 600,
          color: C.fg,
          background: "rgba(5,8,18,0.72)",
          padding: "10px 22px",
          borderRadius: 12,
          maxWidth: 1500,
          textAlign: "center",
        }}
      >
        {chunk.map((w, i) => (
          <span key={i} style={{ color: start + i === idx ? C.accent : C.fg }}>
            {w.w}{" "}
          </span>
        ))}
      </div>
    </AbsoluteFill>
  );
};

const Brand: React.FC = () => {
  const f = useCurrentFrame();
  const o = interpolate(f, [0, 20], [0, 0.55], { extrapolateRight: "clamp" });
  return (
    <div style={{ position: "absolute", top: 36, right: 48, fontFamily, fontWeight: 800, fontSize: 26, color: C.fg, opacity: o, letterSpacing: 1 }}>
      PRICED <span style={{ color: C.accent }}>IN</span>
    </div>
  );
};

export const Video: React.FC<VideoProps> = ({ audio, scenes, words }) => {
  const { fps } = useVideoConfig();
  return (
    <AbsoluteFill style={{ backgroundColor: C.bg }}>
      <Background />
      {scenes.map((s, i) => {
        const from = Math.round(s.from * fps);
        const dur = Math.max(1, Math.round(s.to * fps) - from);
        return (
          <Sequence key={i} from={from} durationInFrames={dur}>
            <SceneView scene={s} durationInFrames={dur} />
          </Sequence>
        );
      })}
      <Brand />
      <Captions words={words} />
      {audio ? <Audio src={staticFile(audio)} /> : null}
    </AbsoluteFill>
  );
};
