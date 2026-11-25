import React from "react";
import { Composition } from "remotion";
import { Film, FilmProps } from "./film/Film";
import { Thumb, ThumbProps } from "./film/Thumb";
import { Short } from "./film/Short";
import { ShortProps } from "./film/Film";

const FPS = 30;

export const Root: React.FC = () => (
  <>
  <Composition
    id="Film"
    component={Film}
    fps={FPS}
    width={1920}
    height={1080}
    durationInFrames={FPS * 10}
    defaultProps={{ duration: 10, voice: null, shots: [], sfx: [], music: [], duck: [], drops: [] } as FilmProps}
    calculateMetadata={({ props }) => ({ durationInFrames: Math.max(1, Math.ceil(props.duration * FPS)) })}
  />
  {/* Vertical Short (docs/22): same shots, sound and props as Film plus captions and the hook line */}
  <Composition
    id="Short"
    component={Short}
    fps={FPS}
    width={1080}
    height={1920}
    durationInFrames={FPS * 10}
    defaultProps={{ duration: 10, voice: null, shots: [], sfx: [], music: [], duck: [], drops: [], captions: [], hook: null } as ShortProps}
    calculateMetadata={({ props }) => ({ durationInFrames: Math.max(1, Math.ceil(props.duration * FPS)) })}
  />
  <Composition id="Thumb" component={Thumb} fps={FPS} width={1280} height={720} durationInFrames={1}
    defaultProps={{ hero: { img: "test.jpg", kind: "photo" }, lines: [{ t: "$14B", c: "marker" }, { t: "GONE", c: "text" }] } as ThumbProps} />
  </>
);
