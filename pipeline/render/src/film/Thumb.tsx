import React from "react";
import { AbsoluteFill, Img } from "remotion";
import { COLOR, FONT } from "./tokens";
import { Print, src } from "./lib";

// Thumbnail, 1280x720. One real photo as a taped print, three words max, one accent word in the marker
// color, one red down-stroke. Rules from docs/03 and docs/12: readable at 160 px wide, no fake branding.
export type ThumbProps = { img: string; pos?: string; top: string; big: string; accent?: string; stamp?: string };

// Fraunces 900 caps run about 0.75 em per character; size each line to fit the 540 px text column.
const fit = (t: string, max: number) => Math.min(max, Math.floor(540 / (Math.max(1, t.length) * 0.75)));

export const Thumb: React.FC<ThumbProps> = ({ img, pos = "50% 40%", top, big, accent, stamp }) => (
  <AbsoluteFill style={{ background: COLOR.ink }}>
    <AbsoluteFill style={{ opacity: 0.35 }}>
      <Img src={src(img)} style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: pos, filter: "blur(14px) saturate(0.6)" }} />
    </AbsoluteFill>
    <div style={{ position: "absolute", left: 40, top: 70, transform: "rotate(-4deg)" }}>
      <Print img={img} w={620} h={470} rot={0} pos={pos} />
    </div>
    {stamp ? (
      <div style={{ position: "absolute", left: 250, top: 470, transform: "rotate(-12deg)", border: `8px solid ${COLOR.red}`, color: COLOR.red,
        fontFamily: FONT.mono, fontWeight: 800, fontSize: 64, padding: "4px 22px", background: "rgba(13,13,11,0.75)", letterSpacing: 4 }}>{stamp}</div>
    ) : null}
    <div style={{ position: "absolute", left: 700, right: 40, top: 110, display: "flex", flexDirection: "column", gap: 4 }}>
      <div style={{ fontFamily: FONT.display, fontWeight: 900, fontSize: fit(top, 150), lineHeight: 0.95, color: COLOR.marker }}>{top}</div>
      <div style={{ fontFamily: FONT.display, fontWeight: 900, fontStyle: "italic", fontSize: 62, lineHeight: 1, color: COLOR.text }}>{accent}</div>
      <div style={{ fontFamily: FONT.display, fontWeight: 900, fontSize: fit(big, 150), lineHeight: 0.95, color: COLOR.red }}>{big}</div>
    </div>
    <svg width="1280" height="720" style={{ position: "absolute", left: 0, top: 0 }}>
      <polyline points="700,600 820,560 900,620 1010,590 1180,690" fill="none" stroke={COLOR.red} strokeWidth="16" strokeLinejoin="miter" />
      <polygon points="1200,700 1150,700 1185,655" fill={COLOR.red} />
    </svg>
  </AbsoluteFill>
);
