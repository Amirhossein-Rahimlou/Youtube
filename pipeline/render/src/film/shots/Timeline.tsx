import React from "react";
import { AbsoluteFill, Img, interpolate, useCurrentFrame } from "remotion";
import { COLOR, EASE, FONT } from "../tokens";
import { clamp, Paper, src } from "../lib";

// Timeline the camera travels along. events: [{year, label, img?}]. Each event lands with a tick SFX.
export const Timeline: React.FC<any> = ({ dur, title, events, every }) => {
  const f = useCurrentFrame();
  const gap = 760;
  const step = every || Math.max(18, Math.floor((dur - 20) / events.length));
  const pos = interpolate(f, events.map((_: any, i: number) => 10 + i * step), events.map((_: any, i: number) => i), { ...clamp, easing: EASE.inOut });
  // Few events: hold the whole line centred. Many: the camera walks from event to event.
  const span = (events.length - 1) * gap;
  const camX = span + 520 <= 1700 ? 960 - 300 - span / 2 : 960 - 300 - pos * gap;
  return (
    <Paper>
      <div style={{ position: "absolute", left: 150, top: 90, fontFamily: FONT.display, fontWeight: 900, fontSize: 64, color: COLOR.textInk }}>{title}</div>
      <div style={{ position: "absolute", left: camX, top: 0, height: 1080, width: events.length * gap + 600 }}>
        <div style={{ position: "absolute", top: 640, left: 0, right: 0, height: 6, background: COLOR.textInk }} />
        {events.map((e: any, i: number) => {
          const on = interpolate(f, [4 + i * step, 16 + i * step], [0, 1], { ...clamp, easing: EASE.snap });
          return (
            <div key={i} style={{ position: "absolute", left: 300 + i * gap - 260, width: 520, top: 230, display: "flex", flexDirection: "column", alignItems: "center", opacity: 0.25 + 0.75 * on }}>
              {e.img ? <div style={{ width: 380, height: 240, padding: 10, background: COLOR.print, transform: `rotate(${i % 2 ? 2 : -2}deg) translateY(${(1 - on) * 40}px)`, boxShadow: "0 16px 30px rgba(0,0,0,0.35)" }}><Img src={src(e.img)} style={{ width: "100%", height: "100%", objectFit: e.fit || "cover" }} /></div> : <div style={{ height: 250 }} />}
              <div style={{ width: 34, height: 34, background: COLOR.red, transform: `rotate(45deg) scale(${on})`, marginTop: e.img ? 140 - 36 : 140 + 54, marginBottom: 40 }} />
              <div style={{ fontFamily: FONT.mono, fontWeight: 800, fontSize: 76, color: COLOR.red }}>{e.year}</div>
              <div style={{ fontFamily: FONT.display, fontWeight: 700, fontSize: 40, color: COLOR.textInk, textAlign: "center", lineHeight: 1.15, marginTop: 8 }}>{e.label}</div>
            </div>
          );
        })}
      </div>
    </Paper>
  );
};
