import React, {useLayoutEffect, useRef} from 'react';
import {cancelRender, continueRender, delayRender, staticFile} from 'remotion';
import {FisheyeRenderer} from './vendor/FisheyeRenderer.js';

// 框和截图用同一套坐标，桶形畸变后仍然贴合。
export function metricBox(height, progress) {
  const left=518/1080, right=792/1080, top=650/height, bottom=740/height;
  const dx=9/1080, dy=9/height;
  const amount=(a,b)=>Math.max(0,Math.min(1,(progress-a)/(b-a)));
  const upper=amount(0,.36), trailing=amount(.36,.50), lower=amount(.5,.86), near=amount(.86,1);
  return [
    [left,top,(right-left)*upper,dy],
    [right-dx,top,dx,(bottom-top)*trailing],
    [right-(right-left)*lower,bottom-dy,(right-left)*lower,dy],
    [left,bottom-(bottom-top)*near,dx,(bottom-top)*near],
  ].filter(([, ,w,h])=>w>0 && h>0).map(([x,y,w,h])=>({
    x,y,w,h,color:'#ff454c',opacity:1,blend:'normal',
  }));
}

export function FisheyeStill({src, cropHeight, focus, amount, outline=0, zoom=.34, strength=.76, reframe=0, style}) {
  const canvas=useRef(null);
  const renderer=useRef(null);
  const original=useRef(null);
  const surface=useRef(null);
  const redraw=useRef(null);
  const width=1080, height=cropHeight || 847;
  const scale=1+.40*reframe;
  const center=(v,target)=>v+(target-v)*reframe;
  const sourceX=center(.5,655/1080)-.5/scale;
  const sourceY=center(.5,695/height)-.5/scale;
  const mappedFocus={x:(focus[0]-sourceX)*scale,y:(focus[1]-sourceY)*scale};
  const rects=outline>0 ? metricBox(height,outline) : [];
  const settings={
    strength:strength*amount, zoom:1+zoom*amount,
    focus:mappedFocus, moire:{intensity:.075*amount,scale:710,angle:.025},
    vignette:{amount:.18*amount,radius:.70,softness:.42},
    rects:rects.map(r=>({...r,x:(r.x-sourceX)*scale,y:(r.y-sourceY)*scale,w:r.w*scale,h:r.h*scale})),
  };
  useLayoutEffect(()=>{
    redraw.current=()=>{
      const gl=renderer.current, img=original.current;
      if(!gl || !img) return;
      if(cropHeight){
        const plate=surface.current;
        if(plate.width!==width || plate.height!==height){plate.width=width; plate.height=height;}
        const ctx=plate.getContext('2d');
        ctx.drawImage(img,sourceX*width,sourceY*height,width/scale,height/scale,0,0,width,height);
        gl.setSource(plate);
      } else if(gl.source!==img){gl.setSource(img);}
      gl.setParams(settings);
    };
    redraw.current();
  });
  useLayoutEffect(()=>{
    const handle=delayRender('加载鱼眼源图');
    let active=true, pending=true;
    const finish=()=>{if(pending){ pending=false; continueRender(handle); }};
    const gl=new FisheyeRenderer(canvas.current);
    renderer.current=gl;
    surface.current=document.createElement('canvas');
    const img=new Image();
    img.crossOrigin='anonymous';
    img.onload=()=>{
      if(!active) return;
      try {
        original.current=img;
        redraw.current();
        finish();
      } catch(error){ cancelRender(error); }
    };
    img.onerror=()=>cancelRender(new Error('鱼眼源图无法读取 '+src));
    img.src=staticFile(src);
    return ()=>{active=false; original.current=null; renderer.current=null; surface.current=null; gl.destroy(); finish();};
  },[src,cropHeight]);
  return <canvas ref={canvas} style={{width:'100%',height:'100%', display:'block',...style}}/>;
}
