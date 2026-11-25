import React from "react";
import { AbsoluteFill, Audio, Img, interpolate, Sequence, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { COLOR, EASE, FONT, LOOK } from "./tokens";
import { GRADE } from "./look";
import { clamp } from "./lib";
import { Photo } from "./shots/Photo";
import { Clip } from "./shots/Clip";
import { Number } from "./shots/Number";
import { Kinetic } from "./shots/Kinetic";
import { Headline } from "./shots/Headline";
import { Docket } from "./shots/Docket";
import { Ledger } from "./shots/Ledger";
import { Chapter } from "./shots/Chapter";
import { Line } from "./shots/Line";
import { Bars } from "./shots/Bars";
import { UsMap } from "./shots/Map";
import { Logo } from "./shots/Logo";
import { Timeline } from "./shots/Timeline";
import { Quote } from "./shots/Quote";
import { EndCard } from "./shots/EndCard";
import { Plan } from "./shots/Plan";
import { Scene3D } from "./shots/Scene3D";

export const KINDS: Record<string, React.FC<any>> = {
  photo: Photo, clip: Clip, number: Number, kinetic: Kinetic, headline: Headline, docket: Docket, ledger: Ledger,
  chapter: Chapter, line: Line, bars: Bars, map: UsMap, logo: Logo, timeline: Timeline, quote: Quote, endcard: EndCard, plan: Plan, scene3d: Scene3D,
};

export type Shot = { id: string; from: number; to: number; kind: string; props: any; in?: string };
export type Sfx = { id: string; at: number; vol: number; len?: number; v?: number; rate?: number };
// Music cue (prepare_film.mjs): gain = level under speech, cap = loudest allowed (voice - 6 LU), fin/fout = crossfade
// seconds in and out, offset = where in the song to start (music.py picks the calm part, the peak, or back-times the end).
export type Cue = { track: string; from: number; to: number; gain: number; cap?: number; fin?: number; fout?: number; offset?: number; role?: string };
export type Stamp = { from: number; to: number; label: string; sub?: string };
export type FilmProps = { duration: number; voice: string | null; shots: Shot[]; sfx: Sfx[]; music: Cue[]; duck: number[]; drops: number[]; clock?: Stamp[] };
// Vertical Short (docs/22): word captions and the on-mute hook line, written by prepare_film.mjs for a short.
export type Caption = { t: string; from: number; to: number; hi?: boolean };
export type ShortProps = FilmProps & { captions: Caption[]; hook?: { text: string; to: number } | null };

// Story clock (Minute Zero signature, shots.json "clock"): the time of day / date of the story, top left,
// over every shot except chapter cards and the end screen. A new stamp types itself in.
export const Clock: React.FC<{ stamps: Stamp[]; shots: Shot[] }> = ({ stamps, shots }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = f / fps;
  const st = stamps.find((c) => t >= c.from && t < c.to);
  const shot = shots.find((x) => t >= x.from && t < x.to);
  if (!st || !shot || shot.kind === "chapter" || shot.kind === "endcard" || shot.kind === "timeline") return null; // timeline has its own title top-left
  const k = (t - st.from) * fps;
  const chars = Math.floor(interpolate(k, [0, 14], [0, st.label.length], clamp));
  const o = interpolate(k, [0, 6], [0, 1], { ...clamp, easing: EASE.out });
  const blink = Math.floor(f / 15) % 2 === 0;
  return (
    <div style={{ position: "absolute", left: 72, top: 60, opacity: o, textShadow: "0 2px 10px rgba(0,0,0,0.85)" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
        <div style={{ width: 16, height: 16, background: COLOR.red, opacity: blink ? 1 : 0.25 }} />
        <div style={{ fontFamily: FONT.mono, fontWeight: 700, fontSize: 54, color: COLOR.marker, letterSpacing: 2 }}>{st.label.slice(0, chars)}</div>
      </div>
      {st.sub ? <div style={{ fontFamily: FONT.label, fontWeight: 700, fontSize: 24, color: COLOR.text, letterSpacing: 5, marginLeft: 32, marginTop: 4, textTransform: "uppercase" }}>{st.sub}</div> : null}
    </div>
  );
};

// Incoming-shot transition. Every shot change is either a hard cut on the beat or one of these.
export const Enter: React.FC<{ type?: string; children: React.ReactNode }> = ({ type = "cut", children }) => {
  const f = useCurrentFrame();
  if (type === "whip" || type === "whipL") {
    const dir = type === "whipL" ? -1 : 1;
    const x = interpolate(f, [0, 8], [1920 * dir, 0], { ...clamp, easing: (t) => 1 - Math.pow(1 - t, 3) });
    const blur = interpolate(f, [0, 8], [28, 0], clamp);
    return <AbsoluteFill style={{ transform: `translateX(${x}px)`, filter: blur > 0.5 ? `blur(${blur}px)` : undefined }}>{children}</AbsoluteFill>;
  }
  if (type === "zoom") {
    const s = interpolate(f, [0, 9], [1.9, 1], { ...clamp, easing: (t) => 1 - Math.pow(1 - t, 3) });
    const blur = interpolate(f, [0, 9], [22, 0], clamp);
    return <AbsoluteFill style={{ transform: `scale(${s})`, filter: blur > 0.5 ? `blur(${blur}px)` : undefined }}>{children}</AbsoluteFill>;
  }
  if (type === "push") {
    const y = interpolate(f, [0, 10], [1080, 0], { ...clamp, easing: (t) => 1 - Math.pow(1 - t, 4) });
    return <AbsoluteFill style={{ transform: `translateY(${y}px)` }}>{children}</AbsoluteFill>;
  }
  if (type === "flash") {
    const o = interpolate(f, [0, 2, 7], [1, 0.9, 0], clamp);
    return <AbsoluteFill>{children}<AbsoluteFill style={{ background: COLOR.flash, opacity: o }} /></AbsoluteFill>;
  }
  if (type === "dip") {
    const o = interpolate(f, [0, 12], [1, 0], clamp);
    return <AbsoluteFill>{children}<AbsoluteFill style={{ background: COLOR.ink, opacity: o }} /></AbsoluteFill>;
  }
  return <AbsoluteFill>{children}</AbsoluteFill>;
};

// Film grain (pre-rendered noise frames, 12 fps) + vignette over everything: unifies photos, footage and graphics.
export const Texture: React.FC = () => {
  const f = useCurrentFrame();
  const k = Math.floor(f / 2.5) % 6;
  return (
    <>
      <AbsoluteFill style={{ mixBlendMode: "overlay", opacity: 0.22 }}>
        <Img src={staticFile(`tex/grain${k}.png`)} style={{ width: "100%", height: "100%" }} />
      </AbsoluteFill>
      <AbsoluteFill style={{ background: "radial-gradient(ellipse at 50% 50%, rgba(0,0,0,0) 55%, rgba(0,0,0,0.42) 100%)" }} />
    </>
  );
};

// One music cue. Gain comes from the cue's own whole frame (useCurrentFrame), not from the frame Remotion hands the
// volume callback: with `loop` that frame restarts at every loop and can be fractional, which indexed the duck curve
// with a non-integer (NaN volume, render aborted at frame 14137 of 001-gardner-heist) and would re-fade each loop.
export const MusicCue: React.FC<{ c: Cue; from: number; len: number; duck: number[] }> = ({ c, from, len, duck }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const k = from + f;
  const g = k >= 0 && k < duck.length && isFinite(duck[k]) ? duck[k] : 1;
  const fade = Math.min(1, f / (fps * (c.fin ?? 1.2)), (len - f) / (fps * (c.fout ?? 1.2)));
  const raw = Math.max(0, Math.min(c.cap ?? 1, (c.gain ?? 1) * g) * fade);
  const v = isFinite(raw) ? raw : 0;
  return <Audio src={staticFile(`music/${c.track}.mp3`)} loop trimBefore={Math.round((c.offset ?? 0) * fps)} volume={() => v} />;
};

export const Film: React.FC<FilmProps> = ({ voice, shots, sfx, music, duck, clock }) => {
  const { fps } = useVideoConfig();
  const grade = GRADE[LOOK.grade];
  return (
    <AbsoluteFill style={{ background: COLOR.ink }}>
      {shots.map((s) => {
        const from = Math.round(s.from * fps);
        const dur = Math.max(1, Math.round(s.to * fps) - from);
        const K = KINDS[s.kind];
        return (
          <Sequence key={s.id} from={from} durationInFrames={dur} name={`${s.id} ${s.kind}`}>
            <Enter type={s.in}>
              {K ? (grade && (s.kind === "photo" || s.kind === "clip")
                ? <AbsoluteFill style={{ filter: grade }}><K {...s.props} dur={dur} /></AbsoluteFill>
                : <K {...s.props} dur={dur} />) : null}
            </Enter>
          </Sequence>
        );
      })}
      <Texture />
      {clock && clock.length ? <Clock stamps={clock} shots={shots} /> : null}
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
