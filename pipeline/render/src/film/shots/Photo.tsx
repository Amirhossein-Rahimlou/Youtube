import React from "react";
import { AbsoluteFill, Img, interpolate, useCurrentFrame } from "remotion";
import { COLOR, EASE, FONT, LOOK } from "../tokens";
import { clamp, Credit, Kicker, Print, src, Tag, useP } from "../lib";

// Real photo of the real subject.
// style "full": full-bleed with a slow push toward `focus` (x,y in 0..1) and a two-layer parallax.
// style "print": the photo as a taped print over its own blurred copy, drifting in 3D.
// style "pair": two prints side by side (img + img2).
export const Photo: React.FC<any> = ({ dur, img, bg, img2, style = "full", focus = [0.5, 0.5], move = "in", tag, kicker, title, credit, rot = -2, fit, pos, ring }) => {
  const f = useCurrentFrame();
  const t = interpolate(f, [0, dur], [0, 1], { ...clamp, easing: EASE.inOut });
  const pTag = useP(8, 22);
  const pTitle = useP(4, 20);

  if (style === "print" || style === "pair") {
    const drift = interpolate(t, [0, 1], [8, -6]);
    const scale = interpolate(t, [0, 1], [1.0, 1.07]);
    const enter = useP(0, 14);
    const enter2 = useP(5, 19);
    if (LOOK.photo === "plate") {
      // Straight plate: no tilt, no tape; a thin accent frame, flat slide-in, and a mono caption under the image.
      const w = style === "pair" ? 760 : 1180, h = style === "pair" ? 560 : 680;
      const plate = (im: string, p: number) => (
        <div style={{ transform: `scale(${scale}) translateX(${(1 - p) * 90}px)`, opacity: p }}>
          <div style={{ width: w, height: h, border: `3px solid ${COLOR.marker}`, padding: 10, background: COLOR.ink, boxShadow: "0 30px 60px rgba(0,0,0,0.55)" }}>
            <Img src={src(im)} style={{ width: "100%", height: "100%", objectFit: fit || "cover", objectPosition: pos || "50% 50%", display: "block" }} />
          </div>
        </div>
      );
      return (
        <AbsoluteFill style={{ background: COLOR.ink }}>
          <AbsoluteFill style={{ transform: `scale(${1.15 + t * 0.06})`, opacity: 0.4, filter: "blur(18px)" }}>
            <Img src={src(bg || img)} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          </AbsoluteFill>
          <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(0,0,0,0.25) 0%, rgba(0,0,0,0.7) 100%)" }} />
          <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", flexDirection: "row", gap: 60, paddingBottom: 60 }}>
            {plate(img, enter)}
            {style === "pair" && img2 ? plate(img2, enter2) : null}
          </AbsoluteFill>
          {tag ? (
            <div style={{ position: "absolute", left: 0, right: 0, bottom: 70, textAlign: "center", fontFamily: FONT.mono, fontWeight: 800, fontSize: 34,
              letterSpacing: "0.14em", textTransform: "uppercase", color: COLOR.text, opacity: pTag }}>
              <span style={{ color: COLOR.marker }}>{"// "}</span>{tag}
            </div>
          ) : null}
          <Credit text={credit} />
        </AbsoluteFill>
      );
    }
    return (
      <AbsoluteFill style={{ background: COLOR.ink }}>
        <AbsoluteFill style={{ transform: `scale(${1.15 + t * 0.06})`, opacity: 0.55 }}>
          <Img src={src(bg || img)} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        </AbsoluteFill>
        <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 50%, rgba(13,13,11,0.25) 0%, rgba(13,13,11,0.85) 100%)" }} />
        <AbsoluteFill style={{ perspective: 1600, justifyContent: "center", alignItems: "center", flexDirection: "row", gap: 70 }}>
          <div style={{ transform: `rotateY(${drift}deg) scale(${scale}) translateY(${(1 - enter) * 120}px)`, opacity: enter }}>
            <Print img={img} w={style === "pair" ? 760 : 1180} h={style === "pair" ? 560 : 720} rot={rot} fit={fit} pos={pos} />
          </div>
          {style === "pair" && img2 ? (
            <div style={{ transform: `rotateY(${drift}deg) scale(${scale}) translateY(${(1 - enter2) * 120}px)`, opacity: enter2 }}>
              <Print img={img2} w={760} h={560} rot={-rot} fit={fit} pos={pos} />
            </div>
          ) : null}
        </AbsoluteFill>
        {tag ? <div style={{ position: "absolute", left: 120, bottom: 110 }}><Tag text={tag} p={pTag} /></div> : null}
        <Credit text={credit} />
      </AbsoluteFill>
    );
  }

  // full-bleed
  const [fx, fy] = focus;
  const s0 = move === "out" ? 1.28 : 1.06;
  const s1 = move === "out" ? 1.06 : 1.28;
  const s = interpolate(t, [0, 1], [s0, s1]);
  const ox = (0.5 - fx) * (s - 1) * 1920;
  const oy = (0.5 - fy) * (s - 1) * 1080;
  const ringP = useP(10, 26);
  return (
    <AbsoluteFill style={{ background: COLOR.ink, overflow: "hidden" }}>
      <AbsoluteFill style={{ transform: `translate(${ox}px, ${oy}px) scale(${s})` }}>
        <Img src={src(img)} style={{ width: "100%", height: "100%", objectFit: fit || "cover", objectPosition: pos || "50% 50%" }} />
        {ring ? (
          <div style={{ position: "absolute", left: `${ring[0] * 100}%`, top: `${ring[1] * 100}%`, width: ring[2] * 1920, height: ring[2] * 1920, marginLeft: -ring[2] * 960, marginTop: -ring[2] * 960,
            border: `6px solid ${COLOR.marker}`, borderRadius: "50%", transform: `scale(${0.6 + 0.4 * ringP}) rotate(${ringP * 40}deg)`, opacity: ringP, boxShadow: "0 0 30px rgba(0,0,0,0.5)" }} />
        ) : null}
      </AbsoluteFill>
      <AbsoluteFill style={{ background: "linear-gradient(0deg, rgba(13,13,11,0.75) 0%, rgba(13,13,11,0) 38%), linear-gradient(90deg, rgba(13,13,11,0.55) 0%, rgba(13,13,11,0) 45%)" }} />
      {kicker || title ? (
        <div style={{ position: "absolute", left: 120, bottom: 150, maxWidth: 1300 }}>
          {kicker ? <Kicker text={kicker} p={pTitle} /> : null}
          {title ? <div style={{ fontFamily: FONT.display, fontWeight: 900, fontSize: 104, lineHeight: 1.0, color: COLOR.text, marginTop: 14, opacity: pTitle, transform: `translateY(${(1 - pTitle) * 30}px)`, textShadow: "0 4px 30px rgba(0,0,0,0.6)" }}>{title}</div> : null}
        </div>
      ) : null}
      {tag ? <div style={{ position: "absolute", left: 120, bottom: 110 }}><Tag text={tag} p={pTag} /></div> : null}
      <Credit text={credit} />
    </AbsoluteFill>
  );
};
