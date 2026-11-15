import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig, Easing } from "remotion";
import { C, fontFamily } from "./theme";

// Each scene type takes plain JSON props, so videos are described in data, not code.
export type Scene = { from: number; to: number; type: string; props: any };

const ease = Easing.bezier(0.2, 0.8, 0.2, 1);

const useEnter = (delay = 0) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  return spring({ frame: f - delay, fps, config: { damping: 200 }, durationInFrames: 24 });
};

const Frame: React.FC<{ durationInFrames: number; children: React.ReactNode }> = ({ durationInFrames, children }) => {
  const f = useCurrentFrame();
  const fadeOut = interpolate(f, [durationInFrames - 8, durationInFrames], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const fadeIn = interpolate(f, [0, 8], [0, 1], { extrapolateRight: "clamp" });
  const zoom = interpolate(f, [0, durationInFrames], [1, 1.04]);
  return (
    <AbsoluteFill style={{ opacity: Math.min(fadeIn, fadeOut), transform: `scale(${zoom})`, fontFamily, color: C.fg, padding: "110px 140px 170px" }}>
      {children}
    </AbsoluteFill>
  );
};

const Title: React.FC<{ text: string; small?: boolean }> = ({ text, small }) => {
  const e = useEnter();
  return (
    <div style={{ fontSize: small ? 44 : 56, fontWeight: 800, marginBottom: 40, opacity: e, transform: `translateY(${(1 - e) * 20}px)` }}>{text}</div>
  );
};

const fmt = (v: number, decimals = 0) => v.toLocaleString("en-US", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });

const TitleScene: React.FC<any> = ({ text, sub }) => {
  const e = useEnter();
  return (
    <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", textAlign: "center" }}>
      <div style={{ fontSize: 150, fontWeight: 800, letterSpacing: 4, opacity: e, transform: `scale(${0.9 + 0.1 * e})` }}>{text}</div>
      {sub ? <div style={{ fontSize: 46, color: C.muted, marginTop: 24, opacity: useEnter(10) }}>{sub}</div> : null}
    </AbsoluteFill>
  );
};

const CounterScene: React.FC<any> = ({ value, prefix = "", suffix = "", decimals = 0, label, color }) => {
  const f = useCurrentFrame();
  const v = interpolate(f, [0, 45], [0, value], { extrapolateRight: "clamp", easing: ease });
  return (
    <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", textAlign: "center" }}>
      <div style={{ fontSize: 190, fontWeight: 800, color: color || C.accent, fontVariantNumeric: "tabular-nums" }}>
        {prefix}{fmt(v, decimals)}{suffix}
      </div>
      {label ? <div style={{ fontSize: 50, color: C.muted, marginTop: 10, opacity: useEnter(20) }}>{label}</div> : null}
    </AbsoluteFill>
  );
};

const BarsScene: React.FC<any> = ({ title, items, max }) => {
  const f = useCurrentFrame();
  const top = max || Math.max(...items.map((i: any) => i.value));
  return (
    <>
      {title ? <Title text={title} /> : null}
      <div style={{ flex: 1, display: "flex", alignItems: "flex-end", gap: 60, justifyContent: "center" }}>
        {items.map((it: any, i: number) => {
          const g = interpolate(f, [8 + i * 10, 38 + i * 10], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease });
          const h = (it.value / top) * 560 * g;
          return (
            <div key={i} style={{ display: "flex", flexDirection: "column", alignItems: "center", width: 260 }}>
              <div style={{ fontSize: 48, fontWeight: 800, marginBottom: 14, opacity: g }}>{it.display ?? fmt(it.value)}</div>
              <div style={{ width: 200, height: h, background: it.color || C.blue, borderRadius: "12px 12px 0 0" }} />
              <div style={{ fontSize: 34, color: C.muted, marginTop: 16, textAlign: "center" }}>{it.label}</div>
            </div>
          );
        })}
      </div>
    </>
  );
};

const LineScene: React.FC<any> = ({ title, points, color, suffix = "", min = 0, max }) => {
  const f = useCurrentFrame();
  const W = 1500, H = 560;
  const top = max || Math.max(...points.map((p: any) => p.y));
  const xy = points.map((p: any, i: number) => [(i / (points.length - 1)) * W, H - ((p.y - min) / (top - min)) * H]);
  const prog = interpolate(f, [5, 55], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease });
  const path = xy.map(([x, y]: number[], i: number) => `${i ? "L" : "M"}${x},${y}`).join(" ");
  let len = 0;
  for (let i = 1; i < xy.length; i++) len += Math.hypot(xy[i][0] - xy[i - 1][0], xy[i][1] - xy[i - 1][1]);
  return (
    <>
      {title ? <Title text={title} /> : null}
      <svg width={W + 120} height={H + 110} style={{ overflow: "visible", alignSelf: "center" }}>
        <g transform="translate(60,30)">
          <path d={path} fill="none" stroke={color || C.down} strokeWidth={10} strokeLinecap="round" strokeLinejoin="round"
            strokeDasharray={len} strokeDashoffset={len * (1 - prog)} />
          {xy.map(([x, y]: number[], i: number) => {
            const show = prog >= i / (xy.length - 1) - 0.001;
            return show ? (
              <g key={i}>
                <circle cx={x} cy={y} r={14} fill={color || C.down} />
                <text x={x} y={y - 34} fill={C.fg} fontSize={44} fontWeight={800} textAnchor="middle" fontFamily={fontFamily}>
                  {points[i].display ?? `${points[i].y}${suffix}`}
                </text>
                <text x={x} y={H + 70} fill={C.muted} fontSize={34} textAnchor="middle" fontFamily={fontFamily}>{points[i].x}</text>
              </g>
            ) : null;
          })}
        </g>
      </svg>
    </>
  );
};

const StatScene: React.FC<any> = ({ kicker, text, sub, color }) => {
  const e1 = useEnter(0), e2 = useEnter(8), e3 = useEnter(16);
  return (
    <AbsoluteFill style={{ justifyContent: "center", padding: "0 160px" }}>
      {kicker ? <div style={{ fontSize: 38, color: C.muted, textTransform: "uppercase", letterSpacing: 4, opacity: e1 }}>{kicker}</div> : null}
      <div style={{ fontSize: 96, fontWeight: 800, lineHeight: 1.1, color: color || C.fg, margin: "18px 0", opacity: e2, transform: `translateX(${(1 - e2) * -30}px)` }}>{text}</div>
      {sub ? <div style={{ fontSize: 44, color: C.muted, opacity: e3 }}>{sub}</div> : null}
    </AbsoluteFill>
  );
};

const QuoteScene: React.FC<any> = ({ text, by }) => {
  const e = useEnter();
  return (
    <AbsoluteFill style={{ justifyContent: "center", padding: "0 200px" }}>
      <div style={{ fontSize: 200, color: C.accent, lineHeight: 0.6, opacity: e }}>“</div>
      <div style={{ fontSize: 78, fontWeight: 600, lineHeight: 1.2, opacity: e }}>{text}</div>
      <div style={{ fontSize: 40, color: C.muted, marginTop: 30, opacity: useEnter(14) }}>{by}</div>
    </AbsoluteFill>
  );
};

const SplitScene: React.FC<any> = ({ title, left, right }) => {
  const el = useEnter(0), er = useEnter(12);
  const box = (s: any, e: number) => (
    <div style={{ flex: 1, background: C.panel, borderRadius: 24, padding: 50, borderTop: `8px solid ${s.color || C.blue}`, opacity: e, transform: `translateY(${(1 - e) * 30}px)` }}>
      <div style={{ fontSize: 44, color: C.muted }}>{s.title}</div>
      <div style={{ fontSize: 110, fontWeight: 800, color: s.color || C.fg, marginTop: 10 }}>{s.value}</div>
      {s.sub ? <div style={{ fontSize: 36, color: C.muted, marginTop: 8 }}>{s.sub}</div> : null}
    </div>
  );
  return (
    <>
      {title ? <Title text={title} /> : null}
      <div style={{ display: "flex", gap: 60, flex: 1, alignItems: "center" }}>{box(left, el)}{box(right, er)}</div>
    </>
  );
};

const TimelineScene: React.FC<any> = ({ title, events }) => {
  const f = useCurrentFrame();
  const p = interpolate(f, [0, 40], [0, 1], { extrapolateRight: "clamp", easing: ease });
  return (
    <>
      {title ? <Title text={title} /> : null}
      <div style={{ position: "relative", flex: 1 }}>
        <div style={{ position: "absolute", top: 250, left: 0, height: 6, width: `${p * 100}%`, background: C.muted }} />
        {events.map((ev: any, i: number) => {
          const x = (i + 0.5) / events.length;
          const o = interpolate(f, [10 + i * 12, 25 + i * 12], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
          return (
            <div key={i} style={{ position: "absolute", left: `${x * 100}%`, top: 150, transform: "translateX(-50%)", textAlign: "center", width: 480, opacity: o }}>
              <div style={{ fontSize: 64, fontWeight: 800, color: C.accent }}>{ev.year}</div>
              <div style={{ width: 30, height: 30, borderRadius: 15, background: C.accent, margin: "14px auto" }} />
              <div style={{ fontSize: 36, marginTop: 20 }}>{ev.label}</div>
            </div>
          );
        })}
      </div>
    </>
  );
};

const BalanceScene: React.FC<any> = ({ title, rows }) => {
  const f = useCurrentFrame();
  const top = Math.max(...rows.map((r: any) => Math.abs(r.value)));
  return (
    <>
      {title ? <Title text={title} /> : null}
      <div style={{ display: "flex", flexDirection: "column", gap: 50, flex: 1, justifyContent: "center" }}>
        {rows.map((r: any, i: number) => {
          const g = interpolate(f, [8 + i * 14, 40 + i * 14], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease });
          const blink = r.flash ? 0.6 + 0.4 * Math.abs(Math.sin(f / 8)) : 1;
          return (
            <div key={i} style={{ display: "flex", alignItems: "center", gap: 30 }}>
              <div style={{ width: 380, fontSize: 44, color: C.muted }}>{r.label}</div>
              <div style={{ height: 90, width: (Math.abs(r.value) / top) * 1000 * g, background: r.color || C.blue, borderRadius: 12, opacity: blink }} />
              <div style={{ fontSize: 56, fontWeight: 800, color: r.color || C.fg, opacity: g }}>{r.display}</div>
            </div>
          );
        })}
      </div>
    </>
  );
};

const CardsScene: React.FC<any> = ({ title, items }) => (
  <>
    {title ? <Title text={title} /> : null}
    <div style={{ display: "flex", gap: 40, flex: 1, alignItems: "center" }}>
      {items.map((it: any, i: number) => {
        const e = useEnter(i * 14);
        return (
          <div key={i} style={{ flex: 1, background: C.panel, borderRadius: 24, padding: 44, minHeight: 360, borderTop: `8px solid ${it.color || C.blue}`, opacity: e, transform: `translateY(${(1 - e) * 40}px)` }}>
            <div style={{ fontSize: 52, fontWeight: 800 }}>{it.title}</div>
            <div style={{ fontSize: 40, color: it.color || C.muted, marginTop: 24, fontWeight: 600 }}>{it.text}</div>
          </div>
        );
      })}
    </div>
  </>
);

const ShrinkScene: React.FC<any> = ({ title, from, to }) => {
  const f = useCurrentFrame();
  const g = interpolate(f, [20, 60], [1, to.value / from.value], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease });
  const shown = interpolate(f, [20, 60], [from.value, to.value], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease });
  return (
    <>
      {title ? <Title text={title} /> : null}
      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", top: 120 }}>
        <div style={{ width: 1300 * g, height: 160, background: g < 0.99 ? C.up : C.down, borderRadius: 16 }} />
        <div style={{ fontSize: 120, fontWeight: 800, marginTop: 40, fontVariantNumeric: "tabular-nums" }}>${shown.toFixed(1)}B</div>
        <div style={{ fontSize: 40, color: C.muted }}>{from.label} ${from.value}B → {to.label} ${to.value}B</div>
      </AbsoluteFill>
    </>
  );
};

// Last 18 seconds: room for YouTube end-screen elements (two videos and a subscribe button).
const EndScreen: React.FC<any> = () => {
  const e = useEnter();
  const slot = (label: string) => (
    <div style={{ width: 640, height: 360, borderRadius: 18, border: `3px solid ${C.muted}`, background: "rgba(24,33,63,0.6)", display: "flex", alignItems: "center", justifyContent: "center", fontSize: 34, color: C.muted }}>{label}</div>
  );
  return (
    <AbsoluteFill style={{ alignItems: "center", paddingTop: 120, opacity: e }}>
      <div style={{ fontSize: 72, fontWeight: 800 }}>Watch next</div>
      <div style={{ display: "flex", gap: 80, marginTop: 70 }}>{slot("Up next")}{slot("Best for you")}</div>
      <div style={{ marginTop: 60, fontSize: 40, color: C.accent, fontWeight: 800 }}>PRICED IN · Subscribe for the numbers behind the news</div>
    </AbsoluteFill>
  );
};

const MAP: Record<string, React.FC<any>> = {
  endscreen: EndScreen,
  title: TitleScene,
  counter: CounterScene,
  bars: BarsScene,
  line: LineScene,
  stat: StatScene,
  quote: QuoteScene,
  split: SplitScene,
  timeline: TimelineScene,
  balance: BalanceScene,
  cards: CardsScene,
  shrink: ShrinkScene,
};

export const SceneView: React.FC<{ scene: Scene; durationInFrames: number }> = ({ scene, durationInFrames }) => {
  const Comp = MAP[scene.type] || StatScene;
  const fullBleed = ["title", "counter", "stat", "quote", "endscreen"].includes(scene.type);
  return (
    <Frame durationInFrames={durationInFrames}>
      {fullBleed ? <Comp {...scene.props} /> : <div style={{ display: "flex", flexDirection: "column", height: "100%" }}><Comp {...scene.props} /></div>}
    </Frame>
  );
};
