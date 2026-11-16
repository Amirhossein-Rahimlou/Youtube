import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { COLOR, EASE, FONT } from "../tokens";
import { clamp, Paper, useShake } from "../lib";

// Ledger table: rows are written in, then each gets a stamped verdict. Replaces "three boxes" layouts.
// rows: [{label, detail, stamp, tone: red|green|ink, at (frame for the stamp)}]
export const Ledger: React.FC<any> = ({ dur, title, rows }) => {
  const f = useCurrentFrame();
  const cam = interpolate(f, [0, dur], [1.0, 1.06], { ...clamp, easing: EASE.inOut });
  const lastStamp = Math.max(...rows.map((r: any) => r.at || 0));
  const sh = useShake(lastStamp, 8, 10);
  return (
    <Paper>
      <AbsoluteFill style={{ padding: "110px 160px", transform: `scale(${cam}) translate(${sh.x}px, ${sh.y}px)` }}>
        <div style={{ fontFamily: FONT.display, fontWeight: 900, fontSize: 84, color: COLOR.textInk, borderBottom: `5px double ${COLOR.textInk}`, paddingBottom: 18 }}>{title}</div>
        {rows.map((r: any, i: number) => {
          const at = r.at ?? 20 + i * 30;
          const pr = interpolate(f, [i * 8, i * 8 + 12], [0, 1], { ...clamp, easing: EASE.out });
          const ps = interpolate(f, [at - 3, at], [0, 1], { ...clamp, easing: EASE.out });
          const c = r.tone === "red" ? COLOR.red : r.tone === "green" ? COLOR.green : COLOR.textInk;
          return (
            <div key={i} style={{ display: "flex", alignItems: "center", borderBottom: `2px solid ${COLOR.rule}`, height: 190, opacity: pr, transform: `translateX(${(1 - pr) * -40}px)` }}>
              <div style={{ width: 90, fontFamily: FONT.mono, fontWeight: 800, fontSize: 40, color: COLOR.mutedInk }}>{String(i + 1).padStart(2, "0")}</div>
              <div style={{ flex: 1 }}>
                <div style={{ fontFamily: FONT.display, fontWeight: 900, fontSize: 72, color: COLOR.textInk }}>{r.label}</div>
                {r.detail ? <div style={{ fontFamily: FONT.label, fontWeight: 500, fontSize: 32, color: COLOR.mutedInk, marginTop: 4 }}>{r.detail}</div> : null}
              </div>
              {f >= at - 3 ? (
                <div style={{ transform: `rotate(-6deg) scale(${1.9 - 0.9 * ps})`, opacity: ps, border: `7px solid ${c}`, color: c, fontFamily: FONT.label, fontWeight: 800, fontSize: 50, letterSpacing: "0.05em", padding: "6px 26px", textTransform: "uppercase", mixBlendMode: "multiply" }}>{r.stamp}</div>
              ) : null}
            </div>
          );
        })}
      </AbsoluteFill>
    </Paper>
  );
};
