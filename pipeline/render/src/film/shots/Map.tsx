import React, { useMemo } from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { geoPath } from "d3-geo";
import { feature, mesh } from "topojson-client";
// @ts-ignore json import
import us from "us-atlas/states-albers-10m.json";
import { COLOR, EASE, FONT } from "../tokens";
import { clamp, Ink, Tag, useP } from "../lib";

// US map (pre-projected Albers). Camera flies from the whole country into `focus` states (FIPS ids),
// which fill with the marker color; pins [{x,y,label}] are in map pixels (975x610 space) or {state, label}.
const FIPS: Record<string, string> = { PA: "42", TX: "48", NC: "37", FL: "12", CA: "06", NY: "36", DE: "10", NJ: "34" };

export const UsMap: React.FC<any> = ({ dur, focus = [], label, pins = [], zoom = 3.2 }) => {
  const f = useCurrentFrame();
  const { states, borders, path } = useMemo(() => {
    const topo: any = us;
    return { states: (feature(topo, topo.objects.states) as any).features, borders: mesh(topo, topo.objects.states, (a: any, b: any) => a !== b), path: geoPath() };
  }, []);
  const ids = (focus as string[]).map((s) => FIPS[s] || s);
  const targets = states.filter((s: any) => ids.includes(s.id));
  const [[x0, y0], [x1, y1]] = targets.length ? path.bounds({ type: "FeatureCollection", features: targets } as any) : [[0, 0], [975, 610]];
  const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
  const t = interpolate(f, [6, Math.min(dur - 6, 54)], [0, 1], { ...clamp, easing: EASE.inOut });
  const base = 1920 / 975 * 0.86;
  const s = base * (1 + (zoom - 1) * t);
  const tx = 960 - (487.5 + (cx - 487.5) * t) * s;
  const ty = 560 - (305 + (cy - 305) * t) * s;
  const fill = useP(30, 46);
  const pl = useP(44, 58);
  return (
    <Ink glow="rgba(226,65,43,0.08)">
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        <g transform={`translate(${tx},${ty}) scale(${s})`}>
          {states.map((st: any) => {
            const hit = ids.includes(st.id);
            return <path key={st.id} d={path(st) || ""} fill={hit ? COLOR.marker : COLOR.ink2} fillOpacity={hit ? 0.25 + 0.75 * fill : 1} stroke="none" />;
          })}
          <path d={path(borders) || ""} fill="none" stroke={COLOR.muted} strokeOpacity={0.45} strokeWidth={1.2 / s * 1.6} />
          {pins.map((p: any, i: number) => {
            const pp = interpolate(f, [40 + i * 8, 52 + i * 8], [0, 1], { ...clamp, easing: EASE.snap });
            return (
              <g key={i} transform={`translate(${p.x},${p.y}) scale(${pp / s * 1.6})`}>
                <circle r={16} fill={COLOR.red} stroke={COLOR.text} strokeWidth={4} />
                <circle r={34 * pp} fill="none" stroke={COLOR.red} strokeWidth={3} opacity={1 - pp * 0.6} />
              </g>
            );
          })}
        </g>
      </svg>
      {label ? <div style={{ position: "absolute", left: 120, bottom: 110 }}><Tag text={label} p={pl} /></div> : null}
      {pins.map((p: any, i: number) => (p.label ? (
        <div key={i} style={{ position: "absolute", left: tx + p.x * s + 36, top: ty + p.y * s - 30, fontFamily: FONT.display, fontWeight: 900, fontSize: 52, color: COLOR.text, opacity: pl, textShadow: "0 3px 12px rgba(0,0,0,0.8)" }}>{p.label}</div>
      ) : null))}
    </Ink>
  );
};
