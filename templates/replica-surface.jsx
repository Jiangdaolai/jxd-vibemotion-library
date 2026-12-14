import React, {createContext,useContext} from 'react';
import {jsx as nativeJsx,jsxs as nativeJsxs,Fragment} from 'react/jsx-runtime';
import {AbsoluteFill,HtmlInCanvas,Img,OffthreadVideo,useVideoConfig} from 'remotion';
export {Fragment};
const Face=createContext(false);
const FixedPlate=createContext(false);
const colors=/#(?:[\da-f]{8}|[\da-f]{6}|[\da-f]{4}|[\da-f]{3})\b|rgba?\([^)]*\)|hsla?\([^)]*\)/gi;
function neutral(color){
  if(typeof color!=='string')return color;
  return color.replace(colors,c=>{
    let rgb,alpha=1;
    if(c.startsWith('#')){
      let hex=c.slice(1);if(hex.length<5)hex=[...hex].map(x=>x+x).join('');
      rgb=[0,2,4].map(i=>parseInt(hex.slice(i,i+2),16));if(hex.length===8)alpha=parseInt(hex.slice(6),16)/255;
    }else{
      const n=c.match(/[\d.]+/g)?.map(Number)||[];
      if(c.startsWith('hsl'))rgb=Array(3).fill(n[2]*2.55);else rgb=n.slice(0,3);
      alpha=n[3]??1;
    }
    const lum=.213*rgb[0]+.715*rgb[1]+.072*rgb[2];
    const v=Math.min(236,Math.max(26,Math.round(lum/36)*36));
    return 'rgba('+[v,v,v,alpha].join(',')+')';
  });
}
function flatStyle(style={}){
  const s={...style};
  for(const k of Object.keys(s)){
    if(/color|border|outline|background|stroke|fill/i.test(k)&&typeof s[k]==='string')s[k]=neutral(s[k]);
  }
  for(const k of ['background','backgroundImage']){
    if(typeof s[k]!=='string')continue;
    if(/url\(/i.test(s[k])){s[k]=k==='background'?'#777':'none';continue;}
    if(s[k].includes('gradient')){
      const tones=s[k].match(/rgba\([^)]*\)/g)||[];
      // A moving stop is motion data, for example a document highlight wiping on.
      if(!/([\d.]+)%\s*,\s*transparent\s+\1%/.test(s[k]))s[k]=k==='background'?(tones[0]||'#777'):'none';
    }
  }
  if('boxShadow' in s)s.boxShadow='none';
  if('textShadow' in s)s.textShadow='none';
  if('backdropFilter' in s)s.backdropFilter='none';
  if(s.filter)s.filter=s.filter.replace(/drop-shadow\(.*\)/g,'').trim()||'none';
  if(s.mixBlendMode)s.mixBlendMode='normal';
  return s;
}
function bars(children){
  return React.Children.map(children,c=>{
    if((typeof c!=='string'&&typeof c!=='number')||!String(c).trim())return c;
    return <span aria-hidden="true" style={{color:'transparent',background:'linear-gradient(transparent 33%,var(--bar-ink, #a8a8a8) 33% 65%,transparent 65%)',boxDecorationBreak:'clone',WebkitBoxDecorationBreak:'clone'}}>{c}</span>;
  });
}
const vector=new Set(['svg','g','defs','filter','mask','text','tspan','path','circle','ellipse','rect','line','polyline','polygon','linearGradient','radialGradient','stop','clipPath','use','pattern','marker']);
function Surface({tag,p}){
  const geom=useContext(Face);
  const fixed=useContext(FixedPlate);
  if(fixed&&tag===AbsoluteFill&&p.style?.background&&!p.style.background.includes('gradient')){
    p={...p,'data-replica-fill':'',style:{...p.style,overflow:'visible','--plate-paint':geom?neutral(p.style.background):p.style.background}};
  }
  if(!geom)return React.createElement(tag,p);
  if(tag===HtmlInCanvas)return p.children;
  const s=flatStyle(p.style);
  if(!p.children&&p.style?.filter?.startsWith('blur(')&&(p.style.borderRadius||p.style.mixBlendMode)){
    s.filter='none';
    s.outline='2px solid rgba(168,168,168,.38)';
  }
  if(tag===Img||tag===OffthreadVideo||['video','img','picture'].includes(tag))return <div style={{width:p.width,height:p.height,background:'#808080',...s}}/>;
  if(tag==='text'||tag==='tspan'){
    if(tag==='tspan')return null;
    const size=Number(p.fontSize||s.fontSize)||28;
    const length=React.Children.toArray(p.children).reduce((n,v)=>n+(typeof v==='string'?v.length:1),0);
    const width=Math.max(2,length)*size*.54;
    return <rect x={p.x||0} y={p.y||0} width={width} height={size*.32} fill="#a8a8a8" transform={(p.transform||'')+' translate('+(p.textAnchor==='middle'?-width/2:p.textAnchor==='end'?-width:0)+' '+(-size*.52)+')'}/>;
  }
  const props={...p,style:s};
  if(vector.has(tag)||tag.startsWith?.('fe')){
    for(const k of ['fill','stroke','stopColor','floodColor','color'])if(props[k])props[k]=neutral(props[k]);
    if(props.filter)delete props.filter;
  }else if(p.children!=null){if(s.color)s['--bar-ink']=s.color;props.children=bars(p.children);}
  return React.createElement(tag,props);
}
function wrap(emit){
  return (tag,p,key)=>{
    if(typeof tag==='string'||tag===AbsoluteFill||tag===HtmlInCanvas||tag===Img||tag===OffthreadVideo)return nativeJsx(Surface,{tag,p},key);
    return emit(tag,p,key);
  };
}
export const jsx=wrap(nativeJsx),jsxs=wrap(nativeJsxs);
export function ReplicaStage({variant,shot,children}){
  const {width,height}=useVideoConfig();
  const fixed=shot==='UiAeNeonPathReplicaV3';
  // This source has a 1080×1920 coordinate system; anchor its action and remap the footer in wider frames.
  const scale=Math.min(width/1080,height/1460);
  const inner=fixed?{position:'absolute',width:1080,height:1920,left:'50%',top:'50%',transform:'translate(-50%, -50%) scale('+scale+')'}:{position:'absolute',inset:0};
  const geom=variant==='geometry';
  return <Face.Provider value={geom}><FixedPlate.Provider value={fixed}><AbsoluteFill data-layout={height>width?'portrait':'landscape'} data-template={shot} style={{overflow:'hidden',background:fixed?'black':geom?'#202020':'transparent',filter:geom?'grayscale(1)':undefined}}><div style={inner}>{children}</div></AbsoluteFill></FixedPlate.Provider></Face.Provider>;
}
