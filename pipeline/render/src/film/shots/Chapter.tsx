import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { ACCENT_STYLE, COLOR, EASE, FONT, LOOK } from "../tokens";
import { clamp, Ink, Paper, useP } from "../lib";

// Chapter break: giant numeral, title set in, rule drawn. A breath between acts (music swells here).
export const Chapter: React.FC<any> = ({ dur, n, title, sub }) => {
  const f = useCurrentFrame();
  const pn = useP(0, 18, EASE.snap);
  const pt = useP(8, 24);
  const pr = useP(14, 34, EASE.inOut);
  const ps = useP(22, 36);
  const drift = interpolate(f, [0, dur], [0, -40], clamp);
  if (LOOK.chapter === "band") {
    // A wide accent band wipes across the middle of an ink frame, the title is printed on the band in ink, the part
    // number sits above in mono. Neither the paper numeral card nor the slate card (variant added 2026-11-23).
    const wipe = interpolate(f, [0, 16], [0, 1], { ...clamp, easing: EASE.inOut });
    const slide = interpolate(f, [0, dur], [0, -30], clamp);
    return (
      <Ink>
        <AbsoluteFill style={{ justifyContent: "center" }}>
          <div style={{ fontFamily: FONT.mono, fontWeight: 800, fontSize: 40, letterSpacing: "0.3em", textTransform: "uppercase", color: COLOR.marker, padding: "0 150px", marginBottom: 26, opacity: pt }}>Part {String(n).padStart(2, "0")}</div>
          <div style={{ background: COLOR.marker, clipPath: `inset(0 ${(1 - wipe) * 100}% 0 0)`, padding: "36px 150px" }}>
            <div style={{ fontFamily: FONT.display, fontWeight: 900, fontSize: 120, lineHeight: 1.0, color: COLOR.textInk, transform: `translateX(${slide + (1 - pt) * 60}px)`, opacity: pt, maxWidth: 1600 }}>{title}</div>
          </div>
          {sub ? <div style={{ fontFamily: FONT.label, fontWeight: 700, fontSize: 40, color: COLOR.muted, padding: "0 150px", marginTop: 28, opacity: ps }}>{sub}</div> : null}
        </AbsoluteFill>
      </Ink>
    );
  }
  if (LOOK.chapter === "slate") {
    // Ink card: a huge outline numeral bleeds off the right edge, an accent bar draws across the top, the title
    // sits low left. Reads as a different show from the paper "numeral" card.
    const zoom = interpolate(f, [0, dur], [1.0, 1.08], clamp);
    return (
      <Ink>
        <div style={{ position: "absolute", right: -140, top: -150, fontFamily: FONT.display, fontWeight: 900, fontSize: 900, lineHeight: 0.8,
          color: "transparent", WebkitTextStroke: `6px ${COLOR.marker}`, opacity: 0.55 * pn, transform: `scale(${zoom}) translateX(${(1 - pn) * 120}px)` }}>
          {String(n).padStart(2, "0")}
        </div>
        <div style={{ position: "absolute", left: 0, top: 120, height: 14, width: `${pr * 62}%`, background: COLOR.marker }} />
        <AbsoluteFill style={{ padding: "0 150px 170px", justifyContent: "flex-end" }}>
          <div style={{ fontFamily: FONT.mono, fontWeight: 800, fontSize: 34, letterSpacing: "0.2em", textTransform: "uppercase", color: COLOR.marker, opacity: pt }}>Part {n}</div>
          <div style={{ fontFamily: FONT.display, fontWeight: 900, fontSize: 132, lineHeight: 1.0, color: COLOR.text, opacity: pt, transform: `translateY(${(1 - pt) * 40}px)`, maxWidth: 1300, marginTop: 12 }}>{title}</div>
          {sub ? <div style={{ fontFamily: FONT.label, fontWeight: 700, fontSize: 38, color: COLOR.muted, marginTop: 22, opacity: ps }}>{sub}</div> : null}
        </AbsoluteFill>
      </Ink>
    );
  }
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
