import React from "react";
import { AbsoluteFill, Img, staticFile } from "remotion";
import { ACCENT_STYLE, COLOR, FONT, THUMB } from "./tokens";
import { src } from "./lib";

// Thumbnail, 1280x720 (docs/13-thumbnail-standard.md). One focal subject (or two for "versus"), 2-4 words in heavy
// caps with a thick ink stroke, a saturated background that is not YouTube's red/white/black, and nothing in the
// bottom-right corner where the duration badge sits. pipeline/review/thumb_gate.py checks the rendered PNG.

type Tone = "marker" | "text" | "red" | "green";
export type Word = { t: string; c?: Tone };
export type Hero = {
  img: string;
  kind?: "logo" | "photo";
  crack?: boolean; // shattered logo: failure
  dim?: boolean; // faded, desaturated: the loser
  glow?: "good" | "bad";
  pos?: string; // object-position for photos
  scale?: number; // 1 = default box
};
export type ThumbProps = {
  layout?: "hero" | "versus";
  bg?: keyof Pick<typeof THUMB, "teal" | "navy" | "orange" | "purple">;
  photo?: string; // optional backdrop photo, darkened and tinted
  hero: Hero;
  rival?: Hero;
  lines: Word[];
  arrow?: "down" | "up";
};

const TONE: Record<Tone, string> = { marker: COLOR.marker, text: COLOR.text, red: THUMB.arrow, green: THUMB.up };

// Inter Tight 900 caps average about 0.72 em per character with the stroke.
const fit = (t: string, width: number, max: number) => Math.min(max, Math.floor(width / (Math.max(1, t.length) * 0.72)));

const Crack: React.FC<{ img: string }> = ({ img }) => {
  const mask = `url(${src(img)})`;
  const lines = [
    "300,300 250,180 270,90 220,0",
    "300,300 390,230 470,240 600,170",
    "300,300 360,380 350,470 420,600",
    "300,300 210,350 120,330 0,400",
    "300,300 280,420 200,520 170,600",
    "390,230 420,120",
    "210,350 180,450",
  ];
  return (
    <div style={{ position: "absolute", inset: 0, WebkitMaskImage: mask, WebkitMaskSize: "contain", WebkitMaskRepeat: "no-repeat",
      WebkitMaskPosition: "center" }}>
      <svg viewBox="0 0 600 600" preserveAspectRatio="none" style={{ width: "100%", height: "100%" }}>
        {lines.map((p, i) => <polyline key={`a${i}`} points={p} fill="none" stroke={THUMB.crack} strokeWidth={i < 5 ? 16 : 9} strokeLinejoin="miter" />)}
        {lines.map((p, i) => <polyline key={`b${i}`} points={p} fill="none" stroke={THUMB.crackEdge} strokeWidth={3} transform="translate(5,4)" />)}
      </svg>
    </div>
  );
};

const HeroArt: React.FC<{ h: Hero; box: { x: number; y: number; w: number; h: number } }> = ({ h, box }) => {
  const s = h.scale ?? 1;
  const w = box.w * s, hh = box.h * s;
  const left = box.x + (box.w - w) / 2, top = box.y + (box.h - hh) / 2;
  const glow = h.glow === "good" ? THUMB.glowGood : h.glow === "bad" ? THUMB.glowBad : "rgba(0,0,0,0)";
  const filter = [
    h.dim ? "grayscale(0.85) brightness(0.75)" : "saturate(1.15)",
    `drop-shadow(0 0 38px ${glow})`,
    "drop-shadow(0 22px 28px rgba(0,0,0,0.6))",
  ].join(" ");
  if (h.kind === "photo") {
    return (
      <div style={{ position: "absolute", left, top, width: w, height: hh, transform: "rotate(-2deg)", background: COLOR.print, padding: 14,
        boxShadow: "0 26px 50px rgba(0,0,0,0.6)", filter: h.dim ? "grayscale(0.85)" : undefined }}>
        <Img src={src(h.img)} style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: h.pos ?? "50% 40%" }} />
      </div>
    );
  }
  return (
    <div style={{ position: "absolute", left, top, width: w, height: hh, filter }}>
      <Img src={src(h.img)} style={{ width: "100%", height: "100%", objectFit: "contain" }} />
      {h.crack ? <Crack img={h.img} /> : null}
    </div>
  );
};

const Line: React.FC<{ w: Word; width: number; max: number; align: "left" | "center" }> = ({ w, width, max, align }) => (
  <div style={{ fontFamily: FONT.thumb, fontWeight: 900, fontSize: fit(w.t, width, max), lineHeight: 0.92, letterSpacing: -2,
    textTransform: "uppercase", color: TONE[w.c ?? "text"], WebkitTextStroke: `16px ${THUMB.stroke}`, paintOrder: "stroke fill",
    textShadow: "0 10px 0 rgba(0,0,0,0.45)", textAlign: align, whiteSpace: "nowrap" }}>{w.t}</div>
);

const Arrow: React.FC<{ dir: "down" | "up" }> = ({ dir }) => {
  // A fat zig-zag trend line across the lower half of the hero (the logo wordmark stays readable), ending in an
  // arrowhead; stays left of the text column (x < 650).
  const pts = dir === "down" ? [[40, 420], [210, 520], [290, 455], [520, 640]] : [[40, 640], [210, 540], [290, 605], [520, 420]];
  const [ax, ay] = pts[3], [bx, by] = pts[2];
  const a = Math.atan2(ay - by, ax - bx), L = 110, Wd = 70;
  const head = [[ax + Math.cos(a) * 40, ay + Math.sin(a) * 40], [ax - Math.cos(a) * L + Math.sin(a) * Wd, ay - Math.sin(a) * L - Math.cos(a) * Wd],
    [ax - Math.cos(a) * L - Math.sin(a) * Wd, ay - Math.sin(a) * L + Math.cos(a) * Wd]];
  const line = pts.map((p) => p.join(",")).join(" ");
  const color = dir === "down" ? THUMB.arrow : THUMB.up;
  return (
    <svg width="1280" height="720" style={{ position: "absolute", left: 0, top: 0 }}>
      <polyline points={line} fill="none" stroke={THUMB.stroke} strokeWidth={62} strokeLinejoin="miter" />
      <polygon points={head.map((p) => p.join(",")).join(" ")} fill={THUMB.stroke} stroke={THUMB.stroke} strokeWidth={22} strokeLinejoin="round" />
      <polyline points={line} fill="none" stroke={color} strokeWidth={40} strokeLinejoin="miter" />
      <polygon points={head.map((p) => p.join(",")).join(" ")} fill={color} />
    </svg>
  );
};

export const Thumb: React.FC<ThumbProps> = ({ layout = "hero", bg = "teal", photo, hero, rival, lines, arrow }) => {
  const [c0, c1] = THUMB[bg];
  return (
    <AbsoluteFill style={{ background: `radial-gradient(circle at 32% 45%, ${c0} 0%, ${c1} 75%)` }}>
      {photo ? (
        <AbsoluteFill style={{ opacity: 0.45, mixBlendMode: "luminosity" }}>
          <Img src={src(photo)} style={{ width: "100%", height: "100%", objectFit: "cover", filter: "blur(3px) contrast(1.1)" }} />
        </AbsoluteFill>
      ) : null}
      <AbsoluteFill style={{ backgroundImage: `url(${staticFile("tex/grain2.png")})`, opacity: 0.18, mixBlendMode: "overlay" }} />
      <AbsoluteFill style={{ background: "radial-gradient(circle at 50% 50%, rgba(0,0,0,0) 55%, rgba(0,0,0,0.55) 100%)" }} />
      {layout === "versus" && rival ? (
        <>
          <HeroArt h={hero} box={{ x: 40, y: 230, w: 500, h: 400 }} />
          <HeroArt h={rival} box={{ x: 700, y: 210, w: 420, h: 360 }} />
          <div style={{ position: "absolute", left: 545, top: 360, fontFamily: FONT.thumb, fontWeight: 900, fontStyle: ACCENT_STYLE, fontSize: 110,
            color: COLOR.marker, WebkitTextStroke: `12px ${THUMB.stroke}`, paintOrder: "stroke fill" }}>VS</div>
          <div style={{ position: "absolute", left: 40, right: 40, top: 26, display: "flex", flexDirection: "column", alignItems: "center" }}>
            {lines.slice(0, 1).map((w, i) => <Line key={i} w={w} width={1180} max={190} align="center" />)}
          </div>
        </>
      ) : (
        <>
          <HeroArt h={hero} box={{ x: 30, y: 70, w: 620, h: 580 }} />
          {arrow ? <Arrow dir={arrow} /> : null}
          <div style={{ position: "absolute", left: 660, width: 560, top: 60, display: "flex", flexDirection: "column", gap: 6 }}>
            {lines.slice(0, 3).map((w, i) => <Line key={i} w={w} width={560} max={lines.length >= 3 ? 165 : 215} align="left" />)}
          </div>
        </>
      )}
    </AbsoluteFill>
  );
};
