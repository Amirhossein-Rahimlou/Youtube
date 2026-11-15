import React from "react";
import { Composition } from "remotion";
import { Video, VideoProps } from "./Video";

const FPS = 30;

export const Root: React.FC = () => (
  <Composition
    id="Video"
    component={Video}
    fps={FPS}
    width={1920}
    height={1080}
    durationInFrames={FPS * 10}
    defaultProps={{ duration: 10, audio: null, scenes: [], words: [] } as VideoProps}
    calculateMetadata={({ props }) => ({
      durationInFrames: Math.max(1, Math.ceil(props.duration * FPS)),
    })}
  />
);
