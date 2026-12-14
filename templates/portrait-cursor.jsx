import React from 'react';
import {useVideoConfig} from 'remotion';
import {Cursor} from '../sources/remocn/registry/remocn-ui/cursor/index.tsx';
import {useCursorPath} from '../sources/remocn/registry/remocn-ui/cursor/use-cursor-path.ts';

export function CursorPreview({variant='arrow',size=28,rippleColor,speed=1}) {
  const {width,height}=useVideoConfig();
  const style=useCursorPath([
    {at:0,x:width*.17,y:height*.31},
    {at:24,x:width*.76,y:height*.45,click:true},
    {at:60,x:width*.76,y:height*.45,press:true},
    {at:90,x:width*.49,y:height*.72},
  ],{speed});
  return <Cursor variant={variant} size={size} rippleColor={rippleColor} style={style}/>;
}
