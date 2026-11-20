import React from "react";
import { AbsoluteFill, interpolate, OffthreadVideo, useCurrentFrame } from "remotion";
import { COLOR, FONT } from "../tokens";
import { clamp, Credit, Kicker, src, Tag, useP } from "../lib";

// 3D reconstruction (docs/18): a Blender render of a set built from real plans (pipeline/render3d), with labels
// drawn here so the text stays sharp and on-brand. anchors.labels[i].pts[frame] = [x, y, visible] in 1920x1080
// pixels, one per rendered frame, so a label follows its actor or room exactly. Every 3D shot carries the
// "Reconstruction" tag: the model is our reading of published plans and reports, not footage.
const ROLE: Record<string, string> = { thief: COLOR.red, guard: COLOR.police, police: COLOR.police };

export const Scene3D: React.FC<any> = ({ dur, video, anchors, tag = "Reconstruction · based on published plans", kicker, title, credit, pending }) => {
  const f = useCurrentFrame();
  const pT = useP(6, 22);
  const pTag = useP(4, 18);
  if (pending || !video) {
    return (
      <AbsoluteFill style={{ background: COLOR.ink, alignItems: "center", justifyContent: "center" }}>
        <div style={{ fontFamily: FONT.label, color: COLOR.muted, fontSize: 40, letterSpacing: 4 }}>3D RENDER PENDING</div>
      </AbsoluteFill>
    );
  }
  const labels: any[] = anchors?.labels || [];
  return (
    <AbsoluteFill style={{ background: COLOR.ink, overflow: "hidden" }}>
      <OffthreadVideo src={src(video)} muted style={{ width: "100%", height: "100%" }} />
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        {labels.map((l, i) => {
          const p = l.pts?.[Math.min(f, l.pts.length - 1)];
          if (!p || !p[2]) return null;
          const a = interpolate(f, [8 + i * 6, 20 + i * 6], [0, 1], clamp);
          const c = ROLE[l.role] || COLOR.marker;
          const [x, y] = p;
          const w = Math.max(l.text.length, (l.sub || "").length * 0.8) * 17 + 36;
          return (
            <g key={i} opacity={a}>
              <line x1={x} y1={y} x2={x + 46} y2={y - 46} stroke={c} strokeWidth={2.5} />
              <circle cx={x} cy={y} r={6} fill={c} />
              <rect x={x + 46} y={y - 46 - 44} width={w} height={l.sub ? 62 : 44} fill={COLOR.ink} fillOpacity={0.82} stroke={c} strokeWidth={2} />
              <text x={x + 64} y={y - 46 - 14} fill={COLOR.text} style={{ fontFamily: FONT.label, fontWeight: 700, fontSize: 26, letterSpacing: 2, textTransform: "uppercase" }}>{l.text}</text>
              {l.sub ? <text x={x + 64} y={y - 46 + 8} fill={c} style={{ fontFamily: FONT.mono || FONT.label, fontSize: 19, letterSpacing: 1 }}>{l.sub}</text> : null}
            </g>
          );
        })}
      </svg>
      {kicker || title ? (
        <>
          <AbsoluteFill style={{ background: "linear-gradient(0deg, rgba(10,14,19,0.78) 0%, rgba(10,14,19,0) 40%)" }} />
          <div style={{ position: "absolute", left: 120, bottom: 150, maxWidth: 1300 }}>
            {kicker ? <Kicker text={kicker} p={pT} /> : null}
            {title ? <div style={{ fontFamily: FONT.display, fontWeight: 700, fontSize: 92, lineHeight: 1.02, color: COLOR.text, marginTop: 12, opacity: pT }}>{title}</div> : null}
          </div>
        </>
      ) : null}
      <div style={{ position: "absolute", right: 60, top: 54 }}><Tag text={tag} p={pTag} size={22} /></div>
      <Credit text={credit} />
    </AbsoluteFill>
  );
};
