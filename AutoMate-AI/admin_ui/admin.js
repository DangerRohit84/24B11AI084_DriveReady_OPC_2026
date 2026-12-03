const $ = id => document.getElementById(id);
let key = '', rows = [];
const notice = text => { $('message').textContent = text; };
function signOut(){
  key='';rows=[];$('rows').replaceChildren();$('counts').replaceChildren();
  $('desk').hidden=true;$('logout').hidden=true;$('gate').hidden=false;$('key').value='';notice('');
}
async function api(action, data={}){
  const res=await fetch('/api/'+action,{method:'POST',headers:{Authorization:'Bearer '+key,'Content-Type':'application/json'},body:JSON.stringify(data)});
  const result=await res.json();
  if(res.status===401)signOut();
  if(!res.ok)throw Error(result.error || 'Request failed.');
  return result;
}
function textNode(tag,text,cls){
  const el=document.createElement(tag);el.textContent=text;if(cls)el.className=cls;return el;
}
function render(){
  const state=$('filter').value, list=$('rows');list.replaceChildren();
  for(const r of rows.filter(r=>state==='all'||r.status===state||(state==='unsynced'&&['approved','returned'].includes(r.status)&&!r.synced))){
    const card=document.createElement('article'), top=document.createElement('div');top.className='top';
    top.append(textNode('h3','#'+r.id+' '+r.model),textNode('span',r.status,'state'));card.append(top);
    card.append(textNode('p',r.alias+' | '+(r.phone||'No mobile on record')),textNode('p',r.pickup+' to '+r.dropoff+' IST'),textNode('strong','Base hire '+new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:0}).format(r.total)));
    const actions=document.createElement('div');actions.className='actions';
    const add=(label,action,cls)=>{
      const b=textNode('button',label,cls);b.onclick=async()=>{
        if(action!=='sync'&&!confirm(label+' request #'+r.id+' for '+r.model+'?'))return;
        for(const button of actions.children)button.disabled=true;
        try{const result=await api(action,{id:r.id});notice(result.message);await load();}
        catch(error){notice(error.message);}
        finally{for(const button of actions.children)button.disabled=false;}
      };actions.append(b);
    };
    if(r.status==='pending'){add('Approve','approve');add('Decline','decline','secondary');}
    if(r.status==='approved')add('Return car','return','secondary');
    if(['approved','returned'].includes(r.status)){
      card.append(textNode('p',r.synced?'Google Sheets: synced':'Google Sheets: awaiting sync'));
      if(!r.synced)add('Sync to Sheets','sync');
    }
    card.append(actions);list.append(card);
  }
  if(!list.children.length)list.append(textNode('p','No requests in this view.'));
}
async function load(){
  const result=await api('list');rows=result.rows;
  $('connection').textContent=result.configured?'Configuration found. Check the connection to verify access.':'Setup required. Approvals are saved locally until you connect a workbook.';
  $('counts').replaceChildren(...['pending','approved','returned','declined'].map(s=>textNode('span',rows.filter(r=>r.status===s).length+' '+s)));
  render();
}
$('login').onsubmit=async e=>{
  e.preventDefault();key=$('key').value.trim();
  try{await load();$('key').value='';$('gate').hidden=true;$('logout').hidden=false;$('desk').hidden=false;notice('');}
  catch(error){notice(error.message);}
};
$('logout').onclick=signOut;
$('filter').onchange=render;
$('refresh').onclick=()=>load().then(()=>notice('Calendar refreshed.')).catch(e=>notice(e.message));
$('check').onclick=async()=>{try{notice((await api('check')).message);}catch(e){notice(e.message);}};
