import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { ACCENT_STYLE, COLOR, EASE, FONT } from "../tokens";
import { clamp, Marker, Paper, useP } from "../lib";

// A real headline or fact, set as a newspaper clipping in our type (never a fake masthead or logo).
// `source` names the real outlet and date (shown as the clipping's dateline). `mark` = substring to highlight.
export const Headline: React.FC<any> = ({ dur, source, date, text, mark, deck, rot = -1.5 }) => {
  const f = useCurrentFrame();
  const enter = useP(0, 16);
  const cam = interpolate(f, [0, dur], [1.0, 1.12], { ...clamp, easing: EASE.inOut });
  const mp = useP(18, 32);
  const parts = mark && text.includes(mark) ? text.split(mark) : [text];
  return (
    <AbsoluteFill style={{ background: COLOR.ink2 }}>
      <AbsoluteFill style={{ transform: `scale(${cam})`, justifyContent: "center", alignItems: "center" }}>
        <div style={{ width: 1460, transform: `rotate(${rot}deg) translateY(${(1 - enter) * 500}px)`, boxShadow: "0 40px 80px rgba(0,0,0,0.6)", position: "relative" }}>
          <Paper>
            <AbsoluteFill />
          </Paper>
          <div style={{ position: "relative", padding: "56px 80px 64px", clipPath: "polygon(0 1%, 4% 0, 12% 1.2%, 25% 0.2%, 40% 1%, 58% 0, 73% 1.1%, 88% 0.1%, 100% 1%, 99.4% 30%, 100% 62%, 99.2% 100%, 80% 98.8%, 61% 100%, 42% 99%, 24% 100%, 9% 98.9%, 0 100%, 0.8% 66%, 0 33%)" }}>
            <div style={{ display: "flex", justifyContent: "space-between", borderBottom: `3px solid ${COLOR.textInk}`, paddingBottom: 14, fontFamily: FONT.label, fontWeight: 800, fontSize: 26, letterSpacing: "0.18em", textTransform: "uppercase", color: COLOR.textInk }}>
              <span>{source}</span><span>{date}</span>
            </div>
            <div style={{ fontFamily: FONT.display, fontWeight: 900, fontSize: 104, lineHeight: 1.02, letterSpacing: "-0.01em", color: COLOR.textInk, marginTop: 30 }}>
              {parts.length === 2 ? (<>{parts[0]}<Marker p={mp}>{mark}</Marker>{parts[1]}</>) : text}
            </div>
            {deck ? <div style={{ fontFamily: FONT.display, fontStyle: ACCENT_STYLE, fontWeight: 700, fontSize: 40, lineHeight: 1.25, color: COLOR.mutedInk, marginTop: 26, borderTop: `1px solid ${COLOR.rule}`, paddingTop: 20 }}>{deck}</div> : null}
          </div>
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
