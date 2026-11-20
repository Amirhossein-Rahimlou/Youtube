import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { COLOR, EASE, FONT, LOOK } from "../tokens";
import { clamp, Ink, Paper, useShake } from "../lib";

// Ledger table: rows are written in, then each gets a stamped verdict. Replaces "three boxes" layouts.
// rows: [{label, detail, stamp, tone: red|green|ink, at (frame for the stamp)}]
export const Ledger: React.FC<any> = ({ dur, title, rows }) => {
  const f = useCurrentFrame();
  const cam = interpolate(f, [0, dur], [1.0, 1.06], { ...clamp, easing: EASE.inOut });
  const lastStamp = Math.max(...rows.map((r: any) => r.at || 0));
  const sh = useShake(lastStamp, 8, 10);
  if (LOOK.ledger === "tally") {
    // Ink tally: one row at a time, an accent bar grows beside the label, the verdict lands as a mono value on the
    // right. No paper, no rubber stamps: the "list of three" reads differently from the "stamps" table.
    return (
      <Ink>
        <AbsoluteFill style={{ padding: "120px 170px", transform: `scale(${cam})` }}>
          <div style={{ fontFamily: FONT.mono, fontWeight: 800, fontSize: 34, letterSpacing: "0.18em", textTransform: "uppercase", color: COLOR.marker }}>{title}</div>
          <div style={{ marginTop: 40, display: "flex", flexDirection: "column", gap: 34 }}>
            {rows.map((r: any, i: number) => {
              const at = r.at ?? 20 + i * 30;
              const pr = interpolate(f, [i * 10, i * 10 + 14], [0, 1], { ...clamp, easing: EASE.out });
              const pv = interpolate(f, [at - 4, at + 6], [0, 1], { ...clamp, easing: EASE.out });
              const c = r.tone === "red" ? COLOR.red : r.tone === "green" ? COLOR.green : COLOR.marker;
              const dim = rows.length > 1 && i < rows.length - 1 && f > (rows[rows.length - 1].at ?? 20 + (rows.length - 1) * 30) ? 0.55 : 1;
              return (
                <div key={i} style={{ display: "flex", alignItems: "center", gap: 40, opacity: pr * dim }}>
                  <div style={{ width: 14, height: 150, background: c, transform: `scaleY(${pr})`, transformOrigin: "bottom" }} />
                  <div style={{ flex: 1, transform: `translateY(${(1 - pr) * 30}px)` }}>
                    <div style={{ fontFamily: FONT.display, fontWeight: 900, fontSize: 76, lineHeight: 1.05, color: COLOR.text }}>{r.label}</div>
                    {r.detail ? <div style={{ fontFamily: FONT.label, fontWeight: 500, fontSize: 32, color: COLOR.muted, marginTop: 6 }}>{r.detail}</div> : null}
                  </div>
                  <div style={{ fontFamily: FONT.mono, fontWeight: 800, fontSize: 64, color: c, opacity: pv, transform: `translateX(${(1 - pv) * 60}px)`, textTransform: "uppercase" }}>{r.stamp}</div>
                </div>
              );
            })}
          </div>
        </AbsoluteFill>
      </Ink>
    );
  }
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
