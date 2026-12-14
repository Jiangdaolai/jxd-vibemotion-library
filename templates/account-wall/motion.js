// 从本项目第 5 版穿墙镜头提取的帧函数。坐标基准 1920×1080，原始每秒约 59.94 帧。
const real=["profile-star.jpg","profile-mofei.jpg","profile-ailo.jpg","profile-yu.jpg"];
const sample = name => name+".png";
export const hero = real[3];
export const wall = [
  {card: real[0],        x: -730, y: -220, z:  160, width: 450, roll: -5},
  {card: sample('tape'), x: -260, y:  274, z:  370, width: 360, roll:  8},
  {card: sample('film'), x: -265, y: -335, z: -210, width: 340, roll: -3},
  {card: real[2],        x:  220, y: -228, z: -365, width: 395, roll:  6},
  {card: sample('rain'), x:  455, y:  303, z: -135, width: 330, roll: -7},
  {card: sample('moon'), x:  650, y: -285, z:  250, width: 335, roll: -8},
  {card: real[1],        x:  855, y:  245, z:  448, width: 390, roll:  7},
  {card: sample('ocean'),x: 1140, y: -302, z: -150, width: 345, roll:  5},
  {card: sample('radio'),x: 1490, y: -192, z:  417, width: 390, roll: -9},
  {card: sample('slow'), x: 1600, y:  278, z: -220, width: 340, roll: -4},
  {card: sample('night'),x: 2030, y:  262, z:  280, width: 370, roll:  6},
  {card: sample('window'),x:2260, y: -292, z: -125, width: 355, roll: -4},
];
const mix = (a,b,t) => a+(b-a)*t;
const unit = (f,a,b) => Math.max(0, Math.min(1, (f-a)/(b-a)));
const smooth = t => t*t*(3-2*t);
const pulse = (f,center,width) => Math.exp(-.5*((f-center)/width)**2);

// 按实际的帧间距插值，穿过中间位置时保留速度；末端切线为零，便于读数。
function track(frame, marks, values) {
  if (frame <= marks[0]) return values[0];
  const end = marks.length - 1;
  if (frame >= marks[end]) return values[end];
  const right = marks.findIndex(mark => mark >= frame);
  const left = right - 1;
  const span = marks[right] - marks[left];
  const slope = i => i === end ? 0 : (values[i+1]-values[Math.max(0,i-1)]) /
    (marks[i+1]-marks[Math.max(0,i-1)]);
  const t = (frame-marks[left])/span;
  const blend = smooth(t);
  return mix(values[left], values[right], blend) +
    span*t*(1-t)*((1-t)*slope(left)-t*slope(right));
}
const travelFrames = [0, 85, 119, 145, 176, 206, 244];
const travel = [0, 390, 682, 1050, 1635, 1935, 2000];
const selectionFrame = 174;
const heroFrames = [0, 70, 117, 149, selectionFrame, 205, 236, 279];
const heroX = [1580, 1300, 1175, 1280, 1460, 1445, 1450, 1502];
const heroY = [257, 192, 205, 250, 339, 414, 544, 745];
const heroWidth = [236, 241, 245, 270, 325, 425, 565, 794];

export function wallPose(item, frame) {
  const truck = track(frame, travelFrames, travel);
  const rush = pulse(frame,140,13);
  const dolly = 133*smooth(unit(frame,75,187));
  const lens = 1250/(1250-item.z-dolly);
  const fromCenter = (item.x-truck)*lens;
  const leave = smooth(unit(frame,176,249));
  const side = item.x < 1850 ? -1 : 1;
  const near = item.z > 300;
  const impact = item.card === real[1] ? rush : 0;
  return {
    x:960 + fromCenter + side*760*leave,
    y:490 + item.y*lens + Math.sin((frame+item.x*.07)/71)*15 + Math.sign(item.y)*125*leave,
    width:item.width*lens*(1+.25*impact+.09*leave),
    yaw:-10-fromCenter*.008 + item.roll*.6 + 8*impact,
    pitch:-4+item.y*.012,
    roll:item.roll+5*impact-.0018*fromCenter,
    z:item.z/560, lock:0,
    opacity:(1-leave)*(near ? 1 : .80+.13*(item.z+365)/650),
    blur:near ? rush*1.15 : 0,
  };
}

export function selectedPose(frame) {
  const turn = smooth(unit(frame,selectionFrame,279));
  const press = pulse(frame,selectionFrame+2,3);
  return {
    x:track(frame,heroFrames,heroX), y:track(frame,heroFrames,heroY),
    width:track(frame,heroFrames,heroWidth)*(1-.045*press),
    yaw:mix(-15,0,turn), pitch:mix(6,0,turn), roll:mix(5,2,turn),
    z:mix(-.52,.96,smooth(unit(frame,151,188))), lock:turn, opacity:1,
    metricReframe:smooth(unit(frame,250,306)),
  };
}

