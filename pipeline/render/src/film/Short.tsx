import React from "react";
import { AbsoluteFill, Audio, interpolate, Sequence, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { COLOR, EASE, FONT } from "./tokens";
import { GRADE, LOOK } from "./look";
import { clamp } from "./lib";
import { Clock, Enter, KINDS, MusicCue, Shot, ShortProps, Texture } from "./Film";

// Vertical Short, 1080x1920 (docs/22). Every shot kind of the long-form Film is reused on a 1920x1080 stage:
//  - "cover": real pictures (photo, clip, scene3d, map) fill the whole vertical frame; the stage is scaled to the
//    frame height and cropped around props.vx (0..1, default the photo focus or the centre). Real footage full
//    screen is what makes the big documentary Shorts channels look filmed, not generated.
//  - "card": graphics (numbers, ledgers, charts, documents) sit large in the upper middle on the channel's ink,
//    cropped a little at the sides, so captions never cover them.
// Safe zones (YouTube Shorts UI): top 220 px (search bar), right 140 px (buttons), bottom 420 px (title, channel).
// Captions sit at 60-70 % of the height, the hook line under the top bar. Nothing important outside these zones.
export const SW = 1080;
export const SH = 1920;
const COVER = new Set(["photo", "clip", "scene3d", "map"]);
const CARD_SCALE = 0.8; // stage 1536 x 864, 228 px cropped each side (graphics keep their content in the middle)
const CARD_TOP = 300;
// Graphics that use the whole 16:9 width (quotes, timelines, charts, tables) keep all of it: cropping cut the quote
// text on the first test render (2026-11-25). A shot can still set props.zoom.
const CARD_ZOOM: Record<string, number> = { logo: 0.7, quote: 0.5625, timeline: 0.5625, line: 0.6, bars: 0.6, ledger: 0.6, headline: 0.6, plan: 0.6 };
export const CAPTION_Y = 1250; // top of the caption block (65 %), under the card graphics (end 1164)

const Stage: React.FC<{ s: Shot; dur: number }> = ({ s, dur }) => {
  const K = KINDS[s.kind];
  if (!K) return null;
  const p = s.props || {};
  const frame = p.frame || (COVER.has(s.kind) ? "cover" : "card");
  const grade = GRADE[LOOK.grade];
  const body = grade && (s.kind === "photo" || s.kind === "clip")
    ? <AbsoluteFill style={{ filter: grade }}><K {...p} dur={dur} /></AbsoluteFill>
    : <K {...p} dur={dur} />;
  if (frame === "cover") {
    const k = SH / 1080; // 1.778: stage 3413 x 1920
    const vx = typeof p.vx === "number" ? p.vx : Array.isArray(p.focus) ? p.focus[0] : 0.5;
    const x = -(1920 * k - SW) * Math.min(1, Math.max(0, vx));
    return (
      <AbsoluteFill style={{ overflow: "hidden" }}>
        <div style={{ position: "absolute", left: x, top: 0, width: 1920, height: 1080, transform: `scale(${k})`, transformOrigin: "0 0" }}>{body}</div>
      </AbsoluteFill>
    );
  }
  const k = p.zoom || CARD_ZOOM[s.kind] || CARD_SCALE;
  // props.cx (0..1) pans a zoomed card sideways, e.g. a quote at zoom 1 shows only its text (the face is the shot before).
  const left = (SW - 1920 * k) * (typeof p.cx === "number" ? Math.min(1, Math.max(0, p.cx)) : 0.5);
  const top = p.top ?? CARD_TOP + (1080 * CARD_SCALE - 1080 * k) / 2; // smaller cards stay centred on the same band
  return (
    <AbsoluteFill style={{ background: `linear-gradient(180deg, ${COLOR.ink} 0%, ${COLOR.ink2} 55%, ${COLOR.ink} 100%)`, overflow: "hidden" }}>
      <div style={{ position: "absolute", left, top, width: 1920, height: 1080, transform: `scale(${k})`, transformOrigin: "0 0", boxShadow: "0 40px 90px rgba(0,0,0,0.55)" }}>{body}</div>
    </AbsoluteFill>
  );
};

// Word captions: 1-3 words at a time, the channel's label font, heavy weight, ink stroke; numbers and the words the
// script marks with *stars* in the accent colour. Pop in over 4 frames, no bounce, no emoji (big documentary Shorts
// channels, not the TikTok template look).
const Captions: React.FC<{ caps: ShortProps["captions"] }> = ({ caps }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = f / fps;
  const c = caps.find((x) => t >= x.from && t < x.to);
  if (!c) return null;
  const k = (t - c.from) * fps;
  const s = interpolate(k, [0, 4], [0.86, 1], { ...clamp, easing: EASE.out });
  const o = interpolate(k, [0, 3], [0, 1], clamp);
  return (
    <div style={{ position: "absolute", left: 70, right: 150, top: CAPTION_Y, display: "flex", justifyContent: "center", opacity: o, transform: `scale(${s})` }}>
      <div style={{
        fontFamily: FONT.label, fontWeight: 900, fontSize: 92, lineHeight: 1.04, textAlign: "center", textTransform: "uppercase",
        letterSpacing: 1, color: c.hi ? COLOR.marker : COLOR.text, WebkitTextStroke: `10px ${COLOR.ink}`, paintOrder: "stroke fill",
        textShadow: "0 6px 24px rgba(0,0,0,0.6)",
      }}>{c.t}</div>
    </div>
  );
};

// The hook line: what the Short is about, readable on mute (3-7 words), under the top UI bar for the first seconds.
const Hook: React.FC<{ text: string; to: number }> = ({ text, to }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const end = to * fps;
  const o = interpolate(f, [0, 3, end - 6, end], [0, 1, 1, 0], clamp);
  return (
    <div style={{ position: "absolute", left: 70, right: 150, top: 230, display: "flex", justifyContent: "center", opacity: o }}>
      <div style={{ background: COLOR.marker, color: COLOR.textInk, fontFamily: FONT.label, fontWeight: 900, fontSize: 58, lineHeight: 1.1,
        padding: "14px 26px", textAlign: "center", textTransform: "uppercase", boxShadow: "0 14px 40px rgba(0,0,0,0.5)" }}>{text}</div>
    </div>
  );
};

export const Short: React.FC<ShortProps> = ({ voice, shots, sfx, music, duck, clock, captions, hook }) => {
  const { fps } = useVideoConfig();
  return (
    <AbsoluteFill style={{ background: COLOR.ink }}>
      {shots.map((s) => {
        const from = Math.round(s.from * fps);
        const dur = Math.max(1, Math.round(s.to * fps) - from);
        return (
          <Sequence key={s.id} from={from} durationInFrames={dur} name={`${s.id} ${s.kind}`}>
            <Enter type={s.in}><Stage s={s} dur={dur} /></Enter>
          </Sequence>
        );
      })}
      <Texture />
      {/* readability band behind the captions, soft so it never reads as a box */}
      <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(0,0,0,0) 52%, rgba(0,0,0,0.38) 62%, rgba(0,0,0,0.38) 72%, rgba(0,0,0,0) 82%)" }} />
      {clock && clock.length ? <AbsoluteFill style={{ transform: "translate(-10px, 200px) scale(0.8)", transformOrigin: "0 0" }}><Clock stamps={clock} shots={shots} /></AbsoluteFill> : null}
      {hook && hook.text ? <Hook text={hook.text} to={hook.to} /> : null}
      <Captions caps={captions || []} />
      {voice ? <Audio src={staticFile(voice)} /> : null}
      {music.map((c, i) => {
        const from = Math.round(c.from * fps);
        const len = Math.max(1, Math.round(c.to * fps) - from);
        return (
          <Sequence key={`m${i}`} from={from} durationInFrames={len} name={`music ${c.track}`}>
            <MusicCue c={c} from={from} len={len} duck={duck} />
          </Sequence>
        );
      })}
      {sfx.map((s, i) => (
        <Sequence key={`x${i}`} from={Math.max(0, Math.round(s.at * fps))} durationInFrames={Math.max(1, Math.ceil(((s.len ?? 1) / (s.rate ?? 1)) * fps))} name={`sfx ${s.id}`}>
          <Audio src={staticFile(s.v === undefined ? `sfx/${s.id}.mp3` : `sfx/${s.id}-${s.v}.mp3`)} volume={s.vol} playbackRate={s.rate ?? 1} />
        </Sequence>
      ))}
    </AbsoluteFill>
  );
};
