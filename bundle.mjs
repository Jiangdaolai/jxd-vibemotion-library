import fs from 'node:fs';
import {createHash} from 'node:crypto';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {createRequire} from 'node:module';
const root=path.dirname(fileURLToPath(import.meta.url));
const runtime=path.join(root,'runtime');
const requireRuntime=createRequire(path.join(runtime,'package.json'));
const {build}=requireRuntime('esbuild');
const [job,out,mode='player']=process.argv.slice(2);
const a=JSON.parse(fs.readFileSync(job,'utf8'));
const q=JSON.stringify;
const imp=p=>q(path.resolve(p).replaceAll('\\','/'));
// 只替换示例中的显示文本。模块地址、随机种子、媒体文件和用户输入原样保留。
function sampleText(text) {
  return text
    .replace(/remocn-web\.kitebase\.app/gi,'motion-web.test')
    .replace(/remocn\.(?:dev|app|tn)\b/gi,'motion.test')
    .replace(/REMOCN/g,'MOTION').replace(/Remocn/g,'Motion').replace(/remocn/g,'motion')
    .replace(/\bemocn\b/g,'otion')
    .replace(/github\.com\/Vincentwei1021\/video-shotcraft/gi,'motion.test/showcase')
    .replace(/video-shotcraft/g,'motion-showcase').replace(/Shotcraft/g,'Showcase').replace(/~\/shotcraft/g,'~/showcase');
}
// 一些模板把前导字母单独做成路径、粒子或像素网格，字母后面的五个字符独立进场。
// 让替代字形沿用模板的坐标系和分段数，保留各自的时间轴。
const markPath='M 0 0 L 25 0 L 62 67 L 99 0 L 124 0 L 124 134 L 102 134 L 102 40 L 70 99 L 54 99 L 22 40 L 22 134 L 0 134 Z';
const markBaseline='M 0 -75 L 14 -75 L 35 -37 L 56 -75 L 70 -75 L 70 0 L 57 0 L 57 -52 L 39 -19 L 31 -19 L 13 -52 L 13 0 L 0 0 Z';
const circleLetter=x=>'M '+x+' -56 c 18 0 30 11 30 29 s -12 28 -30 28 s -30 -10 -30 -28 s 12 -29 30 -29 Z M '+x+' -45 c -10 0 -17 7 -17 18 s 7 17 17 17 s 17 -6 17 -17 s -7 -18 -17 -18 Z';
const suffixPaths=[
  circleLetter(111),
  'M 164 -70 H 177 V -55 H 195 V -44 H 177 V -18 Q 177 -10 186 -10 H 196 V 0 H 183 Q 164 0 164 -17 V -44 H 151 V -55 H 164 Z',
  'M 211 -55 H 224 V 0 H 211 Z M 211 -75 H 224 V -63 H 211 Z',
  circleLetter(270),
  'M 315 -55 H 328 V -48 Q 337 -57 351 -57 Q 376 -57 376 -30 V 0 H 363 V -30 Q 363 -46 348 -46 Q 328 -46 328 -27 V 0 H 315 Z'
];
const dotLetter=[
  '###........###','####......####','##.#......#.##','##.##....##.##','##..#....#..##',
  '##..##..##..##','##...#..#...##','##...####...##','##....##....##','##..........##',
  '##..........oo','##..........oo','##..........oo','##..........oo','##..........oo',
];
function displayLiterals(source,loader) {
  if(!/emocn|shotcraft/i.test(source))return source;
  const {parse}=requireRuntime('@babel/parser');
  const tree=parse(source,{sourceType:'unambiguous',plugins:['typescript',...(loader.endsWith('x')?['jsx']:[])]});
  const edits=[];
  const contexts=new Set(['ObjectProperty','AssignmentPattern','JSXElement','ArrayExpression',
    'VariableDeclarator','BinaryExpression','LogicalExpression','ConditionalExpression']);
  function visit(value,parent,field){
    if(!value||typeof value!=='object')return;
    if(Array.isArray(value)){for(const child of value)visit(child,parent,field);return;}
    if(parent?.type==='VariableDeclarator' && field==='init'){
      const name=parent.id?.name;
      let replacement;
      if(name==='REMOCN_R_PATH'&&value.value?.startsWith('M 0.01 0.81'))replacement=markPath;
      if(name==='R_TRACE'&&value.value?.startsWith('M 0.01 0 L 41.85'))replacement=markPath;
      if(name==='LOGO_R'&&typeof value.value==='string'&&value.value.startsWith('M 0.01 -75.54'))replacement=markBaseline;
      if(name==='LOGO_EMOCN'&&value.type==='ArrayExpression')replacement=suffixPaths;
      if(name==='MARK'&&value.elements?.[0]?.value==='###########...')replacement=dotLetter;
      if(replacement){
        edits.push({start:value.start,end:value.end,result:q(replacement)});
        return;
      }
    }
    if(value.type==='RegExpLiteral'&&/^\^?(?:remocn|REMOCN)/.test(value.pattern)){
      edits.push({start:value.start,end:value.end,result:sampleText(source.slice(value.start,value.end))});
    }else if(value.type==='StringLiteral'&&value.value==='remocn'&&parent.callee?.property?.name==='indexOf'){
      edits.push({start:value.start,end:value.end,result:q('motion')});
    }else if(value.type==='StringLiteral'&&value.value==='emocn'){
      edits.push({start:value.start,end:value.end,result:q('otion')});
    }else if(value.type==='StringLiteral'||value.type==='JSXText'){
      if(!contexts.has(parent.type)||field==='key')return;
      const key=parent.key?.name||parent.left?.name||parent.id?.name;
      if(['seed','importPath','src','poster','href','id','path'].includes(key))return;
      const text=source.slice(value.start,value.end);
      if(/@\/|^['"]\.{1,2}\/|remocn-(?:smooth-descent|stage|stagger)|\.(?:webp|png|svg|jpg|jpeg|mp[34]|woff2?)\b/i.test(text))return;
      const result=sampleText(text);
      if(result!==text)edits.push({start:value.start,end:value.end,result});
    }else if(value.type){
      for(const key of Object.keys(value)){
        if(!['loc','extra','comments','leadingComments','trailingComments','innerComments'].includes(key))visit(value[key],value,key);
      }
    }
  }
  visit(tree);
  edits.sort((a,b)=>b.start-a.start);
  for(const {start,end,result} of edits)source=source.slice(0,start)+result+source.slice(end);
  return source;
}
const lib=path.join(root,'sources',a.origin);
const engine=a.engine;
const mainSymbol=a.symbol||'default';
if(!/^[$\w]+$/.test(mainSymbol)) throw Error('组件入口无效');
let code="import React from 'react'; import {AbsoluteFill,useCurrentFrame,useVideoConfig} from 'remotion';\n";
if(a.origin==='remocn'){
  const styles=path.join(root,'web','source-utilities.css');
  if(fs.existsSync(styles))code+='if(typeof document!=="undefined"){const s=document.createElement("style");s.textContent='+q(fs.readFileSync(styles,'utf8'))+';document.head.append(s);}\n';
}
if(engine==='plugin'){
  code+='import {ScaffoldVideo} from '+imp(a.source)+';import {ACTIVE_PLUGIN} from '+imp(path.join(a.pluginRoot,'shared/project/activeProject.js'))+';const authored={};const Original=(props)=><ScaffoldVideo plugin={ACTIVE_PLUGIN} {...props}/>;\n';
}else if(engine==='shots'){
  const entry=path.join(root,'sources/local/remotion-code-motion-explainer/assets/shot-library/src/Root.tsx');
  code+='import {ShotLibraryRoot} from '+imp(entry)+';\n';
  code+="function find(el,id){if(!React.isValidElement(el))return null;if(el.props.id===id)return el.props;return React.Children.toArray(el.props.children).map(x=>find(x,id)).find(Boolean)}\n";
  code+='const shot=find(ShotLibraryRoot(),'+q(a.composition||mainSymbol)+'); if(!shot)throw Error("未找到已登记的镜头合成");const Original=shot.component;const authored=shot.defaultProps||{};\n';
}else{
  code+='import * as mod from '+imp(a.id==='remocn-cursor'&&a.portraitLayout?path.join(root,'templates/portrait-cursor.jsx'):a.source)+';\n';
  code+='const Original=mod['+q(mainSymbol)+']||mod.default; const authored={};\n';
}
const visualDefaults=JSON.stringify(a.defaults??{},(key,val)=>a.origin==='remocn'&&val==='emocn'?'otion':val);
const replica=Boolean(a.replica?.adapter==='primitives');
const surface=path.join(root,'templates/replica-surface.jsx');
const portraitStage=path.join(root,'templates/portrait-stage.jsx');
if(a.portraitLayout)code+='import {PortraitStage} from '+imp(portraitStage)+';\n';
if(replica)code+='import {ReplicaStage} from '+imp(surface)+';\n';
const css=replica?fs.readFileSync(path.join(root,'templates/replica-layout.css'),'utf8'):'';
code+='const defaults='+visualDefaults+';\n';
const matte=null;
let subject='<Original {...merged}/>';
if(a.sceneStart){
  code+='import {Sequence} from "remotion";\n';
  subject='<Sequence from={-'+Number(a.sceneStart)+'}>'+subject+'</Sequence>';
}
if(a.id==='skills-wechat-2d-render'){
  // The scaffold component bypasses the author's Tailwind entry. Keep its layout rules inside the chat.
  const {compile}=requireRuntime('@tailwindcss/node');
  const {Scanner}=requireRuntime('@tailwindcss/oxide');
  const sources=[{base:a.pluginRoot,pattern:'shared/features/**/*.{js,jsx,ts,tsx}',negated:false}];
  const compiler=await compile(`
    @import "tailwindcss/theme.css" theme(inline);
    @scope ([data-wechat-chat]) {
      @import "tailwindcss/preflight.css";
      :scope { line-height: 1.5; }
      @tailwind utilities;
    }
  `,{base:runtime,onDependency(){}});
  const styles=compiler.build(new Scanner({sources}).scan());
  subject='<AbsoluteFill data-wechat-chat=""><style>{'+q(styles)+'}</style>'+subject+'</AbsoluteFill>';
}
if(a.portraitLayout?.demo){
  code+='import {PortraitExample} from '+imp(portraitStage)+';\n';
  let hook='';
  if(a.portraitLayout.hook){
    const name='use'+mainSymbol+'Transition';
    code+='import {'+name+' as useAuthorTransition} from '+imp(a.portraitLayout.hook)+';\n';
    hook=' useTransition={useAuthorTransition}';
  }
  subject='<PortraitExample Original={Original} values={merged} example={'+q(a.portraitLayout.demo)+'}'+hook+'/>';
}
if(a.id==='remocn-spinner'||a.id==='remocn-button')subject='<div style={{transform:"scale(4)"}}>'+subject+'</div>';
if(replica)subject='<ReplicaStage variant={props.variant} shot='+q(mainSymbol)+'><style>{'+q(css)+'}</style>'+subject+'</ReplicaStage>';
if(a.portraitLayout)subject='<PortraitStage layout={'+q({...a.portraitLayout,hook:undefined})+'}>'+subject+'</PortraitStage>';
code+='function Scene(props){const merged={...authored,...defaults,...props};const ink=String(merged.color||merged.ink||"");const darkInk=/^#[0-7][0-9a-f][0-7][0-9a-f][0-7][0-9a-f]$/i.test(ink);const bright=merged.theme==="light"||(merged.theme!=="dark"&&darkInk)||'+q(a.ground==='light')+';return <AbsoluteFill data-motion-scene="" style={{backgroundColor:'+q(matte)+'||(bright?"#f6f4ed":"#11151b"),color:bright?"#151719":"#f6f4ed",fontFamily:"Arial,Microsoft YaHei,sans-serif",justifyContent:"center",alignItems:"center"}}>'+subject+'</AbsoluteFill>}\n';
if(mode==='player'){
  code+='import {createRoot} from "react-dom/client";import {flushSync} from "react-dom";import {Player,Thumbnail} from "@remotion/player";\n';
  code+='const settings=window.sceneSettings||{},root=createRoot(document.getElementById("stage"));const common={component:Scene,compositionWidth:settings.width||'+a.width+',compositionHeight:settings.height||'+a.height+',durationInFrames:'+Math.max(1,a.frames)+',fps:'+a.fps+',style:{width:"100%",height:"100%"}};';
  code+='if(settings.still){window.showPoster=(frame,props)=>flushSync(()=>root.render(<Thumbnail {...common} inputProps={props||{}} frameToDisplay={frame} noSuspense errorFallback={({error})=><span data-poster-error>{error.message}</span>}/>));window.showPoster(0,settings.params);}else{const ref=React.createRef();window.assetPlayer=ref;const publish=()=>{const p=ref.current;if(!p)return;const send=()=>parent.postMessage({kind:"motion-time",seconds:p.getCurrentFrame()/common.fps,playing:p.isPlaying()},"*");p.addEventListener("timeupdate",send);p.addEventListener("pause",send);p.addEventListener("play",send);};if(!settings.card)requestAnimationFrame(()=>requestAnimationFrame(publish));const playerRef=settings.card?p=>{ref.current=p;window.attachCardPlayer(p);}:ref;root.render(<Player {...common} ref={playerRef} inputProps={settings.params||{}} controls={!settings.card} initialFrame={settings.start||0} autoPlay={settings.playing!==false} loop initiallyMuted/>);}';
}else{
  const metadata=a.id==='account-wall'?' calculateMetadata={({props})=>({durationInFrames:Math.max(1,Math.round(props.durationSeconds?props.durationSeconds*30:180/(Number(props.tempo)||1)))})}':'';
  code+='import {registerRoot,Composition} from "remotion"; export {Scene}; const Root=()=> <Composition id="LibraryAsset" component={Scene} defaultProps={'+q(a.entryProps||{})+'} width={'+a.width+'} height={'+a.height+'} fps={'+a.fps+'} durationInFrames={'+a.frames+'}'+metadata+'/>; registerRoot(Root);';
}
const addIns={name:'preview-conventions',setup(api){
  if(a.origin==='remocn'||a.origin==='shotcraft'){
    api.onLoad({filter:/[\\/]sources[\\/](?:remocn|shotcraft)[\\/].*\.[jt]sx?$/},args=>{
      const source=fs.readFileSync(args.path,'utf8');
      const loader=path.extname(args.path).slice(1);
      let contents=displayLiterals(source,loader);
      // 产品示例的副标题使用通用播放图形，保留原图标的颜色和时间参数。
      if(args.path.endsWith(path.join('_fixtures','Brand.tsx'))){
        contents=contents
          .replace("frame: 'M16 16h96v26H42v44h70v26H16V16Z'","frame: 'M16 20L76 64 16 108Z'")
          .replace("cut: 'M92 48h28L84 84H56l36-36Z'","cut: 'M66 30L112 64 66 98Z'");
      }
      if(contents!==source)return {contents,loader,resolveDir:path.dirname(args.path)};
    });
  }
  if(a.source.endsWith('portrait-skills.jsx')){
    api.onResolve({filter:/^portrait:market$/},()=>({path:'market',namespace:'skill-scene'}));
    api.onLoad({filter:/.*/,namespace:'skill-scene'},()=>{
      const file=path.join(root,'sources/local/perspective-illusion/templates/market.html');
      const script=fs.readFileSync(file,'utf8').match(/<script type="module">([\s\S]*?)<\/script>/)[1];
      const imports=script.match(/^import .*?;$/gm);
      const body=script.replace(/^import .*?;$/gm,'')
        .replace('const PW = 1920, PH = 1080, ASPECT = 16 / 9;', 'const PW = w, PH = h, ASPECT = w / h;')
        .replace('document.getElementById("gl")','canvas')
        .replace(/^window\.dbg.*$/m,'').replace('window.render =','const render =')
        .replace('window.render(0);','render(0);')
        .replace('window.READY = Promise.resolve();','return {render,dispose(){scene.traverse(o=>{o.geometry?.dispose();for(const mat of [].concat(o.material||[]))mat.dispose?.();});R.dispose();R.forceContextLoss();}};');
      return {contents:imports.join('\n')+'\nexport function createMarket(canvas,w,h){'+body+'\n}',loader:'js',resolveDir:runtime};
    });
  }
  if(a.portraitLayout&&a.origin==='shotcraft'){
    api.onLoad({filter:/[\\/]_fixtures[\\/]Motion\.tsx$/},args=>{
      const original=fs.readFileSync(args.path,'utf8');
      const contents=original.replace('export const DesignStage:', 'const AuthorDesignStage:')+'\nexport {PortraitDesignStage as DesignStage} from '+imp(portraitStage)+';';
      return {contents,loader:'tsx',resolveDir:path.dirname(args.path)};
    });
  }
  if(mode==='player'){
    api.onLoad({filter:/google-fonts[\\/]dist[\\/](?:esm|cjs)[\\/][^\\/]+[.]m?js$/},args=>{
      const body=fs.readFileSync(args.path,'utf8');
      const contents=body.replace(/https:\/\/fonts\.gstatic\.com\/[^"\s]+?\.woff2/g,url=>'/font-face/'+createHash('sha256').update(url).digest('hex').slice(0,24)+'.woff2');
      return {contents,loader:'js',resolveDir:path.dirname(args.path)};
    });
  }
  if(replica){
    api.onResolve({filter:/^replica-geometry\/jsx-runtime$/},()=>({path:surface}));
    const dir=path.dirname(path.resolve(a.source))+path.sep;
    api.onLoad({filter:/\.[jt]sx$/},args=>{
      if(!path.resolve(args.path).startsWith(dir))return;
      return {contents:'/** @jsxImportSource replica-geometry */\n'+fs.readFileSync(args.path,'utf8'),loader:args.path.endsWith('.tsx')?'tsx':'jsx',resolveDir:path.dirname(args.path)};
    });
  }
  if(a.origin==='user'){
    const archive=path.join(runtime,'local','imports',a.id,a.version);
    api.onResolve({filter:/.*/},args=>{
      if(!args.importer||!path.resolve(args.importer).startsWith(archive+path.sep))return;
      if(args.path.startsWith('.')&&path.resolve(args.resolveDir,args.path).startsWith(archive+path.sep))return;
      if(/^(react|react-dom|remotion)(\/|$)|^@remotion\//.test(args.path))return;
      return {errors:[{text:'导入组件只能引用登记目录内的相对文件或动画运行依赖'}]};
    });
  }
  api.onResolve({filter:/^next\/image$/},()=>({path:'image',namespace:'adapter'}));
  api.onLoad({filter:/.*/,namespace:'adapter'},()=>({contents:'import React from "react";export default function Image({src,alt,fill,priority,unoptimized,quality,loader,placeholder,blurDataURL,...props}){return <img {...props} alt={alt||""} src={typeof src==="string"?src:src?.src} style={{...(fill?{position:"absolute",inset:0,width:"100%",height:"100%"}:{}),...props.style}}/>}',loader:'jsx',resolveDir:root}));
}};
const tsconfig=path.join(lib,'tsconfig.json');
const alias=Object.fromEntries(['react','react-dom','remotion','@remotion/player','zod'].map(k=>[k,path.join(runtime,'node_modules',k)]));
for(const dep of ['@remotion/motion-blur','@remotion/media'])alias[dep]=path.join(runtime,'node_modules',dep);
await build({absWorkingDir:root,stdin:{contents:code,resolveDir:root,loader:'tsx'},outfile:out,bundle:true,jsx:'automatic',format:mode==='player'?'iife':'esm',platform:'browser',target:'es2022',minify:mode==='player',logLevel:'error',legalComments:'eof',plugins:[addIns],tsconfig:fs.existsSync(tsconfig)?tsconfig:undefined,
  nodePaths:[path.join(runtime,'node_modules')],
  alias:mode==='player'?alias:{},
  external:mode==='player'?[]:['react','react/*','react-dom','react-dom/*','remotion','@remotion/*'],
  define:{'process.env.NODE_ENV':'"production"'},loader:{'.svg':'dataurl','.png':'dataurl','.jpg':'dataurl','.webp':'dataurl','.woff2':'dataurl','.mp3':'dataurl','.css':'empty'}});
