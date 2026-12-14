import React, {useLayoutEffect, useRef} from 'react';
import {AbsoluteFill, Easing, Img, interpolate, random, spring, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {geoOrthographic, geoPath} from 'd3-geo';
import {feature} from 'topojson-client';
import atlas from 'world-atlas/land-110m.json';
import {VerticalTicker} from '../sources/local/remotion-3d-ticker/assets/VerticalTicker.tsx';
import {VinylPlayer} from '../sources/local/remotion-vinyl-player/assets/VinylPlayer.tsx';
import {FisheyeStill} from './account-wall/FisheyeStill.jsx';
import {createMarket} from 'portrait:market';

const paper='#f1e7d7';
const fit={width:'100%',height:'100%',objectFit:'cover'};
const centered={alignItems:'center',justifyContent:'center'};
const progress=(f,a,b)=>interpolate(f,[a,b],[0,1],{extrapolateLeft:'clamp',extrapolateRight:'clamp'});
const svgFrame={width:'100%',height:'100%',viewBox:'0 0 600 800'};
const plates=['rain','moon','night','tape','radio','ocean','window','film'];

export function Gallery({items=plates.map(name=>staticFile('wall/'+name+'.png')),period=8}) {
  return <VerticalTicker columns={[0,1,2].map(i=>({items:[...items.slice(i*2),...items.slice(0,i*2)],durationInSeconds:period+i,direction:i%2?1:-1}))}/>;
}
export function RecordPlayer({coverUrl=staticFile('wall/night.png'),...props}) {
  return <VinylPlayer coverUrl={coverUrl} scale={1.65} {...props}/>;
}
export function Fisheye({src='wall/full.jpg',focus=[655/1080,695/847],strength=.76}) {
  const f=useCurrentFrame(),t=Easing.inOut(Easing.cubic)(progress(f,4,72));
  return <AbsoluteFill style={{...centered,background:'#12171b'}}><div style={{width:'94%',aspectRatio:'1080/847',borderRadius:36,overflow:'hidden'}}>
    <FisheyeStill src={src} focus={focus} strength={strength} amount={t} reframe={t} outline={progress(f,51,78)} cropHeight={847}/>
  </div></AbsoluteFill>;
}
export function Spotlight({text='LIGHT',angle=58}) {
  const f=useCurrentFrame(),a=-angle*Math.cos(f*Math.PI/38);
  const label=<text x="300" y="430" textAnchor="middle" dominantBaseline="middle" fontFamily="monospace" fontSize="107" fontWeight="800" letterSpacing="-5">{text}</text>;
  return <svg {...svgFrame} style={{background:'#111'}}><defs>
    <filter id="halo"><feGaussianBlur stdDeviation="7"/></filter>
    <mask id="beam"><g transform={`rotate(${a} 300 238)`}><path fill="white" transform="translate(-100 106) translate(400 267) scale(1.8) translate(-400 -267)" d="m383,275.25l-29.1,37.09c-1.06,1.34-.1,3.31,1.61,3.31h88.99c1.71,0,2.67-1.97,1.61-3.31l-29.1-37.09c-8.65-11.03-25.35-11.03-34,0Z"/></g></mask>
    </defs><g fill="#242424">{label}</g><g mask="url(#beam)" fill="#fff"><g filter="url(#halo)">{label}</g>{label}</g></svg>;
}
export function ColorReveal({src=staticFile('portrait/lake.webp'),sweepFrames=65}) {
  const f=useCurrentFrame(),t=Easing.inOut(Easing.cubic)(progress(f,0,sweepFrames)),edge=t*120-10;
  return <AbsoluteFill style={{overflow:'hidden',background:'#3f5159'}}><AbsoluteFill style={{transform:`scale(${1.12-.12*t}) rotate(${(1-t)*-3}deg)`}}>
    <Img src={src} style={{...fit,filter:`grayscale(1) blur(${(1-t)*4}px)`}}/>
    <AbsoluteFill style={{maskImage:`linear-gradient(90deg,#000 ${edge-8}%,transparent ${edge+8}%)`}}><Img src={src} style={fit}/></AbsoluteFill>
  </AbsoluteFill></AbsoluteFill>;
}
export function LogoReveal({ink='#162732',accent='#b38352'}) {
  const f=useCurrentFrame(),draw=(d)=>({pathLength:1,strokeDasharray:1,strokeDashoffset:1-Easing.out(Easing.cubic)(progress(f,d,d+34))});
  return <svg {...svgFrame} style={{background:'white'}}><g fill="none" strokeLinecap="round">
    <path d="M230 375 Q298 221 372 375" stroke={accent} strokeWidth="18" {...draw(5)}/>
    <path d="M83 433 Q298 344 515 433 Q302 407 83 433Z" stroke={ink} fill={ink} fillOpacity={progress(f,28,50)} strokeWidth="6" {...draw(16)}/>
    <path d="M238 453 Q301 466 364 453" stroke={ink} strokeWidth="7" {...draw(30)}/>
  </g></svg>;
}
export function BrandLaunch({product=staticFile('portrait/burger.png'),logo=staticFile('portrait/brand-mark.png')}) {
  const f=useCurrentFrame(),cuts=[0,18,63,90,110,146,180],index=cuts.findIndex((n,i)=>f>=n&&f<cuts[i+1]);
  const k=Math.max(0,index),local=f-cuts[k],inset=spring({fps:30,frame:local,config:{damping:15,stiffness:145}});
  const colors=[paper,'#ca2904',paper,'#cb2907','#462318',paper],texts=['','FLAME GRILLED.','DOUBLE IT.','BIG.','TASTE THE FIRE.',''];
  const bookend=k===0||k===5;
  return <AbsoluteFill style={{...centered,background:colors[k],color:k===2?'#bb310f':'#fff1d7',overflow:'hidden',fontFamily:'Arial Black,Arial,sans-serif'}}>
    {bookend?<Img src={logo} style={{width:'24%',transform:`scale(${.76+.24*inset})`}}/>:<>
      {k!==3&&<Img src={product} style={{width:'91%',objectFit:'contain',transform:`translateX(${(1-inset)*66}%) rotate(${(1-inset)*-9}deg)`}}/>}
      <div style={{position:'absolute',top:k===3?'43%':k===4?'71%':'18%',fontSize:k===3?180:84,fontWeight:950,letterSpacing:'-.065em',transform:`scale(${.9+.1*inset})`}}>{texts[k]}</div>
    </>}
  </AbsoluteFill>;
}
export function Bounce({color='#f18e41'}) {
  const f=useCurrentFrame()%120,t=f/120;
  const arc=Math.abs(Math.sin(t*2*Math.PI))*(t<.5?1:.64),impact=Math.exp(-Math.pow(Math.min(t,Math.abs(t-.5),1-t)*34,2));
  const x=104+392*t,y=571-313*arc;
  return <svg {...svgFrame} style={{background:'#1e2934'}}>
    <path d="M60 612H540" stroke="#8c9fa8" strokeWidth="2"/>
    <ellipse cx={x} cy="606" rx={40-18*arc} ry={7-3*arc} fill="#111820"/>
    <g transform={`translate(${x} ${y}) scale(${1+.27*impact} ${1-.23*impact})`}>
      <circle r="36" fill={color}/><circle cx="-11" cy="-12" r="7" fill="#fff0ce"/>
    </g></svg>;
}
const particles=Array.from({length:1700},(_,i)=>[random('phi'+i)*Math.PI*2,random('phase'+i)*Math.PI*2,random('r'+i)]);
export function Chladni({cycles=3,ink='#d1cdd0'}) {
  const f=useCurrentFrame(),ref=useRef(null);
  useLayoutEffect(()=>{
    const ctx=ref.current.getContext('2d');ctx.fillStyle='#050608';ctx.fillRect(0,0,600,800);ctx.fillStyle=ink;
    const time=f/48;
    for(const [a,b,r] of particles){
      const radius=(.54+.3*Math.cos(cycles*a+.45*Math.sin(time))+.13*Math.sin(4*b-time))*(.72+.28*r);
      const x=radius*Math.cos(a),y=radius*Math.sin(a),z=.35*Math.sin(cycles*a+b+time);
      const xx=x*Math.cos(time*.35)+z*Math.sin(time*.35);
      ctx.globalAlpha=.12+r*.6;ctx.fillRect(300+xx*232,400+(y*.8+z*.34)*232,.8+r,1.15+r);
    }
    ctx.globalAlpha=1;
  },[f,cycles,ink]);
  return <canvas ref={ref} width={600} height={800} style={fit}/>;
}
export function Curtain({src=staticFile('portrait/curtain-print.webp'),pleats=9}) {
  const f=useCurrentFrame(),t=f/120;
  return <svg {...svgFrame} style={{background:'#f3f4f5'}}><defs><image id="print" href={src} width="600" height="800" preserveAspectRatio="none"/></defs>
    {Array.from({length:80},(_,i)=>{
      const x=i*7.5,wave=Math.sin(i/80*pleats*Math.PI*2+t*4.1),pull=Math.sin(t*Math.PI*2)*.45+.55;
      const dx=wave*(9+12*pull),dy=(Math.sin(i/80*6+t*4)+1)*(9+26*pull);
      return <svg key={i} x={x+dx} y={dy-12} width="10" height="840" viewBox={`${x} 0 10 800`} preserveAspectRatio="none" overflow="hidden">
        <use href="#print"/><rect x={x} width="11" height="800" fill="#101b3c" opacity={(wave+1)*.115}/>
      </svg>;
    })}</svg>;
}
export function Perspective(){
  const ref=useRef(null),stage=useRef(null),f=useCurrentFrame(),{fps}=useVideoConfig();
  useLayoutEffect(()=>{stage.current=createMarket(ref.current,540,720);return ()=>{stage.current?.dispose();stage.current=null;};},[]);
  useLayoutEffect(()=>{stage.current?.render(f*1000/fps);},[f,fps]);
  return <canvas ref={ref} width={540} height={720} style={fit}/>;
}
const land=feature(atlas,atlas.objects.land);
export function EarthRoute({from=[116.4,39.9],to=[121.5,31.2],ocean='#1d4665'}) {
  const f=useCurrentFrame(),t=Easing.inOut(Easing.cubic)(progress(f,0,129));
  const lon=from[0]+(to[0]-from[0])*t,lat=from[1]+(to[1]-from[1])*t;
  const proj=geoOrthographic().rotate([-lon+22*(1-t),-lat+9*(1-t)]).scale(253+65*t).translate([300,402]);
  const path=geoPath(proj),point=proj([lon,lat]);
  return <svg {...svgFrame} style={{background:'#090e15'}}><defs><radialGradient id="air" cx=".36" cy=".26" r=".76"><stop offset="48%" stopColor="#fff" stopOpacity="0"/><stop offset="100%" stopColor="#091324" stopOpacity=".85"/></radialGradient></defs>
    <path d={path({type:'Sphere'})} fill={ocean}/><path d={path(land)} fill="#819679" stroke="#9cb291" strokeWidth=".8"/>
    <path d={path({type:'LineString',coordinates:[from,[lon,lat]]})} fill="none" stroke="#ffe3a3" strokeWidth="3"/>
    <path d={path({type:'Sphere'})} fill="url(#air)"/><circle cx={point[0]} cy={point[1]} r="4.5" fill="#fff2cb"/>
  </svg>;
}
export function Candles({count=45}) {
  const f=useCurrentFrame(),n=Math.max(4,Math.min(75,Math.round(count))),step=480/n;
  const price=i=>420-1.9*i-34*Math.sin(i*.36)-28*Math.cos(i*.16);
  return <svg {...svgFrame} style={{background:'#101923'}}><g fill="#d5dfeb" fontFamily="monospace"><text x="52" y="242" fontSize="26">蜡烛图示例</text></g>
    {[0,1,2,3,4,5].map(i=><path key={i} d={`M52 ${286+i*56}H550`} stroke="#283442"/>)}
    {Array.from({length:n},(_,i)=>{
      const t=progress(f,5+i*126/n,12+i*126/n),o=price(i),c=o+(price(i+1)-o)*t,x=60+i*step,col=c<o?'#56b9a6':'#df746e';
      return <g key={i} opacity={t}><path d={`M${x} ${Math.min(o,c)-10*t}V${Math.max(o,c)+14*t}`} stroke={col}/><rect x={x-step*.32} y={Math.min(o,c)} width={step*.64} height={Math.max(2,Math.abs(c-o))} fill={col}/></g>;
    })}</svg>;
}
export function Rectifier({cycles=2.5}) {
  const f=useCurrentFrame(),t=progress(f,14,150);
  const points=raw=>Array.from({length:180},(_,i)=>{const x=i/179,v=Math.sin(x*Math.PI*2*cycles-f/16);return [62+476*x,(raw?293:541)-(raw?v:Math.abs(v))*59].join(',');}).join(' ');
  return <svg {...svgFrame} style={{background:'#11282c'}}><g fontFamily="monospace" fontSize="27" fill="#d9ece2"><text x="60" y="177">交流输入</text><text x="60" y="445">整流输出</text></g>
    {[293,541].map(y=><path key={y} d={`M60 ${y}H540`} stroke="#66847e"/>)}
    <polyline points={points(true)} fill="none" stroke="#e3a870" strokeWidth="5"/>
    <polyline points={points(false)} fill="none" stroke="#96d0ae" strokeWidth="5" pathLength="1" strokeDasharray="1" strokeDashoffset={1-t}/>
  </svg>;
}
