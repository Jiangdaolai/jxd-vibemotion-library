'use strict';

const picker=$('#selection');
const pickerChoices=new Map();
let pickerSession, trial;

function pickerRoute(){
  const route=history.state?.motionPicker;
  return route&&route.session===pickerSession?route:null;
}

function rememberPicker(asset='',replace=false){
  const state={...history.state,motionPicker:{session:pickerSession,asset}};
  if(replace)history.replaceState(state,'');
  else history.pushState(state,'');
}

function finishTrial(){
  if(!trial)return;
  const {button,scrollTop,request}=trial;
  trial=null;
  request.abort();
  if(form.open)form.close();
  if(detail.open)detail.close();
  if(picker.open&&button.isConnected){
    button.focus({preventScroll:true});
    picker.scrollTop=scrollTop;
  }
}

async function playChoice(entry){
  if(trial?.button===entry.button)return;
  trial?.request.abort();
  const request=new AbortController();
  trial={button:entry.button,scrollTop:picker.scrollTop,request};
  entry.button.focus({preventScroll:true});
  try{
    const cfg=entry.choice.config;
    await openAsset(entry.choice.asset,{...cfg,ratio:cfg.ratio||'native',candidateConfig:cfg},request.signal);
  }catch(err){
    if(request.signal.aborted)return;
    finishTrial();
    if(pickerRoute()?.asset)history.back();
    toast(err.message);
  }
}

detail.addEventListener('close',()=>{
  if(detail.open||!trial)return;
  finishTrial();
  if(pickerRoute()?.asset)history.back();
});
picker.addEventListener('close',()=>{
  if(picker.open)return;
  const route=pickerRoute();
  finishTrial();
  if(route)history.go(route.asset?-2:-1);
});
window.addEventListener('popstate',()=>{
  const route=pickerRoute();
  if(!route){
    finishTrial();
    if(picker.open)picker.close();
    return;
  }
  if(!picker.open)picker.showModal();
  if(!route.asset){finishTrial();return;}
  const entry=pickerChoices.get(route.asset);
  if(entry)playChoice(entry);
  else history.back();
});

$('#pick').onclick=()=>{
  pickerSession=crypto.randomUUID();
  pickerChoices.clear();
  const b=$('#selectionBody');
  b.replaceChildren();
  const mode=el('select');
  select(mode,[['shot','分镜描述'],['voice','口播原文']]);label(b,'输入类型',mode);
  const brief=label(b,'画面动作或口播',el('textarea'));brief.value=$('#q').value;
  const skin=label(b,'风格标识（可选）',el('input'));skin.placeholder='例如 style-grid（暗青细网格）';
  const ratio=label(b,'预览和源码画幅',el('select'));
  select(ratio,[['','原始画幅'],['3:4','竖屏 3∶4']]);ratio.value=formatPicker.value==='3:4'?'3:4':'';
  const answer=el('div');
  let searchNumber=0;
  b.append(btn('查找兼容模板',async()=>{
    const q=brief.value.trim();if(!q)throw Error('请先输入描述');
    const number=++searchNumber;
    pickerChoices.clear();answer.textContent='正在匹配…';
    const query=new URLSearchParams({[mode.value]:q,style:skin.value.trim(),ratio:ratio.value});
    try{
      const result=await api('/api/select?'+query);
      if(number!==searchNumber||!answer.isConnected)return;
      answer.replaceChildren(el('p','目录命中 '+result.matchedBeforeCompatibility+' 项。以下候选已核对源码入口与风格兼容性。','small'));
      if(result.resourceTotal){
        const params=new URLSearchParams({kind:'resource',q});
        answer.append(link('另有模型与动作 '+result.resourceTotal.toLocaleString()+' 项 ↗','/?'+params));
      }
      for(const choice of result.candidates){
        const button=btn('试播',()=>{
          rememberPicker(choice.asset,Boolean(pickerRoute()?.asset));
          return playChoice(pickerChoices.get(choice.asset));
        });
        pickerChoices.set(choice.asset,{button,choice});
        const row=el('section',null,'cue');
        row.append(el('h3',choice.title),el('p',choice.reason),el('small','已采用 '+choice.adoptions+' 次'),button,btn('复制配置',()=>copy(json(choice.config))));
        answer.append(row);
      }
      if(!result.candidates.length)answer.append(el('p','没有找到符合描述且兼容该风格的模板。'));
    }catch(err){if(number===searchNumber)answer.textContent=err.message;}
  },'primary'),answer);
  rememberPicker();
  picker.showModal();
  picker.scrollTop=0;
};
