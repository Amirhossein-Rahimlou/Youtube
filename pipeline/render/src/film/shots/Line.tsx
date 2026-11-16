import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { COLOR, EASE, FONT } from "../tokens";
import { clamp, Ink, Paper, Tag, useP } from "../lib";

// Editorial line chart. The camera rides the line head; a tag carries the current value.
// points: [{x: "2018", y: 80, label?: "80%"}]. annotate: [{i, text}] callouts that pop when the line passes.
export const Line: React.FC<any> = ({ dur, title, unit = "", points, tone = "red", bg = "paper", min, max, annotate = [], source }) => {
  const f = useCurrentFrame();
  const Wd = 1500, Ht = 600;
  const ys = points.map((p: any) => p.y);
  const lo = min ?? Math.min(0, ...ys);
  const hi = max ?? Math.max(...ys) * 1.1;
  const xy = points.map((p: any, i: number) => [(i / (points.length - 1)) * Wd, Ht - ((p.y - lo) / (hi - lo)) * Ht]);
  const draw = Math.min(dur - 15, 70);
  const prog = interpolate(f, [8, draw], [0, 1], { ...clamp, easing: EASE.inOut });
  const seg = prog * (xy.length - 1);
  const k = Math.min(xy.length - 2, Math.floor(seg));
  const r = seg - k;
  const head = [xy[k][0] + (xy[k + 1][0] - xy[k][0]) * r, xy[k][1] + (xy[k + 1][1] - xy[k][1]) * r];
  const yAt = points[k].y + (points[k + 1].y - points[k].y) * r;
  const path = [...xy.slice(0, k + 1), head].map(([x, y]: number[], i: number) => `${i ? "L" : "M"}${x.toFixed(1)},${y.toFixed(1)}`).join(" ");
  const area = `${path} L${head[0]},${Ht} L0,${Ht} Z`;
  const c = tone === "red" ? COLOR.red : tone === "green" ? COLOR.green : COLOR.marker;
  const ink = bg === "paper" ? COLOR.textInk : COLOR.text;
  const mut = bg === "paper" ? COLOR.mutedInk : COLOR.muted;
  const cam = interpolate(f, [0, dur], [1.0, 1.08], { ...clamp, easing: EASE.inOut });
  const camX = interpolate(prog, [0, 1], [60, -60]);
  const pt = useP(0, 14);
  const Bg = bg === "paper" ? Paper : Ink;
  const dec = Math.abs(points[points.length - 1].y) < 20 && !Number.isInteger(points[points.length - 1].y) ? 1 : 0;
  return (
    <Bg>
      <div style={{ position: "absolute", left: 150, top: 90, opacity: pt }}>
        <div style={{ fontFamily: FONT.display, fontWeight: 900, fontSize: 72, color: ink }}>{title}</div>
        {source ? <div style={{ fontFamily: FONT.label, fontWeight: 500, fontSize: 22, color: mut, marginTop: 6 }}>Source: {source}</div> : null}
      </div>
      <AbsoluteFill style={{ transform: `scale(${cam}) translateX(${camX}px)` }}>
        <svg width={1920} height={1080} style={{ position: "absolute" }}>
          <defs>
            <pattern id="hatch" width="14" height="14" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
              <line x1="0" y1="0" x2="0" y2="14" stroke={c} strokeWidth="5" opacity="0.28" />
            </pattern>
          </defs>
          <g transform="translate(210,300)">
            {[0, 0.25, 0.5, 0.75, 1].map((g) => (
              <g key={g}>
                <line x1={0} x2={Wd} y1={Ht * g} y2={Ht * g} stroke={mut} strokeWidth={g === 1 ? 3 : 1} opacity={g === 1 ? 0.8 : 0.3} strokeDasharray={g === 1 ? "0" : "4 10"} />
                <text x={-24} y={Ht * g + 10} textAnchor="end" fontFamily={FONT.mono} fontSize={26} fill={mut}>{Math.round(hi - (hi - lo) * g)}{unit}</text>
              </g>
            ))}
            <path d={area} fill="url(#hatch)" />
            <path d={path} fill="none" stroke={c} strokeWidth={12} strokeLinejoin="round" strokeLinecap="round" />
            {xy.map(([x, y]: number[], i: number) => (i / (xy.length - 1) <= prog + 0.001 ? (
              <g key={i}>
                <circle cx={x} cy={y} r={11} fill={bg === "paper" ? COLOR.paper : COLOR.ink} stroke={c} strokeWidth={6} />
                <text x={x} y={Ht + 56} textAnchor="middle" fontFamily={FONT.label} fontWeight={700} fontSize={30} fill={mut}>{points[i].x}</text>
              </g>
            ) : null))}
            {annotate.map((a: any, j: number) => {
              const show = interpolate(prog * (xy.length - 1), [a.i - 0.05, a.i + 0.2], [0, 1], clamp);
              const [x, y] = xy[a.i];
              return show > 0 ? (
                <g key={j} opacity={show} transform={`translate(${x},${y - 60 - 30 * show})`}>
                  <text textAnchor="middle" fontFamily={FONT.display} fontStyle="italic" fontWeight={700} fontSize={36} fill={ink}>{a.text}</text>
                </g>
              ) : null;
            })}
          </g>
        </svg>
        <div style={{ position: "absolute", left: 210 + head[0] + 26, top: 300 + head[1] - 44 }}>
          <Tag text={`${points[0].prefix || ""}${yAt.toFixed(dec)}${unit}`} size={32} dark={bg === "paper"} />
        </div>
      </AbsoluteFill>
    </Bg>
  );
};
