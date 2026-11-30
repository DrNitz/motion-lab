import React from 'react';
import {Composition} from 'remotion';
import {Pilot} from './Pilot';

export const Root: React.FC = () => (
  <Composition
    id="Pilot"
    component={Pilot}
    durationInFrames={300}
    fps={30}
    width={1920}
    height={1080}
  />
);
