import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { COLOR, EASE, FONT } from "../tokens";
import { clamp, Ink, Marker, Paper, useP } from "../lib";

// Kinetic type: a key line slammed word by word. Words wrapped in *stars* get the italic accent,
// words in _underscores_ get the highlighter. Use for the 1-2 lines per chapter that carry the story.
export const Kinetic: React.FC<any> = ({ lines, bg = "ink", every = 4, size = 150, align = "left" }) => {
  const f = useCurrentFrame();
  const words: { w: string; line: number; i: number }[] = [];
  (lines as string[]).forEach((l, li) => l.split(" ").forEach((w) => words.push({ w, line: li, i: words.length })));
  const Bg = bg === "paper" ? Paper : Ink;
  const base = bg === "paper" ? COLOR.textInk : COLOR.text;
  const drift = interpolate(f, [0, 200], [0, -30], clamp);
  return (
    <Bg>
      <AbsoluteFill style={{ justifyContent: "center", padding: "0 150px", alignItems: align === "center" ? "center" : "flex-start", transform: `translateX(${drift}px)` }}>
        {(lines as string[]).map((_, li) => (
          <div key={li} style={{ display: "flex", flexWrap: "wrap", gap: "0 0.26em", fontFamily: FONT.display, fontWeight: 900, fontSize: size, lineHeight: 1.04, letterSpacing: "-0.015em", color: base }}>
            {words.filter((w) => w.line === li).map(({ w, i }) => {
              const at = i * every;
              const p = interpolate(f, [at, at + 7], [0, 1], { ...clamp, easing: EASE.snap });
              const accent = /^\*.*\*[.,!?]*$/.test(w);
              const mark = /^_.*_[.,!?]*$/.test(w);
              const clean = w.replace(/[*_]/g, "");
              const mp = interpolate(f, [at + 6, at + 16], [0, 1], clamp);
              const inner = mark ? <Marker p={mp}><span style={{ color: COLOR.textInk }}>{clean}</span></Marker> : clean;
              return (
                <span key={i} style={{ display: "inline-block", opacity: p, transform: `translateY(${(1 - p) * 60}px) scale(${0.9 + 0.1 * p})`, fontStyle: accent ? "italic" : "normal", color: accent ? (bg === "paper" ? COLOR.red : COLOR.marker) : undefined }}>{inner}</span>
              );
            })}
          </div>
        ))}
      </AbsoluteFill>
    </Bg>
  );
};
