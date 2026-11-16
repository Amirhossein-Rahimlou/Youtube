import React from "react";
import { AbsoluteFill, Img, interpolate, random, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { COLOR, EASE, FONT } from "./tokens";

export const clamp = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };
export const src = (p: string) => (p.startsWith("http") ? p : staticFile(p));

/** 0..1 progress between two frames with the house ease. */
export const useP = (from: number, to: number, ease = EASE.out) => {
  const f = useCurrentFrame();
  return interpolate(f, [from, to], [0, 1], { ...clamp, easing: ease });
};

/** Camera shake that decays after a hit at frame `at`. */
export const useShake = (at: number, strength = 14, len = 12) => {
  const f = useCurrentFrame();
  const k = f - at;
  if (k < 0 || k > len) return { x: 0, y: 0 };
  const d = 1 - k / len;
  return { x: (random(`sx${k}${at}`) - 0.5) * 2 * strength * d, y: (random(`sy${k}${at}`) - 0.5) * 2 * strength * d };
};

/** Newsprint background with fibres and a soft light falloff (no flat fills). */
export const Paper: React.FC<{ tone?: "paper" | "paper2"; children?: React.ReactNode }> = ({ tone = "paper", children }) => (
  <AbsoluteFill style={{ background: COLOR[tone] }}>
    <AbsoluteFill style={{ backgroundImage: `url(${staticFile("tex/paper.jpg")})`, backgroundSize: "cover", mixBlendMode: "multiply", opacity: 0.9 }} />
    <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 40%, rgba(255,255,255,0.25) 0%, rgba(0,0,0,0) 45%, rgba(60,40,10,0.28) 100%)" }} />
    {children}
  </AbsoluteFill>
);

/** Dark stage with a faint warm haze, for numbers and statements. */
export const Ink: React.FC<{ children?: React.ReactNode; glow?: string }> = ({ children, glow = "rgba(255,212,59,0.07)" }) => (
  <AbsoluteFill style={{ background: COLOR.ink }}>
    <AbsoluteFill style={{ background: `radial-gradient(ellipse at 50% 55%, ${glow} 0%, rgba(0,0,0,0) 60%)` }} />
    {children}
  </AbsoluteFill>
);

/** Signature highlighter swipe behind text. p = 0..1 */
export const Marker: React.FC<{ p: number; color?: string; children: React.ReactNode }> = ({ p, color = COLOR.marker, children }) => (
  <span style={{ position: "relative", display: "inline-block", whiteSpace: "nowrap" }}>
    <span style={{
      position: "absolute", left: "-0.08em", right: "-0.08em", top: "0.12em", bottom: "0.02em", background: color,
      transform: `scaleX(${p}) skewX(-8deg)`, transformOrigin: "left center", zIndex: 0, opacity: 0.92,
    }} />
    <span style={{ position: "relative", zIndex: 1 }}>{children}</span>
  </span>
);

/** Price-tag label: the brand's lower-third and source tag. */
export const Tag: React.FC<{ text: string; p?: number; dark?: boolean; size?: number; style?: React.CSSProperties }> = ({ text, p = 1, dark, size = 26, style }) => (
  <div style={{ display: "inline-flex", alignItems: "center", transform: `translateX(${(1 - p) * -40}px)`, opacity: p, ...style }}>
    <div style={{ width: 0, height: 0, borderTop: `${size * 0.95}px solid transparent`, borderBottom: `${size * 0.95}px solid transparent`, borderRight: `${size * 0.8}px solid ${dark ? COLOR.ink : COLOR.marker}` }} />
    <div style={{
      background: dark ? COLOR.ink : COLOR.marker, color: dark ? COLOR.marker : COLOR.ink, fontFamily: FONT.label, fontWeight: 800,
      fontSize: size, letterSpacing: "0.08em", textTransform: "uppercase", padding: `${size * 0.42}px ${size * 0.8}px ${size * 0.42}px ${size * 0.3}px`,
      lineHeight: 1.05, position: "relative",
    }}>
      <span style={{ display: "inline-block", width: size * 0.36, height: size * 0.36, borderRadius: "50%", background: dark ? COLOR.marker : COLOR.ink, marginRight: size * 0.45, verticalAlign: "middle", opacity: 0.85 }} />
      {text}
    </div>
  </div>
);

/** Small source credit in the corner of any shot that shows a third-party asset. */
export const Credit: React.FC<{ text?: string; dark?: boolean }> = ({ text, dark }) =>
  text ? (
    <div style={{ position: "absolute", left: 48, bottom: 34, fontFamily: FONT.label, fontWeight: 500, fontSize: 18, letterSpacing: "0.04em", color: dark ? COLOR.mutedInk : "rgba(244,239,227,0.62)", textShadow: dark ? "none" : "0 1px 3px rgba(0,0,0,0.8)" }}>
      {text}
    </div>
  ) : null;

/** Kicker: small uppercase label above a headline. */
export const Kicker: React.FC<{ text: string; p: number; color?: string }> = ({ text, p, color = COLOR.marker }) => (
  <div style={{ fontFamily: FONT.label, fontWeight: 800, fontSize: 30, letterSpacing: "0.22em", textTransform: "uppercase", color, opacity: p, transform: `translateY(${(1 - p) * 16}px)` }}>
    {text}
  </div>
);

/** Photo print: white border, tape, hard shadow. Used for real photos of real subjects. */
export const Print: React.FC<{ img: string; w: number; h: number; rot?: number; tape?: boolean; fit?: "cover" | "contain"; pos?: string; bg?: string }> = ({ img, w, h, rot = -2, tape = true, fit = "cover", pos = "50% 50%", bg = COLOR.print }) => (
  <div style={{ position: "relative", width: w, height: h, padding: 16, background: bg, transform: `rotate(${rot}deg)`, boxShadow: "0 30px 60px rgba(0,0,0,0.55), 0 6px 14px rgba(0,0,0,0.4)" }}>
    <Img src={src(img)} style={{ width: "100%", height: "100%", objectFit: fit, objectPosition: pos, display: "block" }} />
    {tape ? <div style={{ position: "absolute", top: -22, left: "50%", width: 190, height: 46, marginLeft: -95, background: "rgba(236,226,196,0.82)", transform: "rotate(3deg)", boxShadow: "0 2px 4px rgba(0,0,0,0.2)" }} /> : null}
  </div>
);

export const fmt = (v: number, d = 0) => v.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });

export const useFps = () => useVideoConfig().fps;
