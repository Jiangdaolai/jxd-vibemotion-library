// Chromium renamed the drawable layout property. Preserve the source shaders' paint/capture cycle.
{
  const proto=HTMLCanvasElement.prototype;
  if(typeof proto.captureElementImage==='function'&&!Object.getOwnPropertyDescriptor(proto,'layoutSubtree')){
    Object.defineProperty(proto,'layoutSubtree',{configurable:true,get(){return this.getAttribute('content')==='drawable';},set(active){
      if(active){this.setAttribute('content','drawable');for(const child of this.children)child.setAttribute('drawable','');}
      else this.removeAttribute('content');
    }});
  }
}
