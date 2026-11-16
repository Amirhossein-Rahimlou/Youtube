import React from "react";
import { AbsoluteFill, interpolate, OffthreadVideo, useCurrentFrame } from "remotion";
import { COLOR, EASE, FONT } from "../tokens";
import { clamp, Credit, Kicker, src, Tag, useP } from "../lib";

// Footage. The grade (contrast, slight desaturation, warm shadows) is baked by pipeline/assets/fetch.py.
export const Clip: React.FC<any> = ({ dur, video, start = 0, rate = 1, move = "in", tag, kicker, title, credit, tint }) => {
  const f = useCurrentFrame();
  const t = interpolate(f, [0, dur], [0, 1], { ...clamp, easing: EASE.inOut });
  const s = move === "out" ? 1.14 - 0.1 * t : move === "none" ? 1.02 : 1.02 + 0.1 * t;
  const pT = useP(4, 20);
  return (
    <AbsoluteFill style={{ background: COLOR.ink, overflow: "hidden" }}>
      <AbsoluteFill style={{ transform: `scale(${s})` }}>
        <OffthreadVideo src={src(video)} muted startFrom={Math.round(start * 30)} playbackRate={rate} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
      </AbsoluteFill>
      {tint ? <AbsoluteFill style={{ background: tint, mixBlendMode: "multiply" }} /> : null}
      {kicker || title ? (
        <>
          <AbsoluteFill style={{ background: "linear-gradient(0deg, rgba(13,13,11,0.8) 0%, rgba(13,13,11,0) 45%)" }} />
          <div style={{ position: "absolute", left: 120, bottom: 150, maxWidth: 1400 }}>
            {kicker ? <Kicker text={kicker} p={pT} /> : null}
            {title ? <div style={{ fontFamily: FONT.display, fontWeight: 900, fontSize: 100, lineHeight: 1.02, color: COLOR.text, marginTop: 12, opacity: pT, transform: `translateY(${(1 - pT) * 30}px)` }}>{title}</div> : null}
          </div>
        </>
      ) : null}
      {tag ? <div style={{ position: "absolute", left: 120, bottom: 110 }}><Tag text={tag} p={useP(8, 22)} /></div> : null}
      <Credit text={credit} />
    </AbsoluteFill>
  );
};
