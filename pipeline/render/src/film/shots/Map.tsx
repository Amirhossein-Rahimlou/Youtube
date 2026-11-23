import React, { useMemo } from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { geoAlbersUsa, geoNaturalEarth1, geoPath } from "d3-geo";
import { feature, mesh } from "topojson-client";
// @ts-ignore json import
import us from "us-atlas/states-albers-10m.json";
// @ts-ignore json import
import world from "world-atlas/countries-110m.json";
import { COLOR, EASE, FONT } from "../tokens";
import { clamp, Ink, Tag, useP } from "../lib";

// US map (pre-projected Albers). Camera flies from the whole country into `focus` states (FIPS ids),
// which fill with the marker color; pins [{x,y,label}] are in map pixels (975x610 space) or {lon, lat, label}.
// route [{lon,lat}, ...] draws the path (flight, getaway, drift) frame by frame with a moving head, for
// "minute by minute" stories; routeLabel names it.
const FIPS: Record<string, string> = {
  AL: "01", AK: "02", AZ: "04", AR: "05", CA: "06", CO: "08", CT: "09", DE: "10", DC: "11", FL: "12", GA: "13", HI: "15",
  ID: "16", IL: "17", IN: "18", IA: "19", KS: "20", KY: "21", LA: "22", ME: "23", MD: "24", MA: "25", MI: "26", MN: "27",
  MS: "28", MO: "29", MT: "30", NE: "31", NV: "32", NH: "33", NJ: "34", NM: "35", NY: "36", NC: "37", ND: "38", OH: "39",
  OK: "40", OR: "41", PA: "42", RI: "44", SC: "45", SD: "46", TN: "47", TX: "48", UT: "49", VT: "50", VA: "51", WA: "53",
  WV: "54", WI: "55", WY: "56",
};
// Same projection us-atlas used to pre-project states-albers-10m.
const proj = geoAlbersUsa().scale(1300).translate([487.5, 305]);
// World mode (`world: true`, added 2026-11-23 for stories outside the US): Natural Earth projection in the same
// 975x610 space; `focus` takes country names as in world-atlas (e.g. "China", "Ireland", "Germany").
const projW = geoNaturalEarth1().scale(175).translate([487.5, 330]);
const xyOf = (pr: any) => (p: any): [number, number] => (p.lon !== undefined ? (pr([p.lon, p.lat]) as [number, number]) || [0, 0] : [p.x, p.y]);

export const UsMap: React.FC<any> = ({ dur, focus = [], label, pins: rawPins = [], zoom = 3.2, route = [], routeLabel, world: isWorld = false }) => {
  const xy = xyOf(isWorld ? projW : proj);
  const pins = (rawPins as any[]).map((p) => { const [x, y] = xy(p); return { ...p, x, y }; });
  const pts = (route as any[]).map(xy);
  const f = useCurrentFrame();
  const { states, borders, path } = useMemo(() => {
    if (isWorld) {
      const topo: any = world;
      return { states: (feature(topo, topo.objects.countries) as any).features, borders: mesh(topo, topo.objects.countries, (a: any, b: any) => a !== b), path: geoPath(projW) };
    }
    const topo: any = us;
    return { states: (feature(topo, topo.objects.states) as any).features, borders: mesh(topo, topo.objects.states, (a: any, b: any) => a !== b), path: geoPath() };
  }, [isWorld]);
  const ids = (focus as string[]).map((s) => FIPS[s] || s);
  const hitOf = (st: any) => ids.includes(st.id) || ids.includes(st.properties?.name);
  const targets = states.filter(hitOf);
  const [[x0, y0], [x1, y1]] = pts.length && !targets.length
    ? [[Math.min(...pts.map((q) => q[0])), Math.min(...pts.map((q) => q[1]))], [Math.max(...pts.map((q) => q[0])), Math.max(...pts.map((q) => q[1]))]]
    : targets.length ? path.bounds({ type: "FeatureCollection", features: targets } as any) : [[0, 0], [975, 610]];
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
            const hit = hitOf(st);
            return <path key={st.id ?? st.properties?.name} d={path(st) || ""} fill={hit ? COLOR.marker : COLOR.ink2} fillOpacity={hit ? 0.25 + 0.75 * fill : 1} stroke="none" />;
          })}
          <path d={path(borders) || ""} fill="none" stroke={COLOR.muted} strokeOpacity={0.45} strokeWidth={1.2 / s * 1.6} />
          {pts.length > 1 ? (() => {
            const seg = pts.slice(1).map((q, i) => Math.hypot(q[0] - pts[i][0], q[1] - pts[i][1]));
            const total = seg.reduce((a, b) => a + b, 0) || 1;
            const rp = interpolate(f, [30, Math.max(40, dur - 12)], [0, 1], { ...clamp, easing: EASE.inOut });
            let left = rp * total, k = 0;
            while (k < seg.length - 1 && left > seg[k]) { left -= seg[k]; k++; }
            const u = seg[k] ? Math.min(1, left / seg[k]) : 1;
            const head = [pts[k][0] + (pts[k + 1][0] - pts[k][0]) * u, pts[k][1] + (pts[k + 1][1] - pts[k][1]) * u];
            const d = "M" + pts.map((q) => q.join(",")).join("L");
            return (
              <g>
                <path d={d} fill="none" stroke={COLOR.muted} strokeOpacity={0.35} strokeWidth={2 / s * 1.6} strokeDasharray={`${6 / s} ${6 / s}`} />
                <path d={d} fill="none" stroke={COLOR.marker} strokeWidth={4 / s * 1.6} strokeDasharray={`${total} ${total}`} strokeDashoffset={total * (1 - rp)} />
                <circle cx={head[0]} cy={head[1]} r={9 / s * 1.6} fill={COLOR.marker} stroke={COLOR.ink} strokeWidth={2 / s} />
              </g>
            );
          })() : null}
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
      {routeLabel ? <div style={{ position: "absolute", right: 120, bottom: 110 }}><Tag text={routeLabel} p={pl} /></div> : null}
      {pins.map((p: any, i: number) => (p.label ? (
        <div key={i} style={{ position: "absolute", left: tx + p.x * s + 36, top: ty + p.y * s - 30, fontFamily: FONT.display, fontWeight: 900, fontSize: 52, color: COLOR.text, opacity: pl, textShadow: "0 3px 12px rgba(0,0,0,0.8)" }}>{p.label}</div>
      ) : null))}
    </Ink>
  );
};
