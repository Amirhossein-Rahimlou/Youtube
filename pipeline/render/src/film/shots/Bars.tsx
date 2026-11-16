import React from "react";
import { AbsoluteFill, Img, interpolate, useCurrentFrame } from "remotion";
import { COLOR, EASE, FONT } from "../tokens";
import { clamp, fmt, Ink, Paper, src, useP, useShake } from "../lib";

// Horizontal bars, hard edges, values ticking up. items: [{label, value, display?, tone, logo?, note?}]
// mode "shrink": one bar animates from `from` to `value` (e.g. debt cut), chunks fall off.
export const Bars: React.FC<any> = ({ dur, title, items, bg = "paper", prefix = "", suffix = "", decimals = 1, source, max }) => {
  const f = useCurrentFrame();
  const top = max || Math.max(...items.map((i: any) => Math.max(i.value, i.from || 0)));
  // Leave room right of the longest bar for its value label (mono 64 px is about 39 px per character).
  const longest = Math.max(...items.map((i: any) => String(i.display ?? `${prefix}${fmt(Math.max(i.value, i.from || 0), decimals)}${suffix}`).length));
  const BAR = Math.min(1000, 1560 - 330 - 22 - longest * 39);
  const ink = bg === "paper" ? COLOR.textInk : COLOR.text;
  const mut = bg === "paper" ? COLOR.mutedInk : COLOR.muted;
  const Bg = bg === "paper" ? Paper : Ink;
  const pt = useP(0, 14);
  const cam = interpolate(f, [0, dur], [1.0, 1.05], { ...clamp, easing: EASE.inOut });
  const lastLand = 18 + (items.length - 1) * 14 + 24;
  const sh = useShake(lastLand, 6, 8);
  const rowH = Math.min(220, 620 / items.length);
  return (
    <Bg>
      <AbsoluteFill style={{ padding: "100px 150px", transform: `scale(${cam}) translate(${sh.x}px, ${sh.y}px)` }}>
        <div style={{ fontFamily: FONT.display, fontWeight: 900, fontSize: 72, color: ink, opacity: pt }}>{title}</div>
        {source ? <div style={{ fontFamily: FONT.label, fontWeight: 500, fontSize: 22, color: mut, marginTop: 6, opacity: pt }}>Source: {source}</div> : null}
        <div style={{ flex: 1, display: "flex", flexDirection: "column", justifyContent: "center", gap: 34 }}>
          {items.map((it: any, i: number) => {
            const s = 18 + i * 14;
            const g = interpolate(f, [s, s + 24], [0, 1], { ...clamp, easing: EASE.out });
            const shrink = it.from != null ? interpolate(f, [s + 30, s + 70], [0, 1], { ...clamp, easing: EASE.inOut }) : 0;
            const val = it.from != null ? it.from + (it.value - it.from) * shrink : it.value * g;
            const wFull = ((it.from ?? it.value) / top) * BAR;
            const w = (val / top) * BAR * (it.from != null ? g : 1);
            const c = it.tone === "red" ? COLOR.red : it.tone === "marker" ? COLOR.marker : it.tone === "green" ? COLOR.green : ink;
            return (
              <div key={i} style={{ display: "flex", alignItems: "center", height: rowH, gap: 30 }}>
                <div style={{ width: 300, display: "flex", alignItems: "center", gap: 18 }}>
                  {it.logo ? <Img src={src(it.logo)} style={{ height: 70, maxWidth: 140, objectFit: "contain" }} /> : null}
                  <div style={{ fontFamily: FONT.label, fontWeight: 800, fontSize: 34, color: ink, lineHeight: 1.1 }}>{it.label}</div>
                </div>
                <div style={{ position: "relative", height: rowH * 0.62, width: 1000 }}>
                  {it.from != null ? <div style={{ position: "absolute", height: "100%", width: wFull * g, border: `3px dashed ${mut}`, opacity: shrink }} /> : null}
                  <div style={{ position: "absolute", height: "100%", width: w, background: c, boxShadow: bg === "paper" ? "6px 6px 0 rgba(0,0,0,0.18)" : "none" }} />
                  <div style={{ position: "absolute", left: Math.max(w, it.from != null ? 0 : w) + 22, top: "50%", transform: "translateY(-50%)", fontFamily: FONT.mono, fontWeight: 800, fontSize: 64, color: c === ink ? ink : c, opacity: g, whiteSpace: "nowrap" }}>
                    {it.display && g >= 1 && (it.from == null || shrink >= 1) ? it.display : `${prefix}${fmt(val, decimals)}${suffix}`}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </AbsoluteFill>
    </Bg>
  );
};
