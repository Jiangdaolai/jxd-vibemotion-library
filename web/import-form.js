document.querySelector('#import').onclick=()=>{
 const b=showForm('导入素材'),mode=el('select');
 const importKinds=['template','style','font'];
 select(mode,importKinds.map(k=>[k,K[k][0]]));mode.value=importKinds.includes(kind)?kind:'template';
 const title=label(b,'素材名称',el('input'));title.placeholder='例如，标题逐字展开';label(b,'素材库',mode);
 const templateType=el('select');select(templateType,[['source','标准组件'],['replica','已确认复刻 · 同源码横竖四版']]);label(b,'模板形态',templateType);
 const category=label(b,'分类',el('input')),tags=label(b,'标签（用顿号或逗号分隔）',el('input')),version=label(b,'版本',el('input'));version.value='1.0.0';
 const media=label(b,'样片、字体或图片',el('input'));media.type='file';
 const description=label(b,'提示词或使用说明',el('textarea'));const code=el('textarea');code.rows=5;const codeLabel=el('label','动效入口源码（默认导出一个组件）','formrow');codeLabel.append(code);b.append(codeLabel);
 const style=el('textarea');style.value='{}';const styleLabel=el('label','外观字段（结构化配置）','formrow');styleLabel.append(style);b.append(styleLabel);
 const compatibility=label(b,'可绑定的模板标识（多个用逗号分隔）',el('input'));
 const detail=el('details');detail.append(el('summary','从完整调用配置导入'));const read=label(detail,'配置文件',el('input'));read.type='file';read.accept='.json';const raw=label(detail,'完整素材配置',el('textarea'));raw.rows=6;read.onchange=async()=>{if(read.files[0])raw.value=await read.files[0].text();};b.append(detail);
 const toggle=()=>{codeLabel.hidden=mode.value!=='template';templateType.parentElement.hidden=mode.value!=='template';styleLabel.hidden=mode.value!=='style';compatibility.parentElement.hidden=mode.value!=='style';};mode.onchange=toggle;toggle();
 const err=el('p','','error');b.append(btn('导入到本地库',async()=>{try{
   let d;if(raw.value.trim())d=JSON.parse(raw.value);else{if(!title.value.trim())throw Error('请填写素材名称');const id=title.value.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'')||'asset-'+Array.from(title.value).map(c=>c.codePointAt(0).toString(36)).join('-');
   d={id,title:title.value.trim(),kind:mode.value,version:version.value,category:category.value,tags:tags.value.split(/[,，、]/).map(x=>x.trim()).filter(Boolean),description:description.value,prompt:description.value,code:code.value};if(d.kind==='style'){d.tokens=JSON.parse(style.value);d.compatible=compatibility.value.split(/[,，、]/).map(x=>x.trim()).filter(Boolean);}if(d.kind==='font')d.family=d.title;}
   if(!raw.value.trim()&&d.kind==='template'&&templateType.value==='replica')d.replica={approved:true,motion:'main.jsx'};
   if(media.files[0]){const file=media.files[0],base64=await new Promise((ok,fail)=>{const reader=new FileReader();reader.onload=()=>ok(String(reader.result).split(',')[1]);reader.onerror=fail;reader.readAsDataURL(file);});d.media={name:file.name,base64};}
   const a=await post('/api/import',d);form.close();await refresh(a.kind);await openAsset(a.id);
 }catch(e){err.textContent=e.message;}},'primary'),err);
};
