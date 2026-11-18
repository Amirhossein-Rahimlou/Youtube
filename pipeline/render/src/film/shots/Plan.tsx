import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { COLOR, EASE, FONT } from "../tokens";
import { clamp, Ink, Tag, useP } from "../lib";

// Floor-plan reconstruction (Minute Zero signature): a schematic plan of the place, drawn in plan space
// 1600x820 units. rooms [{id, label, x, y, w, h}], active [room ids] light up with a motion-sensor pulse,
// path [[x, y], ...] draws the route of the people frame by frame, marks [{x, y, label}] pin objects
// (desk, alarm button, door). floor names the level. Always labelled "reconstruction, not to scale".
export const Plan: React.FC<any> = ({ dur, rooms = [], active = [], path = [], marks = [], floor, title, sensor = "MOTION" }) => {
  const f = useCurrentFrame();
  const S = 1.0, OX = 160, OY = 170; // plan units -> pixels
  const push = interpolate(f, [0, Math.max(1, dur)], [1, 1.06], clamp);
  const draw = useP(0, 22);
  const lit = useP(14, 30);
  const pulse = 0.5 + 0.5 * Math.sin(f / 5);
  const pts = (path as number[][]).map(([x, y]) => [OX + x * S, OY + y * S]);
  const seg = pts.slice(1).map((q, i) => Math.hypot(q[0] - pts[i][0], q[1] - pts[i][1]));
  const total = seg.reduce((a, b) => a + b, 0) || 1;
  const rp = interpolate(f, [18, Math.max(30, dur - 10)], [0, 1], { ...clamp, easing: EASE.inOut });
  let left = rp * total, k = 0;
  while (k < seg.length - 1 && left > seg[k]) { left -= seg[k]; k++; }
  const head = pts.length > 1 ? [pts[k][0] + (pts[k + 1][0] - pts[k][0]) * Math.min(1, seg[k] ? left / seg[k] : 1), pts[k][1] + (pts[k + 1][1] - pts[k][1]) * Math.min(1, seg[k] ? left / seg[k] : 1)] : null;
  const grid = [];
  for (let x = 0; x <= 1920; x += 60) grid.push(<line key={`gx${x}`} x1={x} y1={0} x2={x} y2={1080} stroke={COLOR.muted} strokeOpacity={0.07} />);
  for (let y = 0; y <= 1080; y += 60) grid.push(<line key={`gy${y}`} x1={0} y1={y} x2={1920} y2={y} stroke={COLOR.muted} strokeOpacity={0.07} />);
  return (
    <Ink glow="rgba(255,171,31,0.06)">
      <AbsoluteFill style={{ transform: `scale(${push})` }}>
        <svg width={1920} height={1080} style={{ position: "absolute" }}>
          {grid}
          {(rooms as any[]).map((r) => {
            const on = (active as string[]).includes(r.id);
            const x = OX + r.x * S, y = OY + r.y * S, w = r.w * S, h = r.h * S;
            const per = 2 * (w + h);
            return (
              <g key={r.id}>
                <rect x={x} y={y} width={w} height={h} fill={on ? COLOR.marker : COLOR.ink2} fillOpacity={on ? 0.1 + 0.16 * lit * (0.6 + 0.4 * pulse) : 0.85}
                  stroke={on ? COLOR.marker : COLOR.muted} strokeOpacity={on ? 1 : 0.6} strokeWidth={on ? 5 : 2.5}
                  strokeDasharray={`${per} ${per}`} strokeDashoffset={per * (1 - draw)} />
                <text x={x + 18} y={y + 40} fill={on ? COLOR.marker : COLOR.muted} style={{ fontFamily: FONT.label, fontWeight: 700, fontSize: 26, letterSpacing: 3, textTransform: "uppercase" }} opacity={draw}>{r.label}</text>
                {on ? <circle cx={x + w - 34} cy={y + 34} r={10 + 12 * pulse * lit} fill="none" stroke={COLOR.red} strokeWidth={3} opacity={lit} /> : null}
                {on ? <circle cx={x + w - 34} cy={y + 34} r={8} fill={COLOR.red} opacity={lit} /> : null}
              </g>
            );
          })}
          {pts.length > 1 ? (
            <g>
              <path d={"M" + pts.map((q) => q.join(",")).join("L")} fill="none" stroke={COLOR.text} strokeWidth={4}
                strokeDasharray={`${total} ${total}`} strokeDashoffset={total * (1 - rp)} />
              {head ? <circle cx={head[0]} cy={head[1]} r={13} fill={COLOR.red} stroke={COLOR.text} strokeWidth={3} /> : null}
            </g>
          ) : null}
          {(marks as any[]).map((m, i) => {
            const mp = interpolate(f, [24 + i * 6, 34 + i * 6], [0, 1], { ...clamp, easing: EASE.snap });
            return (
              <g key={i} opacity={mp}>
                <rect x={OX + m.x * S - 9} y={OY + m.y * S - 9} width={18} height={18} fill={COLOR.marker} transform={`rotate(45 ${OX + m.x * S} ${OY + m.y * S})`} />
                <text x={OX + m.x * S + 20} y={OY + m.y * S + 9} fill={COLOR.text} style={{ fontFamily: FONT.mono, fontWeight: 700, fontSize: 26 }}>{m.label}</text>
              </g>
            );
          })}
        </svg>
      </AbsoluteFill>
      {active.length ? (
        <div style={{ position: "absolute", right: 120, top: 70, fontFamily: FONT.mono, fontWeight: 700, fontSize: 30, color: COLOR.red, opacity: lit * (0.55 + 0.45 * pulse), letterSpacing: 3 }}>
          ● {sensor}
        </div>
      ) : null}
      <div style={{ position: "absolute", left: 120, bottom: 70, display: "flex", gap: 28, alignItems: "center" }}>
        {floor ? <Tag text={floor} p={draw} /> : null}
        {title ? <div style={{ fontFamily: FONT.display, fontWeight: 700, fontSize: 56, color: COLOR.text, opacity: draw, textTransform: "uppercase" }}>{title}</div> : null}
      </div>
      <div style={{ position: "absolute", right: 120, bottom: 80, fontFamily: FONT.label, fontWeight: 700, fontSize: 20, letterSpacing: 4, color: COLOR.muted, textTransform: "uppercase" }}>
        Reconstruction · not to scale
      </div>
    </Ink>
  );
};
