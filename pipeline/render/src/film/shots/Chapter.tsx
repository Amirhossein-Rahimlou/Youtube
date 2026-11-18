import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { ACCENT_STYLE, COLOR, EASE, FONT } from "../tokens";
import { clamp, Paper, useP } from "../lib";

// Chapter break: giant numeral, title set in, rule drawn. A breath between acts (music swells here).
export const Chapter: React.FC<any> = ({ dur, n, title, sub }) => {
  const f = useCurrentFrame();
  const pn = useP(0, 18, EASE.snap);
  const pt = useP(8, 24);
  const pr = useP(14, 34, EASE.inOut);
  const ps = useP(22, 36);
  const drift = interpolate(f, [0, dur], [0, -40], clamp);
  return (
    <Paper tone="paper">
      <AbsoluteFill style={{ padding: "0 150px", justifyContent: "center", transform: `translateX(${drift}px)` }}>
        <div style={{ display: "flex", alignItems: "flex-end", gap: 50 }}>
          <div style={{ fontFamily: FONT.display, fontWeight: 900, fontSize: 420, lineHeight: 0.8, color: COLOR.red, opacity: pn, transform: `translateY(${(1 - pn) * 80}px)` }}>{String(n).padStart(2, "0")}</div>
          <div style={{ paddingBottom: 22 }}>
            <div style={{ fontFamily: FONT.label, fontWeight: 800, fontSize: 30, letterSpacing: "0.3em", textTransform: "uppercase", color: COLOR.mutedInk, opacity: pt }}>Chapter {n}</div>
            <div style={{ fontFamily: FONT.display, fontWeight: 900, fontStyle: ACCENT_STYLE, fontSize: 128, lineHeight: 1.0, color: COLOR.textInk, opacity: pt, transform: `translateX(${(1 - pt) * 40}px)`, maxWidth: 1250 }}>{title}</div>
          </div>
        </div>
        <div style={{ height: 6, background: COLOR.textInk, width: `${pr * 100}%`, marginTop: 40 }} />
        {sub ? <div style={{ fontFamily: FONT.display, fontStyle: ACCENT_STYLE, fontWeight: 700, fontSize: 44, color: COLOR.mutedInk, marginTop: 26, opacity: ps }}>{sub}</div> : null}
      </AbsoluteFill>
    </Paper>
  );
};
