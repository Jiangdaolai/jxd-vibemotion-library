'use strict';
const $=s=>document.querySelector(s);
const el=(tag,text,cls)=>{const e=document.createElement(tag);if(text!=null)e.textContent=text;if(cls)e.className=cls;return e;};
const K={template:['动效模板','▦','按画面动作查找源码、试播并复制调用配置。'],style:['视觉风格','◉','查找配色、字体、材质和与模板兼容的外观。'],font:['字体','Aa','预览中文字形、英文字母和数字。']};
K.sound=['音效试听','♪','按动作、材质或原名寻找音效，试听本地原件，查看外站素材来源。'];
K.resource=['模型与动作','◇','按中文、作者原名、动作或模型编号检索公开素材目录。'];
const ST={verified:'已验证',source:'源码',media:'样片',reference:'参考资料',indexed:'已建索引','local-audio':'本地可试听',unavailable:'原件待接入'};
const groups=[['remocn','综合动效组件'],['effects','视频特效'],['shotcraft','产品宣传镜头'],['shots','本地讲解镜头'],['skills','本地项目技能'],['studio','账号墙'],['user','自行导入']];
$('#community').onclick=()=>$('#wechat').showModal();
$('#wechat').addEventListener('click',e=>{
 const box=e.currentTarget.getBoundingClientRect();
 if(e.clientX<box.left||e.clientY<box.top||e.clientX>box.right||e.clientY>box.bottom)e.currentTarget.close();
});
const faces=new Map();
function loadFont(a){
 if(a.mediaType!=='font'||!a.preview)return;
 if(!faces.has(a.id)){
  const face=new FontFace(a.family,'url('+a.preview+')');
  faces.set(a.id,face.load().then(f=>document.fonts.add(f)).catch(()=>faces.delete(a.id)));
 }
}
let kind='template',stats,current,view={},tab='use',offset=0,total=0,seq=0,request=0,activeStep=0,items=[];
let origins={};
function updateStats(data){
 stats=data;
 origins=Object.fromEntries((stats.sources||[]).map(s=>[s.id,s.label]));
}
const detail=$('#detail'),form=$('#form');
const formatPicker=$('#browseFormat');
const requestedFormat=new URLSearchParams(location.search).get('ratio');
formatPicker.value=(requestedFormat||localStorage.getItem('motionPreviewRatio'))==='3:4'?'3:4':'native';
formatPicker.onchange=()=>{localStorage.setItem('motionPreviewRatio',formatPicker.value);load();};
function sourceQuery(a, cfg){
  const p=new URLSearchParams({version:a.version});
  for(const k of ['ratio','variant','variation','style'])if(cfg[k])p.set(k,cfg[k]);
  return p.toString();
}
const json=v=>JSON.stringify(v,null,2);
async function api(url,opt){const r=await fetch(url,opt);const a=await r.json();if(!r.ok)throw Error(a.error||'请求失败');return a;}
function toast(s){const t=$('#toast');t.textContent=s;t.style.visibility='visible';clearTimeout(t.timer);t.timer=setTimeout(()=>t.style.visibility='hidden',2200);}
function btn(label,fn,cls){const e=el('button',label,cls);e.type='button';e.onclick=async()=>{try{await fn();}catch(err){toast(err.message);}};return e;}
async function copy(data){try{await navigator.clipboard.writeText(data);}catch{const t=el('textarea');(document.activeElement?.closest('dialog')||document.body).append(t);t.value=data;t.select();document.execCommand('copy');t.remove();}toast('已复制');}
function select(e,values,first){e.replaceChildren();if(first)e.add(new Option(first,''));for(const [v,t] of values)e.add(new Option(t,String(v)));}
function showForm(title){$('#formTitle').textContent=title;const b=$('#formBody');b.replaceChildren();if(!form.open)form.showModal();return b;}
function label(parent,title,field){const l=el('label',title,'formrow');l.append(field);parent.append(l);return field;}
function link(s,url){const a=el('a',s);a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a;}
function initNav(){const n=$('#nav');n.replaceChildren();Object.entries(K).forEach(([key,[title,icon]])=>{const b=btn('',()=>switchKind(key));b.append(el('b',icon),el('span',title),el('small',(stats.counts[key]||0).toLocaleString()));b.classList.toggle('active',key===kind);if(key===kind)b.setAttribute('aria-current','page');n.append(b);});}
function switchKind(k,filters={}){
 kind=k;$('#formatLabel').hidden=k!=='template';$('#togglePreviews').hidden=k!=='template';$('#q').value=filters.q||'';
 const sound=k==='sound',resource=k==='resource';
 soundSection(sound);
 $('#import').hidden=sound;
 $('#pick').hidden=sound;
 const group=$('#group');
 const scope=k==='template'?groups:['sound','resource'].includes(k)
   ? (stats.sources||[]).filter(s=>s.kind===k).map(s=>[s.id,s.label]) : [];
 group.hidden=!scope.length;
 group.setAttribute('aria-label',k==='template'?'模板类型':'素材来源');
 select(group,scope,k==='template'?'全部类型':'全部来源');
 const states=sound?[['local-audio','本地可试听'],['indexed','仅外站索引'],['unavailable','原件待接入']]
   :(stats.statuses?.[k]||[]).map(key=>[key,ST[key]||key]);
 if(k==='template')states.push(['replica','复刻与几何四版']);
 select($('#status'),states,'全部状态');
 $('#q').placeholder=k==='template'?'搜索名称，或描述动作和最后的落点':sound?'搜索锁位、风声、点亮或素材原名':resource?'搜索模型、动作或模型编号':'搜索素材、用途或标签';
 $('#title').textContent=$('#route').textContent=K[k][0];$('#intro').textContent=K[k][2];initNav();
 select($('#cat'),(stats.categories[k]||[]).map(x=>[x,stats.facetLabels[x]||x]),'全部分类');
 select($('#tag'),(stats.tags[k]||[]).map(x=>[x,stats.facetLabels[x]||x]),'全部标签');
 for(const [id,field] of [['cat','category'],['tag','tag'],['group','origin'],['status','status']]){
   const picker=$('#'+id),value=filters[field]||'';
   picker.value=Array.from(picker.options).some(o=>o.value===value)?value:'';
 }
 return load();
}
function card(a){
 if(a.kind==='sound')return soundCard(a);
 if(a.kind==='resource')return resourceCard(a);
 const match=a.searchEvidence;const b=btn('',()=>openAsset(a.id,{variation:match?.variation}),'card');const tile=el('div',null,'thumb');const portraitCard=a.hasPortrait&&formatPicker.value==='3:4';const src=portraitCard&&!a.customPreview?'/api/portrait-poster/'+a.id+'?version='+encodeURIComponent(a.version):a.poster;
 if(src){const img=el('img');img.alt='';img.loading='lazy';img.onerror=()=>{if(!portraitCard&&a.generatedPoster&&img.getAttribute('src')!==a.generatedPoster){img.src=a.generatedPoster;return;}img.remove();tile.prepend(el('span','封面暂不可用','noPoster'));};img.src=src;tile.append(img);}
 else if(a.kind==='style'&&a.tokens){const strip=el('span',null,'swatch');const colors=Object.values(a.tokens).filter(v=>typeof v==='string'&&/^#[0-9a-f]{3,8}$/i.test(v));if(colors.length){for(const c of colors.slice(0,5)){const i=el('i');i.style.background=c;strip.append(i);}tile.append(strip);}else tile.append(el('span',a.title.slice(0,7),'glyph'));}
 else{const t=el('span',a.kind==='font'?'永 Aa 69':K[a.kind][1],'glyph');if(a.family){loadFont(a);t.style.fontFamily=a.family;}tile.append(t);}
 if(a.hasReplica)tile.append(el('span','复刻＋几何 · 横／竖','versionBadge'));tile.append(el('span',ST[a.status]||'素材','badge'));b.append(tile,el('strong',a.title,'card-title'),el('span',(a.categoryLabel||a.category)+(a.adoptions>0?'  ·  已采用 '+a.adoptions+' 次':''),'card-meta'));
 if(match){
   const reason=match.stages?.length?'已试播 · '+match.stages.join(' → '):match.actions?.length?'动作线索 · '+match.actions.join('、'):(match.semantic?'语义匹配 · ':'目录匹配 · ')+(match.description||a.title);
   const note=el('span',reason,'matchReason');note.title=reason;b.append(note);
 }
 cardPreviews.watch(tile,a.cardPreviews?.[portraitCard?'3:4':'native']);
 return b;}
async function load(more=false,pageSize=24){const gen=++request;$('#grid').dataset.portrait=String(kind==='template'&&formatPicker.value==='3:4');if(!more){offset=0;items=[];}const q=$('#q').value.trim(),filters={kind,q,origin:$('#group').value,category:$('#cat').value,tag:$('#tag').value,status:$('#status').value};
 if(!more){
   const related=kind==='template'&&!filters.origin&&!filters.category&&!filters.tag&&!filters.status?q:'';
   relatedSounds(related,gen);
   showResourceMatches(related,gen);
   prepareSoundDiscovery(filters);
   if(kind==='sound')soundLinks([]);
 }
 $('#grid').classList.toggle('soundGrid',kind==='sound');
 const home=kind==='template'&&!Object.entries(filters).some(([k,v])=>k!=='kind'&&v);$('#hero').hidden=!home;
 const p=new URLSearchParams({...filters,offset:String(offset),limit:String(pageSize)});
 const grid=$('#grid');grid.setAttribute('aria-busy','true');
 if(q&&!more)$('#count').textContent='正在检索…';
 let data,featured;
 try{[data,featured]=await Promise.all([api('/api/search?'+p),home&&!more?api('/api/featured'):Promise.resolve([])]);}
 catch(err){if(gen===request){grid.removeAttribute('aria-busy');$('#count').textContent='读取失败';toast(err.message);}return;}
 if(gen!==request)return;grid.removeAttribute('aria-busy');total=data.total;offset+=data.items.length;
 if(kind==='sound')soundLinks(data.sourceLinks||[]);
 if(!more){
   cardPreviews.clear(grid);grid.replaceChildren();
   const heroAsset=featured.find(a=>a.id==='account-wall');
   cardPreviews.watch($('#hero .hero-preview'),heroAsset?.cardPreviews?.[formatPicker.value]);
 }
 for(const a of [...featured.filter(v=>v.kind===kind),...data.items]){if(items.includes(a.id))continue;items.push(a.id);grid.append(card(a));}
 $('#count').textContent=total.toLocaleString()+' 项';$('#more').hidden=offset>=total;
 if(kind==='sound')updateSoundButtons();
 if(!items.length){
   const site=kind==='sound'&&filters.origin&&stats.sources?.find(s=>s.id===filters.origin);
   const hint=site&&site.id!=='sfx-local'&&!site.count?'本站尚无已收录音效，可从上方原站索引继续查找。':'当前条件没有匹配素材。';
   grid.append(el('div',hint,'empty'));
 }
}
let timer;$('#q').oninput=()=>{clearTimeout(timer);if(stats)timer=setTimeout(()=>load(),170);};for(const id of ['group','cat','tag','status'])$('#'+id).onchange=()=>load();
$('#reset').onclick=()=>switchKind(kind);$('#more').onclick=()=>load(true);$('#heroOpen').onclick=()=>openAsset('account-wall');
document.querySelectorAll('[data-close]').forEach(b=>b.onclick=()=>b.closest('dialog').close());detail.addEventListener('close',()=>{if(detail.open)return;$('#area').replaceChildren();current=null;++seq;});document.querySelectorAll('[data-tab]').forEach(b=>b.onclick=()=>{tab=b.dataset.tab;renderPane();});
function switches(parent,name,options,selected,cb){const l=el('label',name+' '),s=el('select');select(s,options);s.value=selected;s.onchange=()=>cb(s.value);l.append(s);parent.append(l);}
const compareModes=[['original','4:3','横屏复刻','4∶3'],['original','3:4','竖屏复刻','3∶4'],['geometry','4:3','横屏几何','4∶3'],['geometry','3:4','竖屏几何','3∶4']];
function versions(a,box,sw){
 const all=a.versionsToPreview,rows=all.filter(r=>r.variant===view.variant&&r.ratio===view.ratio);
 const row=rows.find(r=>r.style===view.style)||rows[0];view.style=row.style;
 box.dataset.ratio=view.ratio;
 const bar=el('div',null,'variantBar');bar.setAttribute('aria-label','版本和画幅');
 for(const [variant,ratio,title,aspect] of compareModes){
   const b=btn('',()=>{if(variant!==view.variant)view.style=variant==='geometry'?'':view.originalStyle;view.variant=variant;view.ratio=ratio;repaint();},'variantButton');
   const icon=el('i',null,ratio==='3:4'?'vertical':'horizontal');icon.setAttribute('aria-hidden','true');
   b.append(icon,el('span',title),el('small',aspect));b.dataset.variant=variant;b.dataset.ratio=ratio;b.setAttribute('aria-pressed',String(view.variant===variant&&view.ratio===ratio));bar.append(b);
 }
 sw.append(bar);
 if(rows.length>1)switches(sw,view.variant==='geometry'?'几何外观':'复刻外观',rows.map(r=>[r.style,r.style?(a.replica.styleNames[r.style]+(view.variant==='geometry'?'试色':'')):'去风格 · 灰阶']),view.style,v=>{view.style=v;if(view.variant==='original')view.originalStyle=v;repaint();});
 if(row.type==='video'){
   movie(box,row.url);
   const v=box.querySelector('video');v.muted=view.muted??true;v.autoplay=view.playing!==false;
   v.addEventListener('loadedmetadata',()=>{v.currentTime=Math.min(view.second||0,Math.max(0,v.duration-.04));if(view.playing===false)v.pause();},{once:true});
 }else{
   const f=player(a);f.src=row.url+(view.variant==='original'&&view.binding?'&style='+encodeURIComponent(view.binding):'')+'&frame='+Math.max(0,Math.round((view.second||0)*a.fps))+'&playing='+(view.playing===false?'0':'1');box.append(f);
 }
 function repaint(){
   const v=box.querySelector('video');if(v&&v.readyState){view.second=v.currentTime;view.playing=!v.paused;view.muted=v.muted;}
   paint();renderPane();
 }
}
window.addEventListener('message',e=>{const f=$('#area iframe');if(f&&e.source===f.contentWindow&&current?.hasPortrait&&e.data?.kind==='motion-time'&&Number.isFinite(e.data.seconds)){view.second=e.data.seconds;view.playing=e.data.playing;}});
function movie(parent,url){const v=el('video');v.src=url;v.controls=true;v.autoplay=true;v.muted=true;v.loop=true;v.playsInline=true;parent.append(v);}
function player(a){const frame=el('iframe');frame.title=a.title+'，源码动画';frame.setAttribute('sandbox','allow-scripts');frame.setAttribute('allow','autoplay; fullscreen');frame.src='/preview/'+encodeURIComponent(a.id)+(view.binding?'?style='+encodeURIComponent(view.binding):'');return frame;}
function paint(){const a=current;if(!a)return;const box=$('#area'),sw=$('#switches');box.replaceChildren();sw.replaceChildren();
 delete box.dataset.ratio;
 $('#paletteActions').replaceChildren();
 box.classList.toggle('audioStage',a.kind==='sound');
 if(a.kind==='sound')return soundStage(box,a);
 if(a.kind==='resource')return resourceStage(box,a);
 if(a.palette&&a.paletteDemo){
   const bar=el('div',null,'variantBar');
   for(const [demo,label] of [[false,'完整色板'],[true,'账号墙试色']]){
     const button=btn(label,()=>{view.paletteDemo=demo;paint();},'variantButton');
     button.setAttribute('aria-pressed',String(Boolean(view.paletteDemo)===demo));bar.append(button);
   }
   sw.append(bar);
   if(view.paletteDemo){const f=player(a);f.title=a.title+' · 账号墙试色';f.src=a.paletteDemo;box.dataset.ratio='3:4';box.append(f);}
   else{
     const colors=el('div');colors.id='colorGrid';
     for(const [name,hex] of Object.entries(a.palette)){
       const chip=el('i');chip.title=name+' '+hex;chip.style.backgroundColor=hex;colors.append(chip);
     }
     box.append(colors);
   }
 }
 else if(a.versionsToPreview?.length){versions(a,box,sw);}
 else if(a.portrait&&view.ratio==='3:4'){
   const cfg=callConfig();const f=player(a);const p=new URLSearchParams(sourceQuery(a,cfg));
   if(view.second)p.set('frame',String(Math.round(view.second*(a.fps||30))));
   if(view.playing===false)p.set('playing','0');
   f.src='/preview/'+encodeURIComponent(a.id)+'?'+p;box.dataset.ratio='3:4';box.append(f);
   if(a.variations?.length>1)switches(sw,'镜头变体',[['','主镜头源码'],...a.variations.map((v,i)=>[i,v.label])],view.variation==null?'':String(view.variation),v=>{view.variation=v===''?null:Number(v);view.second=0;paint();renderPane();});
 }
 else if(a.engine==='atlas-study'){window.showAtlasStudy(box,a);}
 else if(a.kind==='font'){const t=el('span','永远出发。 Aa 01239','type');t.style.fontFamily='"'+a.family+'",sans-serif';loadFont(a);box.append(t);}
 else if(a.variations?.length){const row=a.variations[view.variation||0],url=row.url;if(row.type==='player'){const f=player(a);f.src=url;box.append(f);}else movie(box,url);if(a.variations.length>1)switches(sw,'镜头变体',a.variations.map((v,i)=>[i,v.label]),String(view.variation||0),v=>{view.variation=Number(v);paint();renderPane();});}
 else if(a.preview){if(a.mediaType==='image'||a.id.startsWith('skills-')&&a.preview.startsWith('/api/media/')){const i=el('img');i.src=a.preview;i.alt=a.title;box.append(i);}else movie(box,a.preview);}
 else if(a.engine)box.append(player(a));else if(a.tokens){const strip=el('div',null,'swatch');Object.values(a.tokens).filter(x=>typeof x==='string'&&/^#[\da-f]{3,8}$/i.test(x)).slice(0,6).forEach(x=>{const i=el('i');i.style.background=x;strip.append(i);});box.append(strip);}
 else box.append(el('span','此条目提供调用说明与原始资料。','emptyStage'));
 if(a.portrait&&!a.hasReplica){
   const bar=el('div',null,'variantBar');bar.setAttribute('aria-label','预览和源码画幅');
   for(const [r,name] of [['native','原始画幅'],['3:4','竖屏 3∶4']]){
     const button=btn(name,()=>{if(r===view.ratio)return;const v=box.querySelector('video');if(v&&v.readyState){view.second=v.currentTime;view.playing=!v.paused;}view.ratio=r;paint();renderPane();},'variantButton');
     button.dataset.ratio=r;button.setAttribute('aria-pressed',String(view.ratio===r));bar.append(button);
   }
   sw.prepend(bar);
 }
 if(a.palette){
   const tools=el('div',null,'paletteTools');
   for(const [name,hex] of Object.entries(a.palette)){
     const b=btn('',()=>copy(hex),'paletteColor'),chip=el('i');
     chip.style.backgroundColor=hex;chip.setAttribute('aria-hidden','true');b.setAttribute('aria-label','复制'+name+' '+hex);
     b.append(chip,el('span',name),el('code',hex));tools.append(b);
   }
   tools.append(btn('复制整组色号',()=>copy(Object.entries(a.palette).map(([name,hex])=>name+' '+hex).join('\n'))));
   $('#paletteActions').append(tools);
 }
}
function callConfig(){const a=current;let cfg={...view.config};if(a.versionsToPreview?.length){Object.assign(cfg,{ratio:view.ratio,variant:view.variant});if(view.style)cfg.style=view.style;else delete cfg.style;}if(a.portrait&&view.ratio==='3:4'){cfg.asset=a.id;cfg.version=a.version;cfg.variant=view.variant;cfg.ratio='3:4';}
 if(a.variations?.length){const v=a.variations[view.variation??0];if(view.ratio==='3:4'){if(view.variation!=null)cfg.variation=v.key;}else if(v.hasCode)cfg.variation=v.key;else cfg.preview=v.url;}if(view.binding&&(!a.hasReplica||view.variant==='original'))cfg.style=view.binding;
 if(cfg.ratio==='3:4'){cfg.entry='LibraryAsset';cfg.publicDirectory=a.portrait.publicDirectory;cfg.sourceEntry='/api/code/'+a.id+'?'+sourceQuery(a,cfg);}
 return cfg;}
function sub(p,s){p.append(el('h3',s));}
async function renderPane(){const a=current;if(!a)return;const turn=++activeStep;document.querySelectorAll('[data-tab]').forEach(b=>b.classList.toggle('on',b.dataset.tab===tab));const p=$('#pane');p.replaceChildren();
 if(a.kind==='sound')return soundPane(p,a,tab);
 if(a.kind==='resource'&&tab!=='ledger')return resourcePane(p,a,tab);
 if(tab==='use'){let cfg=callConfig();if(a.hasPortrait&&cfg.ratio==='3:4'){const selected=await api('/api/config/'+a.id+'?'+sourceQuery(a,cfg));if(turn!==activeStep)return;cfg={...cfg,...selected};}sub(p,'调用配置');p.append(el('pre',json(cfg)));const actions=el('div',null,'actions');actions.append(btn('复制配置',()=>copy(json(cfg)),'primary'),btn('复制提示词',()=>copy(a.prompt||a.description||a.title)));if(a.kind==='template'||a.engine==='atlas-study'){
 const save=btn('保存配置',()=>{
 const file=new Blob([json(cfg)],{type:'application/json'});
 const fileUrl=URL.createObjectURL(file),anchor=link('',fileUrl);
 anchor.download=a.id+(cfg.ratio==='3:4'?'-3x4':'')+'.json';anchor.click();setTimeout(()=>URL.revokeObjectURL(fileUrl),5000);
 });actions.append(save);
 }
 p.append(actions);sub(p,'适用与绑定');const compatible=a.compatible?.length?a.compatible.join('、'):a.styles?.join('、');p.append(el('p',(compatible?'兼容范围　'+compatible+'。 ':'')+(a.instructions||a.description||'按原组件参数调用。').slice(0,380)));const adoptCnt=a.adoptions||a.decisions?.adopted||0;if(adoptCnt>0)p.append(el('p','采用次数　已采用 '+adoptCnt+' 次'));if(a.usedIn?.length)p.append(el('p','采用记录　'+a.usedIn.join('、')));
 if(a.tagLabels?.length){sub(p,'标签');const tags=el('div',null,'tagList');for(const name of a.tagLabels)tags.append(el('span',name));p.append(tags);}
 if(a.prompt){sub(p,'提示词');p.append(el('p',a.prompt));}}
 else if(tab==='code'){
   const vertical=a.kind==='template'&&view.ratio==='3:4',cfg=callConfig(),v=a.variations?.[view.variation??0];
   const original='/api/code/'+encodeURIComponent(a.id)+'?'+sourceQuery(a,v?.hasCode?{variation:v.key}:{});
   const url=vertical?cfg.sourceEntry:original;
   sub(p,vertical?'竖屏 3∶4 合成源码':a.stylesheet?'配色样式表源码':a.kind==='font'?'字体配置':a.engine==='atlas-study'?'风格参数':'组件源码');
   p.append(el('p','版本　'+a.version),el('p',vertical?'竖屏合成':'入口　'+(a.symbol||a.id)));
   if(vertical)p.append(link('查看原幅源码',original));
   const response=await fetch(url);if(turn!==activeStep)return;
   if(!response.ok){p.append(el('p','读取源码失败，请重新打开。'));return;}
   const text=await response.text();if(turn!==activeStep)return;
   p.append(btn('复制完整源码',()=>copy(text),'primary'),el('pre',text.slice(0,3800)));
   if(vertical){const dl=link('保存竖屏源码',url);dl.download=a.id+'-3x4.mjs';p.append(dl);}
   if(a.deps){sub(p,'依赖');p.append(el('pre',json(a.deps)));}if(a.motionDesign){sub(p,'运动设计');p.append(el('pre',json(a.motionDesign)));}if(a.preset?.length)p.append(el('p','含作者预设。'));}

 else{const f=el('form');const project=label(f,'项目',el('input')),shot=label(f,'镜头号',el('input')),context=label(f,'使用语境',el('input')),status=el('select');select(status,[['adopted','最终采用'],['tested','已经试镜'],['proposed','候选'],['rejected','放弃']]);label(f,'决定',status);const note=label(f,'采用或替换的原因',el('input'));project.value=localStorage.getItem('lastProject')||'';context.placeholder='例如，群体中锁定一个目标';f.append(btn('保存记录',async()=>{if(!project.value.trim()||!shot.value.trim())throw Error('请填写项目与镜头号');await post('/api/choices',{asset:a.id,project:project.value,shot:shot.value,context:context.value,note:note.value,decision:status.value,style:view.style||view.binding||''});localStorage.setItem('lastProject',project.value);toast('已记录');}));p.append(f,el('p','同一项目、镜头、素材和风格重复保存只计一次。'));
 if(a.kind!=='resource')p.append(btn('从库中删除…',()=>removeAsset(a),'danger'));
 }}
async function openAsset(id,initial={},signal){
 const stamp=++seq;
 const [a,cfg]=await Promise.all([api('/api/assets/'+id,{signal}),api('/api/config/'+id,{signal})]);
 if(stamp!==seq||signal?.aborted)return;
 current=a;
 const choice=signal?initial.candidateConfig:null;
 const useBinding=!a.hasReplica||(choice&&a.id!=='account-wall');
 view={variant:initial.variant==='geometry'?'geometry':'original',
   ratio:(initial.ratio||formatPicker.value)==='3:4'?'3:4':a.hasReplica?'4:3':'native',
   style:initial.variant==='geometry'?(initial.style||''):(initial.style||cfg.style||''),
   originalStyle:initial.style||cfg.style||'',binding:useBinding?initial.style||'':'',config:{...cfg,...choice}};
 const variation=a.variations?.findIndex(v=>v.key===initial.variation);
 if(variation>=0)view.variation=variation;
 tab='use';
 const sound=a.kind==='sound',resource=a.kind==='resource';
 if(sound)stopSound();
 detail.querySelector('[data-tab="use"]').textContent=sound?'制作引用':'调用';
 detail.querySelector('[data-tab="ledger"]').hidden=sound;
 detail.querySelector('[data-tab="code"]').textContent=sound?'来源与许可':a.origin==='objaverse'?'目录来源':a.kind==='font'?'字体配置':'源码';
 const origin=$('#dOrigin');
 origin.hidden=!sound&&!resource;
 origin.textContent=origin.hidden?'':[origins[a.origin],ST[a.status]].filter(Boolean).join('　/　');
 const close=detail.querySelector('[data-close]');
 close.title=choice?'关闭试播，返回选型结果':'关闭';
 close.setAttribute('aria-label',close.title);
 $('#dTitle').textContent=a.title;$('#dDesc').textContent=a.description||'';
 if(!detail.open)detail.showModal();detail.scrollTop=0;
 paint();await renderPane();
}
const post=(url,body)=>api(url,{method:'POST',headers:{'Content-Type':'application/json'},body:json(body)});
async function removeAsset(a){const b=showForm('删除素材');b.append(el('p','将「'+a.title+'」移出素材库，保留其制作记录。'),btn('确认删除',async()=>{await api('/api/assets/'+a.id,{method:'DELETE'});form.close();detail.close();await refresh();},'danger'));}
async function refresh(k,filters={}){
 const initialQuery=$('#q').value;
 updateStats(await api('/api/stats'));
 if($('#q').value!==initialQuery)filters={...filters,q:$('#q').value};
 return switchKind(k||kind,filters);}
const initialFilters=Object.fromEntries(new URLSearchParams(location.search));
refresh(Object.hasOwn(K,initialFilters.kind)?initialFilters.kind:kind,initialFilters)
 .then(()=>{if(initialFilters.asset)return openAsset(initialFilters.asset,initialFilters);})
 .catch(e=>{document.querySelector('#grid').textContent=e.message;});

for(const [variant,ratio,title,aspect] of compareModes){$('#heroViews').append(btn(title+' '+aspect,()=>openAsset('account-wall',{variant,ratio})));}

$('#heroViews').append(btn('查看全部复刻模板',()=>{$('#status').value='replica';return load();}));
