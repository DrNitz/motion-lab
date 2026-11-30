import React from 'react';

const INK = '#1D1D24';
const SKIN = '#D9A077';
const CLOTH = '#F7F5F0';
const GOLD = '#D4AF37';

export type BeatName = 'idle' | 'point' | 'wave' | 'dance' | 'celebrate';

const BASE: Record<string, [number, number]> = {
  head: [960, 300],
  torso: [960, 505],
  pelvis: [960, 625],
  armL: [880, 490],
  armR: [1040, 490],
  handL: [880, 570],
  handR: [1040, 570],
  legL: [910, 770],
  legR: [1010, 770],
  footL: [900, 870],
  footR: [1020, 870],
};

function transform(name: string, beat: BeatName, t: number): string {
  const base = BASE[name] ?? [960, 540];
  let x = base[0];
  let y = base[1];
  let r = 0;
  const sw = Math.sin(t * 5.2);
  const bo = Math.abs(sw);
  const wave = Math.sin(t * 7.5);

  switch (beat) {
    case 'point':
      if (name === 'head') { x += 8; y -= 4; }
      if (name === 'torso') { x += 6; r = 6; }
      if (name === 'armR') { r = -72; x += 10; }
      if (name === 'handR') { x += 96; y -= 70; }
      break;
    case 'wave':
      if (name === 'head') { x -= 4; y -= 2; r = 5; }
      if (name === 'torso') { r = -3; }
      if (name === 'armR') { r = -140 + wave * 16; }
      if (name === 'handR') { x += 40 + wave * 18; y -= 90; }
      break;
    case 'dance':
      if (name === 'head') { x += sw * 8; y -= bo * 10; r = sw * 7; }
      if (name === 'torso') { x += sw * 8; y -= bo * 8; r = -sw * 6; }
      if (name === 'armL') { r = 150 + sw * 12; }
      if (name === 'armR') { r = -150 + sw * 12; }
      if (name === 'handL') { x -= sw * 20; y -= bo * 20; }
      if (name === 'handR') { x += sw * 20; y -= bo * 20; }
      if (name.startsWith('leg') || name.startsWith('foot')) { y -= bo * 6; }
      break;
    case 'celebrate':
      if (name === 'head' || name === 'torso') { y -= bo * 11; }
      if (name === 'armL') { r = 160; }
      if (name === 'armR') { r = -160; }
      if (name === 'handL' || name === 'handR') { y -= bo * 18; }
      if (name.startsWith('leg') || name.startsWith('foot')) { y -= bo * 4; }
      break;
    default: {
      const breath = Math.sin(t * 2.3);
      if (name === 'head') { y -= breath * 2; }
      if (name === 'torso') { y -= breath * 1.5; }
    }
  }
  return `translate(${x.toFixed(2)} ${y.toFixed(2)}) rotate(${r.toFixed(2)})`;
}

export const Character: React.FC<{beat: BeatName; frame: number}> = ({beat, frame}) => {
  const t = frame / 30;
  const g = (name: string) => ({transform: transform(name, beat, t)});

  return (
    <svg viewBox="0 0 1920 1080" width={1920} height={1080} style={{position: 'absolute', inset: 0}}>
      <g {...g('legL')}><rect x={-10} y={-95} width={20} height={190} fill={INK}/></g>
      <g {...g('legR')}><rect x={-10} y={-95} width={20} height={190} fill={INK}/></g>
      <g {...g('footL')}><ellipse rx={29} ry={11} fill={CLOTH}/></g>
      <g {...g('footR')}><ellipse rx={29} ry={11} fill={CLOTH}/></g>

      <g {...g('armL')}><rect x={-9} y={-75} width={18} height={150} fill={INK}/></g>
      <g {...g('handL')}><ellipse rx={15} ry={12} fill={SKIN}/></g>

      <g {...g('torso')}><rect x={-52} y={-95} width={104} height={190} fill={SKIN}/></g>
      <g {...g('pelvis')}><ellipse rx={66} ry={29} fill={CLOTH}/>
        <rect x={-66} y={-8} width={132} height={10} fill={GOLD}/></g>

      <g {...g('head')}>
        <circle r={60} fill={SKIN}/>
        <polygon points="-50,-40 -22,-80 -6,-48" fill={INK}/>
        <polygon points="-12,-52 16,-84 30,-44" fill={INK}/>
        <polygon points="20,-46 52,-72 50,-34" fill={INK}/>
        <circle cx={-34} cy={-8} r={6} fill={INK}/>
        <circle cx={34} cy={-8} r={6} fill={INK}/>
        <ellipse cy={30} rx={19} ry={8} fill={INK}/>
      </g>

      <g {...g('armR')}><rect x={-9} y={-75} width={18} height={150} fill={INK}/></g>
      <g {...g('handR')}><ellipse rx={15} ry={12} fill={SKIN}/></g>
    </svg>
  );
};
