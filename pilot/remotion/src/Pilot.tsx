import React from 'react';
import {AbsoluteFill, useCurrentFrame} from 'remotion';
import script from '../../shared/script.json';
import {Character, type BeatName} from './Character';

const beats = script.beats as Array<{
  name: BeatName;
  duration: number;
  text: string;
  caption: string;
}>;

export const Pilot: React.FC = () => {
  const frame = useCurrentFrame();
  const t = frame / 30;

  let clock = 0;
  let beat = beats[0];
  let local = 0;
  for (const item of beats) {
    if (t < clock + item.duration) {
      beat = item;
      local = t - clock;
      break;
    }
    clock += item.duration;
  }

  return (
    <AbsoluteFill style={{backgroundColor: '#FDFDFC', fontFamily: 'DejaVu Sans, sans-serif'}}>
      <Character beat={beat.name} frame={frame} />
      <div style={{
        position: 'absolute', left: 120, top: 88, right: 120,
        fontSize: 64, color: '#202226', fontWeight: 700,
      }}>
        {beat.text}
      </div>
      <div style={{
        position: 'absolute', left: 120, top: 172, width: 90, height: 6,
        background: '#2B4C7E',
      }} />
      <div style={{
        position: 'absolute', left: 0, right: 0, bottom: 0, height: 120,
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        borderTop: '1px solid #DDE1E5', color: '#4C5560', fontSize: 34,
      }}>
        {beat.caption}
      </div>
      <div style={{
        position: 'absolute', right: 40, bottom: 132,
        fontSize: 22, color: '#9AA0A6',
      }}>
        {beat.name} · {local.toFixed(1)}s
      </div>
    </AbsoluteFill>
  );
};
