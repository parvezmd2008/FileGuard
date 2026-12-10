(() => {
'use strict';
const $ = id => document.getElementById(id);
const state = {folders:[], key:null, result:null, canAccept:false, busy:false, filter:'All'};
const text = (id,value) => $(id).textContent = value;
const node = (tag,cls,value) => { const e=document.createElement(tag); if(cls)e.className=cls; if(value!==undefined)e.textContent=value; return e; };
const date = value => value ? new Date(value).toLocaleString([], {month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'}) : 'Not checked';
const badgeClass = status => status==='Needs review'?'review':status==='Unchanged'?'clean':status==='Couldn’t check'?'error':'';
function notice(message) { text('notice',message); $('notice').hidden=!message; }
async function api(method,...args) {
 if(!window.pywebview?.api) throw new Error('Open FileGuard using Start-FileGuard.bat to access your folders.');
 const response=await window.pywebview.api[method](...args);
 if(!response.ok) throw new Error(response.error || 'The action could not be completed.');
 return response.data;
}
function controls() {
 document.querySelectorAll('button').forEach(b=>b.disabled=state.busy);
 $('auto').disabled=state.busy;
 $('accept').disabled=state.busy || !state.canAccept;
 $('busy').hidden=!state.busy;
}
async function action(label,task) {
 if(state.busy)return;
 state.busy=true; text('busy-title',label); controls(); notice('');
 try {await task();}
 catch(error) {
   state.canAccept=false; notice(error.message);
   if(label==='Checking your files') {
    state.result=null; renderResults();
    text('result-title','Couldn’t check this folder.');
    text('result-description','Your starting point is unchanged. Reconnect the folder or resolve the error above, then check again.');
   }
   try {await refresh(); if(state.key)await history();} catch (_) {}
 }
 finally {state.busy=false; controls();}
}
function renderFolders() {
 const list=$('folder-list'); list.replaceChildren();
 const query=$('search').value.trim().toLowerCase();
 const shown=state.folders.filter(f=>f.path.toLowerCase().includes(query));
 $('empty').hidden=state.folders.length>0;
 if(state.folders.length && !shown.length)list.append(node('p','', 'No folders match your search.'));
 for(const f of shown) {
  const row=node('button','folder-row'+(f.id===state.key?' selected':''));
  row.dataset.id=f.id; row.setAttribute('aria-pressed',String(f.id===state.key)); row.disabled=state.busy;
  const icon=node('span','folder-icon'); icon.innerHTML='<svg aria-hidden="true"><use href="#folder"/></svg>';
  const title=node('span','folder-text'); title.append(node('strong','',f.name),node('small','',f.path));
  const status=node('span',''); status.append(node('span','badge '+badgeClass(f.status),f.status),node('span','row-time',date(f.last)));
  row.append(icon,title,status); row.onclick=()=>select(f.id); list.append(row);
 }
 text('saved-count',state.folders.length); text('side-count',state.folders.length);
 text('review-count',state.folders.filter(f=>f.status==='Needs review').length);
 text('clean-count',state.folders.filter(f=>f.status==='Unchanged').length);
}
async function refresh() {state.folders=await api('snapshot'); renderFolders();}
function tabs(which) {
 $('changes-panel').hidden=which!=='changes'; $('history-panel').hidden=which!=='history';
 $('changes-tab').setAttribute('aria-selected',String(which==='changes'));
 $('history-tab').setAttribute('aria-selected',String(which==='history'));
}
async function history() {
 const rows=await api('details',state.key); const panel=$('history-panel'); panel.replaceChildren();
 for(const entry of rows) {
  const item=node('div','history-entry'); item.append(node('strong','',entry.status),node('time','',date(entry.time)));
  const lines=[];
  for(const [category,items] of Object.entries(entry.details)) {
   if(Array.isArray(items) && items.length) lines.push(category+': '+items.join(', '));
   else if(typeof items==='string')lines.push(items);
  }
  if(lines.length)item.append(node('p','',lines.join('\n')));
  panel.append(item);
 }
}
function renderResults() {
 $('results').replaceChildren(); $('filters').hidden=!state.result;
 if(!state.result)return;
 const messages={Changed:'Contents differ from your starting point.', Missing:'No longer present in this folder.', Added:'New since your starting point.'};
 let count=0;
 for(const [category,paths] of Object.entries(state.result)) {
  if(state.filter!=='All' && category!==state.filter)continue;
  for(const path of paths) {
   count++; const row=node('div','change-row'); row.append(node('span','badge '+(category==='Added'?'clean':'review'),category));
   const description=node('div'); description.append(node('strong','',path),node('small','',messages[category])); row.append(description); $('results').append(row);
  }
 }
 if(!count && state.filter!=='All') $('results').append(node('p','', 'No '+state.filter.toLowerCase()+' files in this check.'));
 document.querySelectorAll('[data-filter]').forEach(b=>b.classList.toggle('selected',b.dataset.filter===state.filter));
}
function resetResults() {
 state.result=null; state.canAccept=false; state.filter='All';
 text('result-title','Ready for a fresh look.');
 text('result-description','Check now to compare this folder with its saved starting point.');
 renderResults(); tabs('changes');
}
async function select(key) {
 if(state.busy)return;
 await action('Opening folder details',async()=>{
  state.key=key; $('auto').checked=false; resetResults();
  const folder=state.folders.find(f=>f.id===key);
  text('folder-name',folder.name); text('folder-path',folder.path); $('detail').hidden=false;
  renderFolders(); await history();
 });
 $('detail').scrollIntoView({behavior:'auto',block:'nearest'});
}
async function add() {
 await action('Saving a starting point',async()=>{
  const key=await api('add_folder');
  if(key) {await refresh(); notice('Starting point saved. Select the folder and run your first check.');}
 });
}
async function check() {
 if(!state.key)return;
 await action('Checking your files',async()=>{
  state.canAccept=false; const result=await api('check',state.key); state.result=result.result;
  const count=Object.values(state.result).reduce((n,a)=>n+a.length,0);
  state.canAccept=count>0; state.filter='All';
  text('result-title', count ? count+' file'+(count===1?'':'s')+' to review.' : 'Everything matches your starting point.');
  text('result-description', count ? 'Review the differences below. Accept only changes you recognize.' : result.files+' file'+(result.files===1?'':'s')+' checked. No content differences found.');
  renderResults(); tabs('changes'); await refresh(); await history();
 });
}
$('add').onclick=add; $('empty-add').onclick=add; $('check').onclick=check;
$('search').oninput=renderFolders;
$('accept').onclick=()=>action('Saving your reviewed changes',async()=>{
 if(await api('accept',state.key)) {state.canAccept=false; state.result=null; renderResults();
 text('result-title','Your new starting point is saved.'); text('result-description','Future checks will compare against the contents you just reviewed.');
 await refresh(); await history(); notice('Changes accepted. Your files were not modified.');}
});
$('forget').onclick=()=>action('Removing saved folder',async()=>{
 if(await api('forget',state.key)) {state.key=null; state.canAccept=false; $('auto').checked=false; $('detail').hidden=true; await refresh(); notice('Removed from FileGuard. Your files are untouched.');}
});
$('export').onclick=()=>action('Exporting your report',async()=>{const path=await api('export',state.key);if(path)notice('Report saved to '+path);});
$('open').onclick=()=>action('Opening your folder',()=>api('open_folder',state.key));
$('changes-tab').onclick=()=>tabs('changes'); $('history-tab').onclick=()=>tabs('history');
document.querySelectorAll('[data-filter]').forEach(b=>b.onclick=()=>{state.filter=b.dataset.filter;renderResults();});
const guide=()=>$('guide').showModal();
$('guide-nav').onclick=guide; $('footer-help').onclick=guide; $('close-guide').onclick=()=>$('guide').close();
$('workspace-nav').onclick=()=>window.scrollTo({top:0,behavior:'auto'});
setInterval(()=>{if($('auto').checked && state.key && !state.busy)check();},60000);
window.addEventListener('pywebviewready',()=>action('Opening your workspace',refresh));
if(window.pywebview?.api)action('Opening your workspace',refresh);
// Original Canvas motion, inspired by the Figma Glowing wave fill: sine curves + soft bloom.
const canvas=$('waves'),ctx=canvas.getContext('2d'),reduced=matchMedia('(prefers-reduced-motion: reduce)');
let paused=reduced.matches,frame=0,last=0;
function draw(time) {
 const rect=canvas.getBoundingClientRect(),dpr=Math.min(devicePixelRatio||1,2);
 if(canvas.width!==Math.round(rect.width*dpr)||canvas.height!==Math.round(rect.height*dpr)){canvas.width=Math.round(rect.width*dpr);canvas.height=Math.round(rect.height*dpr);}
 ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,rect.width,rect.height);
 for(let line=0;line<5;line++){
  ctx.beginPath();
  for(let x=0;x<=rect.width;x+=5){const envelope=Math.pow(x/rect.width,1.5);
   const y=rect.height*.73+Math.sin(x/125+time/1250+line*.38)*48*envelope+line*10;
   x?ctx.lineTo(x,y):ctx.moveTo(x,y);}
  ctx.strokeStyle=line%2?'#ff819d':'#ffb5d2';ctx.globalAlpha=.42;ctx.lineWidth=1.2;
  ctx.shadowColor='#fa3d7c';ctx.shadowBlur=14;ctx.stroke();
 }
 ctx.globalAlpha=1;
}
function animate(t){if(!paused && !document.hidden && t-last>33){draw(t);last=t;} frame=requestAnimationFrame(animate);}
function setMotion(value){paused=value;document.body.classList.toggle('motion-paused',paused);document.body.classList.toggle('motion-enabled',!paused);$('motion-toggle').setAttribute('aria-pressed',String(paused));text('motion-toggle',paused?'Enable background motion':'Pause background motion');draw(0);}
$('motion-toggle').onclick=()=>setMotion(!paused); reduced.addEventListener('change',e=>setMotion(e.matches));
setMotion(paused); frame=requestAnimationFrame(animate);
// Pointer glow and click rings are decorative; controls retain their native hit targets.
document.addEventListener('pointermove',event=>{
 if(paused)return;
 const button=event.target.closest('button');
 if(button && !button.disabled){const r=button.getBoundingClientRect();button.style.setProperty('--mx',(event.clientX-r.left)+'px');button.style.setProperty('--my',(event.clientY-r.top)+'px');}
});
document.addEventListener('pointerdown',event=>{
 if(paused)return;
 const button=event.target.closest('.primary,.secondary');
 if(!button || button.disabled)return;
 const r=button.getBoundingClientRect(),ring=document.createElement('span');ring.className='button-ripple';ring.setAttribute('aria-hidden','true');ring.style.left=(event.clientX-r.left)+'px';ring.style.top=(event.clientY-r.top)+'px';button.append(ring);setTimeout(()=>ring.remove(),650);
});
const hero=document.querySelector('.hero'),stage=document.querySelector('.seal-stage');
hero.addEventListener('pointermove',event=>{
 if(paused)return;
 const r=hero.getBoundingClientRect();stage.style.setProperty('--tilt-x',((event.clientX-r.left)/r.width*16-8)+'deg');stage.style.setProperty('--tilt-y',(-(event.clientY-r.top)/r.height*10+5)+'deg');
});
hero.addEventListener('pointerleave',()=>{stage.style.setProperty('--tilt-x','0deg');stage.style.setProperty('--tilt-y','0deg');});
})();
