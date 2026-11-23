import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { COLOR, EASE, FONT, LOOK } from "../tokens";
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
  if (LOOK.kinetic === "type") {
    // Typed out letter by letter with a block caret, left aligned in a condensed face; accent words print inside
    // an accent block. Reads as a terminal or a receipt printer (look variant added 2026-11-23 for video 004).
    const cps = 1.4; // frames per letter
    let t = 0;
    const per = words.map((w) => { const s0 = t; t += (w.w.replace(/[*_]/g, "").length + 1) * cps; return s0; });
    const done = t;
    const blink = Math.floor(f / 8) % 2 === 0;
    return (
      <Bg>
        <AbsoluteFill style={{ justifyContent: "center", padding: "0 170px", transform: `translateX(${drift * 0.5}px)` }}>
          {(lines as string[]).map((_, li) => (
            <div key={li} style={{ display: "flex", flexWrap: "wrap", gap: "0 0.3em", fontFamily: FONT.display, fontWeight: 900, fontSize: size * 0.9, lineHeight: 1.12, color: base, textTransform: "uppercase" }}>
              {words.filter((w) => w.line === li).map(({ w, i }) => {
                const accent = /^[*_].*[*_][.,!?]*$/.test(w);
                const clean = w.replace(/[*_]/g, "");
                const n = Math.max(0, Math.min(clean.length, Math.floor((f - per[i]) / cps)));
                const shown = clean.slice(0, n);
                const last = f >= per[i] && (i === words.length - 1 ? true : f < per[i + 1]);
                return (
                  <span key={i} style={{ display: "inline-block", position: "relative", padding: accent ? "0 0.12em" : 0, background: accent && n > 0 ? COLOR.marker : undefined, color: accent ? COLOR.textInk : undefined }}>
                    <span style={{ visibility: "hidden" }}>{clean}</span>
                    <span style={{ position: "absolute", left: accent ? "0.12em" : 0, top: 0 }}>{shown}{last && (f < done || blink) ? <span style={{ color: COLOR.marker }}>▌</span> : null}</span>
                  </span>
                );
              })}
            </div>
          ))}
        </AbsoluteFill>
      </Bg>
    );
  }
  if (LOOK.kinetic === "focus") {
    // Centered; each word sharpens out of a blur and settles; accent words get an accent underline that draws.
    const zoom = interpolate(f, [0, 200], [1.0, 1.05], clamp);
    return (
      <Bg>
        <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", padding: "0 160px", transform: `scale(${zoom})` }}>
          {(lines as string[]).map((_, li) => (
            <div key={li} style={{ display: "flex", flexWrap: "wrap", justifyContent: "center", gap: "0 0.26em", fontFamily: FONT.display, fontWeight: 900, fontSize: size * 0.92, lineHeight: 1.1, color: base }}>
              {words.filter((w) => w.line === li).map(({ w, i }) => {
                const at = i * every;
                const p = interpolate(f, [at, at + 9], [0, 1], { ...clamp, easing: EASE.out });
                const accent = /^[*_].*[*_][.,!?]*$/.test(w);
                const clean = w.replace(/[*_]/g, "");
                const up = interpolate(f, [at + 8, at + 18], [0, 1], { ...clamp, easing: EASE.out });
                return (
                  <span key={i} style={{ position: "relative", display: "inline-block", opacity: p, filter: p < 0.98 ? `blur(${(1 - p) * 14}px)` : undefined,
                    letterSpacing: `${(1 - p) * 0.2}em`, color: accent ? COLOR.marker : undefined }}>
                    {clean}
                    {accent ? <span style={{ position: "absolute", left: 0, right: 0, bottom: "0.02em", height: "0.08em", background: COLOR.marker, transform: `scaleX(${up})`, transformOrigin: "left" }} /> : null}
                  </span>
                );
              })}
            </div>
          ))}
        </AbsoluteFill>
      </Bg>
    );
  }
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
