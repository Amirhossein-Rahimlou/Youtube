import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { COLOR, EASE, FONT } from "../tokens";
import { clamp, Paper, useShake } from "../lib";

// Court filing / official document, typed out line by line, then a red stamp slams down (frame `stampAt`).
// Text must match the real filing (case number, court, date). The stamp text is our annotation.
export const Docket: React.FC<any> = ({ dur, lines, stamp, stampAt = 46, cps = 2.2, focusLine }) => {
  const f = useCurrentFrame();
  const total = (lines as string[]).join("").length;
  const shown = Math.floor(f * cps * 2);
  let used = 0;
  const cam = interpolate(f, [0, dur], [1.04, 1.16], { ...clamp, easing: EASE.inOut });
  const sp = interpolate(f, [stampAt - 4, stampAt], [0, 1], { ...clamp, easing: EASE.out });
  const sh = useShake(stampAt, 20, 14);
  return (
    <AbsoluteFill style={{ background: COLOR.ink2, transform: `translate(${sh.x}px, ${sh.y}px)` }}>
      <AbsoluteFill style={{ transform: `scale(${cam}) rotate(-1deg)`, justifyContent: "center", alignItems: "center" }}>
        <div style={{ width: 1300, height: 900, position: "relative", boxShadow: "0 40px 90px rgba(0,0,0,0.65)" }}>
          <Paper tone="paper" />
          <div style={{ position: "absolute", inset: "80px 100px", fontFamily: FONT.mono, fontWeight: 500, fontSize: 36, lineHeight: 1.65, color: COLOR.textInk, whiteSpace: "pre-wrap" }}>
            {(lines as string[]).map((l, i) => {
              const n = Math.max(0, Math.min(l.length, shown - used));
              used += l.length;
              const isFocus = focusLine === i;
              return (
                <div key={i} style={{ fontWeight: isFocus ? 800 : 500, fontSize: isFocus ? 44 : 36, textAlign: i < 2 ? "center" : "left", borderBottom: i === 1 ? `2px solid ${COLOR.textInk}` : "none", paddingBottom: i === 1 ? 18 : 0, marginBottom: i === 1 ? 24 : 0 }}>
                  {l.slice(0, n)}{n > 0 && n < l.length ? "▌" : ""}
                  {n === 0 && l.length === 0 ? " " : ""}
                </div>
              );
            })}
          </div>
          {stamp && f >= stampAt - 4 ? (
            <div style={{ position: "absolute", right: 70, bottom: 120, transform: `rotate(-14deg) scale(${2.2 - 1.2 * sp})`, opacity: sp * 0.92, border: `10px solid ${COLOR.red}`, color: COLOR.red, fontFamily: FONT.label, fontWeight: 800, fontSize: 92, letterSpacing: "0.06em", padding: "10px 36px", textTransform: "uppercase", mixBlendMode: "multiply" }}>
              {stamp}
            </div>
          ) : null}
        </div>
      </AbsoluteFill>
      {total ? null : null}
    </AbsoluteFill>
  );
};
