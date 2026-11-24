import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { COLOR, EASE, FONT, LOOK } from "../tokens";
import { clamp, fmt, Ink, Kicker, Paper, Tag, useP, useShake } from "../lib";

// One number, big. Counts up with a rolling odometer feel, lands with a hit (shake + impact SFX at frame `land`).
// tone: marker | red | green | text. bg: ink | paper. year: true prints the value with no thousands comma (2021, not 2,021).
export const Number: React.FC<any> = ({ dur = 120, value, prefix = "", suffix = "", decimals = 0, kicker, label, tone = "marker", bg = "ink", from = 0, land = 26, sub, strike, year = false }) => {
  const f = useCurrentFrame();
  const p = interpolate(f, [2, land], [0, 1], { ...clamp, easing: EASE.out });
  const v = from + (value - from) * p;
  const sh = useShake(land, 16, 12);
  const pop = interpolate(f, [land - 2, land + 3, land + 10], [1, 1.07, 1], clamp);
  const pk = useP(0, 14);
  const pl = useP(land - 4, land + 12);
  const color = { marker: COLOR.marker, red: COLOR.red, green: COLOR.green, text: bg === "paper" ? COLOR.textInk : COLOR.text }[tone as string] || COLOR.marker;
  const Bg = bg === "paper" ? Paper : Ink;
  const pStrike = useP(land + 14, land + 26);
  const push = interpolate(f, [0, dur], [1, 1.07], clamp);
  const rise = interpolate(f, [0, dur], [14, -14], clamp);
  const pSub = useP(land + 8, land + 20);
  if (LOOK.number === "tag") {
    // A price tag on a string swings in from the top and settles; the figure is printed on the tag. Reads as a
    // shop's price label, not a report page or an odometer (look variant added 2026-11-23 for video 004).
    const swing = interpolate(f, [0, 18, 30, 44, 60], [-28, 9, -4, 1.5, 0], clamp);
    const drop = interpolate(f, [0, 16], [-700, 0], { ...clamp, easing: EASE.out });
    return (
      <Bg>
        <AbsoluteFill style={{ alignItems: "center", transform: `translate(${sh.x}px, ${sh.y}px) scale(${push})` }}>
          <div style={{ position: "absolute", top: -40, left: "50%", width: 4, height: 250, background: bg === "paper" ? COLOR.textInk : COLOR.muted, transform: `translateY(${drop}px)` }} />
          <div style={{ position: "absolute", top: 200, transform: `translateY(${drop}px) rotate(${swing}deg)`, transformOrigin: "50% 0%" }}>
            <div style={{ position: "relative", background: color, color: COLOR.textInk, padding: "90px 110px 60px", clipPath: "polygon(50% 0, 100% 16%, 100% 100%, 0 100%, 0 16%)", minWidth: 760, textAlign: "center", boxShadow: "0 30px 60px rgba(0,0,0,0.45)" }}>
              <div style={{ position: "absolute", top: 34, left: "50%", width: 34, height: 34, marginLeft: -17, background: bg === "paper" ? COLOR.paper : COLOR.ink }} />
              {kicker ? <div style={{ fontFamily: FONT.mono, fontWeight: 800, fontSize: 30, letterSpacing: "0.14em", textTransform: "uppercase", opacity: pk, marginTop: 30 }}>{kicker}</div> : null}
              <div style={{ position: "relative", fontFamily: FONT.display, fontWeight: 900, fontSize: 230, lineHeight: 1, letterSpacing: "-0.02em", transform: `scale(${pop})`, fontVariantNumeric: "tabular-nums lining-nums", margin: "10px 0 0" }}>
                {v < 0 ? "-" : ""}{prefix}{(year ? String(Math.round(Math.abs(v))) : fmt(Math.abs(v), decimals))}{suffix}
                {strike ? <div style={{ position: "absolute", left: -20, right: -20, top: "52%", height: 20, background: COLOR.red, transform: `scaleX(${pStrike}) rotate(-4deg)`, transformOrigin: "left" }} /> : null}
              </div>
              {label ? <div style={{ fontFamily: FONT.label, fontWeight: 700, fontSize: 40, opacity: pl, maxWidth: 900, margin: "10px auto 0" }}>{label}</div> : null}
            </div>
          </div>
          {sub ? <div style={{ position: "absolute", bottom: 90 }}><Tag text={sub} p={pSub} dark={bg === "paper"} /></div> : null}
        </AbsoluteFill>
      </Bg>
    );
  }
  if (LOOK.number === "split") {
    // Left-aligned figure, a rule draws under it, the label sits under the rule: an annual-report page, not a
    // centered odometer.
    const pRule = useP(land - 2, land + 14, EASE.inOut);
    return (
      <Bg>
        <AbsoluteFill style={{ justifyContent: "center", padding: "0 170px", transform: `translate(${sh.x}px, ${sh.y}px) scale(${push})`, transformOrigin: "left center" }}>
          {kicker ? <div style={{ fontFamily: FONT.mono, fontWeight: 800, fontSize: 32, letterSpacing: "0.12em", textTransform: "uppercase", color: bg === "paper" ? COLOR.mutedInk : COLOR.muted, opacity: pk }}>{kicker}</div> : null}
          <div style={{ position: "relative", fontFamily: FONT.display, fontWeight: 900, fontSize: 280, lineHeight: 1, letterSpacing: "-0.03em", color, transform: `scale(${pop})`, transformOrigin: "left center", fontVariantNumeric: "tabular-nums lining-nums", margin: "6px 0 18px" }}>
            {v < 0 ? "-" : ""}{prefix}{(year ? String(Math.round(Math.abs(v))) : fmt(Math.abs(v), decimals))}{suffix}
            {strike ? <div style={{ position: "absolute", left: -20, right: -20, top: "52%", height: 22, background: COLOR.red, transform: `scaleX(${pStrike}) rotate(-4deg)`, transformOrigin: "left" }} /> : null}
          </div>
          <div style={{ height: 8, width: 900, background: color, transform: `scaleX(${pRule})`, transformOrigin: "left" }} />
          {label ? <div style={{ fontFamily: FONT.label, fontWeight: 700, fontSize: 46, color: bg === "paper" ? COLOR.textInk : COLOR.text, opacity: pl, marginTop: 24, maxWidth: 1300 }}>{label}</div> : null}
          {sub ? <div style={{ marginTop: 30 }}><Tag text={sub} p={pSub} dark={bg === "paper"} /></div> : null}
        </AbsoluteFill>
      </Bg>
    );
  }
  return (
    <Bg>
      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", transform: `translate(${sh.x}px, ${sh.y + rise}px) scale(${push})` }}>
        {kicker ? <Kicker text={kicker} p={pk} color={bg === "paper" ? COLOR.red : COLOR.marker} /> : null}
        <div style={{ position: "relative", fontFamily: FONT.display, fontWeight: 900, fontSize: 300, lineHeight: 1, letterSpacing: "-0.02em", color, transform: `scale(${pop})`, fontVariantNumeric: "tabular-nums lining-nums", margin: "18px 0 10px" }}>
          {v < 0 ? "-" : ""}{prefix}{(year ? String(Math.round(Math.abs(v))) : fmt(Math.abs(v), decimals))}{suffix}
          {strike ? <div style={{ position: "absolute", left: -20, right: -20, top: "52%", height: 22, background: COLOR.red, transform: `scaleX(${pStrike}) rotate(-4deg)`, transformOrigin: "left" }} /> : null}
        </div>
        {label ? <div style={{ fontFamily: FONT.label, fontWeight: 700, fontSize: 44, color: bg === "paper" ? COLOR.mutedInk : COLOR.muted, opacity: pl, transform: `translateY(${(1 - pl) * 16}px)`, maxWidth: 1400, textAlign: "center" }}>{label}</div> : null}
        {sub ? <div style={{ marginTop: 34 }}><Tag text={sub} p={pSub} dark={bg === "paper"} /></div> : null}
      </AbsoluteFill>
    </Bg>
  );
};
