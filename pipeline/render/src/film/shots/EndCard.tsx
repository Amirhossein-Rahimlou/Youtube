import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { ACCENT_STYLE, BRAND, COLOR, FONT } from "../tokens";
import { clamp, Ink, useP } from "../lib";

// Last 18 s: space for YouTube end-screen elements (one video, one playlist, subscribe).
export const EndCard: React.FC<any> = ({ line = "Watch the next one." }) => {
  const f = useCurrentFrame();
  const p = useP(0, 20);
  const pulse = 0.5 + 0.5 * Math.sin(f / 20);
  const slot = (w: number, h: number) => <div style={{ width: w, height: h, border: `3px solid rgba(244,239,227,${0.18 + 0.1 * pulse})` }} />;
  return (
    <Ink>
      <AbsoluteFill style={{ padding: "120px 150px", opacity: p }}>
        <div style={{ fontFamily: FONT.label, fontWeight: 800, fontSize: 30, letterSpacing: "0.3em", color: COLOR.marker, textTransform: "uppercase" }}>Watch next</div>
        <div style={{ fontFamily: FONT.display, fontWeight: 900, fontStyle: ACCENT_STYLE, fontSize: 92, color: COLOR.text, marginTop: 14, maxWidth: 1500 }}>{line}</div>
        <div style={{ display: "flex", gap: 80, marginTop: 70 }}>{slot(780, 440)}{slot(780, 440)}</div>
      </AbsoluteFill>
      <div style={{ position: "absolute", right: 150, bottom: 90, fontFamily: FONT.display, fontWeight: 900, fontSize: 56, color: COLOR.text, opacity: interpolate(f, [20, 40], [0, 1], clamp) }}>
        {BRAND[0]} <span style={{ color: COLOR.marker, fontStyle: ACCENT_STYLE }}>{BRAND[1]}</span>
      </div>
    </Ink>
  );
};
