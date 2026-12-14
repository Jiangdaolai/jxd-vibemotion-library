import React from 'react';
import {AbsoluteFill,interpolate,useCurrentFrame,useVideoConfig} from 'remotion';

// Three locally implemented studies of the corresponding shotcraft recipe text.
function Scene({step,style}){
  return <AbsoluteFill style={{justifyContent:'center',alignItems:'center',background:step?'#c0db99':'#193c37',color:step?'#1c4233':'#eff6e0',font:'bold 112px Microsoft YaHei',...style}}>
    <div style={{width:230,height:165,border:'2px solid currentColor',display:'grid',placeItems:'center'}}>{step?'◯':'▦'}</div>
  </AbsoluteFill>;
}
const clip={extrapolateLeft:'clamp',extrapolateRight:'clamp'};
export function DarkTravel(){
  const f=useCurrentFrame(),{durationInFrames:n}=useVideoConfig(),t=f/n;
  const back=interpolate(t,[.55,.83],[.45,1],clip);
  return <AbsoluteFill style={{background:'#07120e'}}><Scene step={1} style={{opacity:interpolate(t,[.55,.68],[0,1],clip),transform:'scale('+back+')'}}/><Scene step={0} style={{opacity:interpolate(t,[.36,.48],[1,0],clip),transform:'perspective(600px) translateZ('+interpolate(t,[.22,.5],[0,460],clip)+'px) translateX('+interpolate(t,[.22,.5],[0,-18],clip)+'%)'}}/></AbsoluteFill>;
}
export function FocusRelay(){
  const f=useCurrentFrame(),{durationInFrames:n}=useVideoConfig(),t=f/n;
  return <AbsoluteFill><Scene step={1} style={{filter:'blur('+interpolate(t,[.49,.72],[32,0],clip)+'px)'}}/><Scene step={0} style={{filter:'blur('+interpolate(t,[.27,.52],[0,32],clip)+'px)',opacity:interpolate(t,[.41,.56],[1,0],clip)}}/></AbsoluteFill>;
}
export function BlackIntertitle(){
  const f=useCurrentFrame(),{durationInFrames:n}=useVideoConfig(),t=f/n;
  return <AbsoluteFill style={{background:'#070b08'}}><Scene step={0} style={{opacity:interpolate(t,[.18,.34],[1,0],clip)}}/><AbsoluteFill style={{color:'#f1f5e8',justifyContent:'center',alignItems:'center',letterSpacing:7,font:'bold 72px Microsoft YaHei',opacity:interpolate(t,[.35,.38,.68,.76],[0,1,1,0],clip)}}>{'下一幕'.slice(0,Math.floor(interpolate(t,[.35,.46],[0,3],clip)))}</AbsoluteFill><Scene step={1} style={{opacity:interpolate(t,[.74,.87],[0,1],clip)}}/></AbsoluteFill>;
}
