import React from 'react';
import {AbsoluteFill, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import {FisheyeStill} from './FisheyeStill.jsx';
import {hero, selectedPose, wall, wallPose} from './motion.js';
import skins from './styles.json';

const clamp = {extrapolateLeft:'clamp', extrapolateRight:'clamp'};
const blend = (a,b,t) => a+(b-a)*t;
export const cues = [
  {id:'pass', frame:70, action:'前景掠过', query:'short whoosh pass by'},
  {id:'select', frame:87, action:'点选制动', query:'short mechanical click'},
  {id:'outline', frame:149, action:'描框收笔', query:'pencil short line'},
];
export function AccountWall({skin='grid', variant='original', tempo=1, accent, skinTokens, heroImage, faces, heading, headings, beatCues, durationSeconds, heroMetric=true}) {
  const f=useCurrentFrame();
  const {width,height,fps,durationInFrames}=useVideoConfig();
  const sourceFrame=Math.min(359, durationSeconds ? f*360/durationInFrames : f/fps*60000/1001*tempo);
  const caption=Array.isArray(beatCues) ? beatCues.find(c=>f/fps>=c.start&&f/fps<c.end)?.text : Array.isArray(headings)&&headings.length ? headings[Math.min(headings.length-1,Math.floor(sourceFrame/360*headings.length))] : heading;
  const neutral=variant==='geometry'&&skin==='neutral';
  const theme=neutral
    ? {bg:'#202020',ink:'#eeeeee',accent:'#d9d9d9',edge:'#808080',panel:'#505050',radius:0,shadow:'none',font:'sans-serif',texture:'none'}
    : {...(skins[skin]||skins.grid),...skinTokens};
  if(accent&&!neutral) theme.accent=accent;
  const chosen=selectedPose(sourceFrame);
  const cards=[...wall.map(c=>({image:c.card,pose:wallPose(c,sourceFrame)})),
    {image:hero,pose:chosen,selected:true}];
  const portrait=height>width;
  const outline=interpolate(sourceFrame,[284,299],[0,1],clamp);
  const project=(p,focus)=>{
    const w=p.width*width/1920*(portrait?1.18:1);
    const lock=focus?p.lock:0;
    return {w,x:blend(p.x*width/1920,width*(portrait?.52:.65),lock),
      y:blend(p.y*height/1080,height*(portrait?.57:.55),lock)};
  };
  const point=project(chosen,true);
  const arriving=interpolate(sourceFrame,[143,174],[0,1],clamp);
  return <AbsoluteFill style={{backgroundColor:theme.bg,color:theme.ink,fontFamily:theme.font,overflow:'hidden',
    backgroundImage:theme.texture,backgroundSize:theme.textureSize}}>
    {caption && !neutral && <div style={{position:'absolute',top:'6%',left:'6%',right:'6%',fontSize:width*.04,fontWeight:700}}>{caption}</div>}
    {cards.map(({image,pose,selected},i)=>{
      const {w,x,y}=project(pose,selected);
      const shadow=theme.shadow;
      const imageSrc=selected&&heroImage?heroImage:(faces?.[i]||'wall/'+image);
      return <div key={image} style={{position:'absolute',left:x,top:y,width:w,height:w*.78,
        transform:`translate(-50%, -50%) perspective(1000px) rotateY(${pose.yaw}deg) rotateX(${pose.pitch}deg) rotateZ(${pose.roll}deg)`,
        opacity:pose.opacity,zIndex:Math.round(500+pose.z*100),overflow:'hidden',borderRadius:theme.radius,
        border:'2px solid '+(selected&&pose.lock>.2?theme.accent:theme.edge),background:theme.panel,
        boxShadow:shadow,filter:pose.blur?'blur('+pose.blur+'px)':undefined}}>
        {variant==='geometry' ? <div style={{height:'100%',position:'relative',background:theme.panel}}>
          <div style={{position:'absolute',left:'9%',top:'13%',width:'18%',aspectRatio:'1',borderRadius:i%3?'50%':'12%',background:theme.accent}}/>
          <div style={{position:'absolute',inset:'22% 11% auto 33%',height:'5%',background:theme.ink,opacity:.75}}/>
          <div style={{position:'absolute',left:'14%',top:selected?blend(72,49,pose.metricReframe)+'%':'67%',width:'68%',height:'14%',
            borderRadius:3,background:theme.accent,opacity:selected?.95:.38,
            outline:selected&&outline>0?'3px solid '+theme.ink:undefined,outlineOffset:selected?3*(1-outline):0}}/>
        </div> : selected && pose.lock>0 && heroMetric && !heroImage
          ? <FisheyeStill src="wall/full.jpg" cropHeight={847} amount={pose.lock} focus={[655/1080,695/847]}
            reframe={pose.metricReframe||0} zoom={.34+.23*(pose.metricReframe||0)} outline={outline}/>
          : <Img src={/^(https?:|data:)/.test(imageSrc)?imageSrc:staticFile(imageSrc)} style={{width:'100%',height:'100%',objectFit:'cover',display:'block'}}/>}
      </div>;
    })}
    {sourceFrame>=143&&sourceFrame<219 && <div style={{position:'absolute',
      left:blend(width*1.04,point.x+point.w*.18,arriving),top:blend(height*.85,point.y-point.w*.12,arriving),
      fontSize:width*.035,color:theme.accent,zIndex:800,opacity:interpolate(sourceFrame,[200,219],[1,0],clamp)}}>↖</div>}
  </AbsoluteFill>;
}
