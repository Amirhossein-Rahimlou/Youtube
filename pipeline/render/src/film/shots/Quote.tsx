import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { COLOR, EASE, FONT } from "../tokens";
import { clamp, Ink, Print, useP } from "../lib";

// A real, sourced quote with the speaker's real photo. Words appear in sync, the key phrase in italic marker.
export const Quote: React.FC<any> = ({ dur, text, by, role, img, every = 5, credit }) => {
  const f = useCurrentFrame();
  const words = (text as string).split(" ");
  const pi = useP(0, 16);
  const pb = useP(words.length * every, words.length * every + 12);
  const cam = interpolate(f, [0, dur], [1, 1.05], { ...clamp, easing: EASE.inOut });
  return (
    <Ink>
      <AbsoluteFill style={{ flexDirection: "row", alignItems: "center", padding: "0 130px", gap: 110, transform: `scale(${cam})` }}>
        {img ? <div style={{ opacity: pi, transform: `translateX(${(1 - pi) * -80}px)` }}><Print img={img} w={560} h={700} rot={-3} pos="50% 25%" /></div> : null}
        <div style={{ flex: 1 }}>
          <div style={{ fontFamily: FONT.display, fontWeight: 900, fontSize: 260, lineHeight: 0.5, color: COLOR.marker, height: 110 }}>“</div>
          <div style={{ fontFamily: FONT.display, fontWeight: 900, fontSize: words.length > 8 ? 92 : 128, lineHeight: 1.06, color: COLOR.text }}>
            {words.map((w, i) => {
              const p = interpolate(f, [8 + i * every, 14 + i * every], [0, 1], { ...clamp, easing: EASE.out });
              return <span key={i} style={{ opacity: p, display: "inline-block", marginRight: "0.25em", transform: `translateY(${(1 - p) * 20}px)` }}>{w}</span>;
            })}
          </div>
          <div style={{ fontFamily: FONT.label, fontWeight: 800, fontSize: 34, letterSpacing: "0.12em", textTransform: "uppercase", color: COLOR.marker, marginTop: 40, opacity: pb }}>{by}</div>
          {role ? <div style={{ fontFamily: FONT.label, fontWeight: 500, fontSize: 30, color: COLOR.muted, marginTop: 6, opacity: pb }}>{role}</div> : null}
        </div>
      </AbsoluteFill>
      {credit ? <div style={{ position: "absolute", left: 48, bottom: 34, fontFamily: FONT.label, fontSize: 18, color: "rgba(244,239,227,0.6)" }}>{credit}</div> : null}
    </Ink>
  );
};
