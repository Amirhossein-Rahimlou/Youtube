import React from "react";
import { AbsoluteFill, Img, interpolate, useCurrentFrame } from "remotion";
import { ACCENT_STYLE, COLOR, EASE, FONT } from "../tokens";
import { clamp, Credit, Ink, Paper, src, useP, useShake } from "../lib";

// Logo reveal (nominative use: names the company we talk about, never implies endorsement).
// With `right`, becomes a versus split: left logo/label vs right logo/label, a diagonal cut slams in.
export const Logo: React.FC<any> = ({ dur, logo, label, sub, right, bg = "paper", credit, invert }) => {
  const f = useCurrentFrame();
  const p = useP(0, 16, EASE.snap);
  const ps = useP(10, 24);
  const cam = interpolate(f, [0, dur], [1, 1.06], { ...clamp, easing: EASE.inOut });
  const Bg = bg === "paper" ? Paper : Ink;
  const ink = bg === "paper" ? COLOR.textInk : COLOR.text;
  if (right) {
    const pr = useP(8, 22, EASE.snap);
    const sh = useShake(10, 14, 10);
    const cut = useP(6, 14);
    const side = (l: any, pp: number, dir: number) => (
      <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", transform: `translateX(${(1 - pp) * 300 * dir}px)`, opacity: pp }}>
        {l.logo ? (l.dark && !l.invert ? (
          // Dark-side logos sit on a paper card, so dark brand marks never vanish into the ink.
          <div style={{ background: COLOR.print, padding: "26px 34px", transform: "rotate(2deg)", boxShadow: "0 18px 36px rgba(0,0,0,0.5)" }}>
            <Img src={src(l.logo)} style={{ height: 190, maxWidth: 560, objectFit: "contain", display: "block" }} />
          </div>
        ) : <Img src={src(l.logo)} style={{ height: 230, maxWidth: 640, objectFit: "contain", filter: l.invert ? "invert(1)" : "none" }} />) : null}
        <div style={{ fontFamily: FONT.display, fontWeight: 900, fontSize: 70, color: l.dark ? COLOR.text : COLOR.textInk, marginTop: 34 }}>{l.label}</div>
        {l.sub ? <div style={{ fontFamily: FONT.mono, fontWeight: 800, fontSize: 58, color: l.tone === "red" ? COLOR.red : l.dark ? COLOR.marker : COLOR.red, marginTop: 10 }}>{l.sub}</div> : null}
      </div>
    );
    return (
      <AbsoluteFill style={{ transform: `translate(${sh.x}px, ${sh.y}px)` }}>
        <Paper />
        <AbsoluteFill style={{ background: COLOR.ink, clipPath: `polygon(${100 - 46 * cut}% 0, 100% 0, 100% 100%, ${100 - 54 * cut}% 100%)` }} />
        <AbsoluteFill style={{ flexDirection: "row", transform: `scale(${cam})` }}>
          {side({ logo, label, sub, invert }, p, -1)}
          {side({ ...right, dark: true }, pr, 1)}
        </AbsoluteFill>
        <div style={{ position: "absolute", left: "50%", top: "50%", transform: `translate(-50%,-50%) scale(${0.5 + 0.5 * cut})`, opacity: cut, fontFamily: FONT.display, fontStyle: ACCENT_STYLE, fontWeight: 900, fontSize: 110, color: COLOR.marker, textShadow: "0 6px 24px rgba(0,0,0,0.6)" }}>vs</div>
        <Credit text={credit} dark={false} />
      </AbsoluteFill>
    );
  }
  return (
    <Bg>
      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", transform: `scale(${cam})` }}>
        <div style={{ transform: `scale(${0.85 + 0.15 * p})`, opacity: p }}>
          <Img src={src(logo)} style={{ height: 300, maxWidth: 1100, objectFit: "contain", filter: invert ? "invert(1)" : "none" }} />
        </div>
        {label ? <div style={{ fontFamily: FONT.display, fontWeight: 900, fontSize: 80, color: ink, marginTop: 50, opacity: ps }}>{label}</div> : null}
        {sub ? <div style={{ fontFamily: FONT.label, fontWeight: 700, fontSize: 36, letterSpacing: "0.12em", textTransform: "uppercase", color: bg === "paper" ? COLOR.mutedInk : COLOR.muted, marginTop: 16, opacity: ps }}>{sub}</div> : null}
      </AbsoluteFill>
      <Credit text={credit} dark={bg === "paper"} />
    </Bg>
  );
};
