import React from 'react';
import {AbsoluteFill, Easing, Sequence, useCurrentFrame, useVideoConfig} from 'remotion';

// A component sees the same logical viewport in the live player and in the encoder.
// A negative start selects the author's shot within a longer, unmodified timeline.
export function PortraitStage({layout, children}) {
  const {width, height} = useVideoConfig();
  const fixed = ['stage','camera'].includes(layout.mode);
  const w = fixed ? layout.nativeWidth : layout.width;
  const h = fixed ? layout.nativeHeight : Math.round(w * height / width);
  const scale = layout.mode==='camera'?Math.max(width/w,height/h):Math.min(width / w, height / h);
  const top = (height - h * scale) / 2;
  const left=layout.mode==='camera'?Math.max(width-w*scale,Math.min(0,width/2-w*scale*layout.focus)):(width-w*scale)/2;
  return <AbsoluteFill style={{overflow:'hidden',background:layout.ground}}>
    <div style={{position:'absolute',left,top,width:w,height:h,transformOrigin:'top left',transform:`scale(${scale})`}}>
      <Sequence from={-layout.start} width={w} height={h} style={{display:'flex',alignItems:'center',justifyContent:'center'}}>
        {children}
      </Sequence>
    </div>
  </AbsoluteFill>;
}

// These source scenes position artwork on a fixed paper or interface. Extend the
// author's ground and keep the entire group at the vertical optical centre.
export function PortraitDesignStage({w=480,h=270,bg='#000',raster='scale',children}) {
  const {width,height}=useVideoConfig();
  const scale=Math.min(width/w,height/h);
  const top=(height-h*scale)/2;
  const left=(width-w*scale)/2;
  return <AbsoluteFill style={{background:bg,overflow:'hidden'}}>
    <div style={{position:'absolute',left,top,width:w*scale,height:h*scale}}>
      <div style={{width:w,height:h,position:'relative',overflow:'hidden',
        ...(raster==='zoom'?{zoom:scale}:{transformOrigin:'top left',transform:`scale(${scale})`})}}>
        {children}
      </div>
    </div>
  </AbsoluteFill>;
}

// A controlled UI primitive needs a caller to supply actual state changes.
// When the author ships a transition hook it still owns the interpolation.
export function PortraitExample({Original,values,example,useTransition}){
  const frame=useCurrentFrame(),{durationInFrames}=useVideoConfig();
  const t=frame/Math.max(1,durationInFrames-1),change=.32,release=.88;
  const phase=t<change?0:t<release?1:2;
  const props={...values};
  if(example.numeric){
    const [key,start,end]=example.numeric;
    const mix=Easing.inOut(Easing.cubic)(Math.max(0,Math.min(1,(t-.10)/.68)));
    props[key]=start+(end-start)*mix;
    if(['selectedIndex','activeIndex','cellSize'].includes(key))props[key]=Math.round(props[key]);
  }else{
    const states=[example.initial,values.state,example.initial];
    props.state=states[phase];
    if(useTransition){
      const steps=states.map((state,i)=>({state,at:Math.round([0,change,release][i]*durationInFrames)}));
      props.style=useTransition(steps,values);
    }
    if(example.id==='input')props.value=String(values.value||'').slice(0,Math.round(Math.max(0,Math.min(1,(t-.22)/.48))*String(values.value||'').length));
  }
  return <Original {...props}/>;
}
