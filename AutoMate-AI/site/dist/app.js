const $ = id => document.getElementById(id);
let cars = [];
let availability=null, searchVersion=0;
let selected=null, priced=false, pending='';
const money=n=>'₹'+n.toLocaleString('en-IN');
const ist=v=>Date.parse(v+':00+05:30');
const fmt=n=>new Date(n+19800000).toISOString().slice(0,16);
const tomorrow=fmt(Date.now()+86400000).slice(0,10);
$('start').value=tomorrow+'T09:00';
$('end').value=fmt(Date.now()+2*86400000).slice(0,10)+'T09:00';
function days(){
  const start=ist($('start').value), end=ist($('end').value);
  return start>Date.now() && end>start ? Math.ceil((end-start)/86400000):0;
}
function render(){
  $('cars').replaceChildren();
  for(const c of cars.filter(x=>(!$('brand').value || x.brand===$('brand').value) && ($('filter').selectedIndex===0||x.gear===$('filter').value))){
    const card=document.createElement('article');card.className='card';
    card.innerHTML='<img src="photos/'+c.image+'.jpg" alt="'+c.model+' model reference"><div class="info"><small>'+c.brand+' / '+c.body.toUpperCase()+'</small><h3>'+c.model+'</h3><p>'+c.gear+' · Vizag</p><div class="price"><strong>'+(priced&&days()?money(days()*c.rate)+' / trip':money(c.rate)+' / day')+'</strong><button>View car</button></div></div>';
    const unavailable=availability!==null&&!availability.some(row=>row.id===c.id);
    const photo=card.querySelector('img'),book=card.querySelector('button');
    if(unavailable){
      card.classList.add('reserved-car');const frame=document.createElement('div');frame.className='reserved-photo';photo.replaceWith(frame);frame.append(photo);const label=document.createElement('span');label.className='reserved-label';label.textContent='NOT AVAILABLE';frame.append(label);book.textContent='Not available';book.disabled=true;book.title='Reserved for the selected dates';$('cars').append(card);continue;
    }
    book.onclick=()=>detail(c);photo.tabIndex=0;photo.setAttribute('role','button');photo.setAttribute('aria-label','View '+c.model+' and book');photo.onclick=()=>detail(c);photo.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();detail(c);}};$('cars').append(card);
  }
}
async function detail(c){
  selected=c;
  const d=days(), base=d*c.rate;
  if(d){
    try{
      const rows=await api('quote',{pickup:$('start').value,dropoff:$('end').value});
      if(!rows.some(row=>row.id===c.id)){availability=rows;render();$('status').textContent='This car is reserved for the selected dates. Choose another car.';return;}
    }catch(error){$('status').textContent=error.message;return;}
  }
  const el=$('vehicle');
  el.innerHTML='<img src="photos/'+c.image+'.jpg" alt="'+c.model+' reference photo"><div class="vehicle-heading"><small>'+c.brand+'</small><h2>'+c.model+'</h2><p>'+c.gear+' · '+c.body+' · '+c.fuel+' · Vizag · '+money(c.rate)+'/day</p></div><h3>Condition & known issues</h3><p>Inspection pending. Exterior damage, interior wear, tyres, odometer and service history have not been reported for this demo car. Ask the owner for dated photos and an inspection at pickup.</p><h3>Your trip</h3><p>'+(d?$('start').value.replace('T',' ')+' to '+$('end').value.replace('T',' ')+' IST<br>'+d+' billable day(s) · '+money(base)+' base hire · '+(120*d)+' km included.<br>Refundable deposit ₹2,000 · '+money(base+2000)+' at pickup.':'Select a future pickup and a later return.')+'</p><p>Extra distance ₹10/km. Renter pays fuel and tolls.</p>';
  if(d){
    const form=document.createElement('form');
    form.className='request-form';
    form.innerHTML='<label>Your name or alias<input name="alias" required maxlength="80" autocomplete="given-name"></label><label>Mobile number<input name="phone" type="tel" autocomplete="tel" required maxlength="32" placeholder="+91" aria-describedby="phoneReason"></label><span id="phoneReason">The rental owner can use this number to arrange your pickup.</span><button class="dark">Request this car</button><p role="status"></p>';
    const button=form.querySelector('button'), message=form.querySelector('p');
    const trip={pickup:$('start').value,dropoff:$('end').value};
    const token=crypto.randomUUID();
    form.onsubmit=async event=>{
      event.preventDefault();
      button.disabled=true;
      try{
        await sessionReady();
        const receipt=await api('book',{...trip,vehicle:c.id,alias:form.elements.alias.value,phone:form.elements.phone.value,token});
        message.textContent='Request #'+receipt.id+' submitted for owner review. Open My bookings to check the decision.';
        form.elements.alias.disabled=true;
        form.elements.phone.disabled=true;
        button.textContent='Request submitted';
        availability=await api('quote',trip).catch(()=>null);render();
      }catch(error){message.textContent=error.message;button.disabled=false;}
    };
    el.append(form);
  }else{
    const dates=document.createElement('a');
    dates.href='#trip';dates.textContent='Choose dates';
    dates.onclick=()=>$('details').close();
    el.append(dates);
  }
  const ask=document.createElement('button');ask.className='primary';ask.textContent='Ask about this car';
  ask.onclick=()=>{$('details').close();chat('What would you like to know about the '+c.model+'?');};el.append(' ',ask);
  if(!$('details').open)$('details').showModal();
}
// Render a small safe Markdown subset using text nodes, never model-generated HTML.
function cleanMarkers(text){return String(text).replace(/\\(?=\*)/g,'').replace(/\*/g,'');}
function richInline(el,text){
  text=String(text).replace(/\\(?=\*)/g,'');
  for(const part of text.split(/(\*{1,3}[^*\n]+\*{1,3}|`[^`\n]+`)/g)){
    if(!part)continue;
    const mark=part.match(/^(\*{1,3})([^*\n]+)(\*{1,3})$/);
    if(mark){const node=document.createElement(mark[1].length>=2?'strong':'em');node.textContent=cleanMarkers(mark[2]);el.append(node);}
    else if(part.startsWith('`')&&part.endsWith('`')){const node=document.createElement('code');node.textContent=cleanMarkers(part.slice(1,-1));el.append(node);}
    else el.append(document.createTextNode(cleanMarkers(part)));
  }
}
function bubble(text,kind=''){
  const el=document.createElement('div');el.className='bubble '+kind;
  if(kind==='user')el.textContent=text;
  else{
    const lines=String(text).replace(/\\(?=\*)/g,'').split(/\r?\n/);let list=null;
    for(let i=0;i<lines.length;i++){
      const line=lines[i].trim();if(/^\*{3,}$/.test(line))continue;if(!line){list=null;continue;}
      if(line.includes('|')&&i+1<lines.length&&/^\s*\|?\s*:?-{3,}/.test(lines[i+1])){
        const wrap=document.createElement('div');wrap.className='chat-table-wrap';const table=document.createElement('table');const cells=l=>l.trim().replace(/^\||\|$/g,'').split('|').map(x=>x.trim());
        const header=cells(line);const thead=table.createTHead(),hr=thead.insertRow();for(const h of header){const th=document.createElement('th');richInline(th,h);hr.append(th);}
        const tbody=table.createTBody();i+=2;while(i<lines.length&&lines[i].includes('|')&&lines[i].trim()){const row=tbody.insertRow();for(const c of cells(lines[i]))richInline(row.insertCell(),c);i++;}i--;wrap.append(table);el.append(wrap);list=null;continue;
      }
      const bullet=line.match(/^(?:[-*+] |\d+\. )(.*)$/);if(bullet){const tag=/^\d/.test(line)?'ol':'ul';if(!list||list.tagName.toLowerCase()!==tag){list=document.createElement(tag);el.append(list);}const li=document.createElement('li');richInline(li,bullet[1]);list.append(li);continue;}
      list=null;const h=line.match(/^#{1,6}\s+(.*)$/);const node=document.createElement(h?'h4':'p');richInline(node,h?h[1]:line);el.append(node);
    }
  }
  $('messages').append(el);el.scrollIntoView({block:'nearest'});
}
function prompts(items){$('suggestions').replaceChildren();for(const t of items){const b=document.createElement('button');b.textContent=t;b.onclick=()=>answer(t);$('suggestions').append(b);}}
function chat(greeting){$('chat').showModal();if(greeting||!$('messages').children.length)bubble(greeting||'Where would you like to start? I can compare cars, explain a rate or help check a trip.');prompts(['Check availability','Compare cars','Car condition','Book a car']);}
let inlineBooking=null, comparisonPanel=null;
function clearComparison(){if(comparisonPanel){comparisonPanel.remove();comparisonPanel=null;}}
function chatTrip(){const f=inlineBooking?.querySelector('form')?.elements;return {pickup:f?.pickup.value||$('start').value,dropoff:f?.dropoff.value||$('end').value};}
function tripDays(t){const a=ist(t.pickup),b=ist(t.dropoff);return a>Date.now()&&b>a?Math.ceil((b-a)/86400000):0;}
function chatCarCards(rows,checked=false,scope=null,summary=""){
  clearComparison();const panel=document.createElement('section');panel.className='chat-comparison';comparisonPanel=panel;
  if(summary){const intro=document.createElement('p');intro.className='comparison-summary';intro.textContent=summary;panel.append(intro);}
  const grid=document.createElement('div');grid.className='chat-car-grid';
  const candidates=scope|| (checked?cars:rows.map(row=>cars.find(c=>c.id===row.id)).filter(Boolean));
  const more=document.createElement('button');more.type='button';more.className='chat-more';
  let shown=0;
  function showBatch(){
  for(const car of candidates.slice(shown,shown+6)){
    const unavailable=checked&&!rows.some(row=>row.id===car.id);
    const b=document.createElement('article');b.className='chat-car';b.dataset.vehicle=car.id;
    const img=document.createElement('img');img.src='photos/'+car.image+'.jpg';img.alt=car.model+' reference photo';
    const label=document.createElement('strong');label.textContent=car.model;
    const rate=document.createElement('span');const quote=rows.find(r=>r.id===car.id);rate.textContent=checked&&quote?money(quote.total)+' base hire':money(car.rate)+'/day';
    const specs=document.createElement('span');specs.className='chat-car-specs';specs.textContent=car.fuel+' / '+car.gear;
    const pickup=document.createElement('span');pickup.className='chat-car-total';pickup.textContent=checked&&quote?money(quote.total+2000)+' at pickup':'';
    const action=document.createElement('button');action.type='button';action.className='chat-car-action';action.textContent=unavailable?'Not available':'Book this car';
    if(unavailable){action.disabled=true;b.classList.add('reserved-car');const frame=document.createElement('div');frame.className='reserved-photo';const mark=document.createElement('span');mark.className='reserved-label';mark.textContent='NOT AVAILABLE';frame.append(img,mark);b.append(frame,label,specs,rate,pickup,action);}else{b.append(img,label,specs,rate,pickup,action);action.onclick=()=>inlineBook(car);img.onclick=()=>inlineBook(car);img.classList.add('chat-bookable-photo');}grid.append(b);
  }
  shown=Math.min(shown+6,candidates.length);more.hidden=shown>=candidates.length;more.textContent='Show more cars ('+(candidates.length-shown)+')';
  }
  more.onclick=showBatch;showBatch();panel.append(grid,more);$('messages').append(panel);if(inlineBooking)$('messages').append(inlineBooking);panel.scrollIntoView({block:'nearest'});
}
async function chooseChatCar(){
  const t=chatTrip();
  if(!tripDays(t)){chatCarCards(cars,false,null,'Choose a car, then set your dates inside the chat.');return;}
  try{const rows=await api('quote',t);chatCarCards(rows,true,null,rows.length+' of '+cars.length+' cars available for your dates.');}
  catch(error){bubble(error.message);}
}
function inlineBook(car){
  if(inlineBooking?.dataset.busy==='true')return;
  if(inlineBooking?.dataset.vehicle===car.id){inlineBooking.scrollIntoView({block:'nearest'});return;}
  const prior=chatTrip();selected=car;
  if(inlineBooking)inlineBooking.remove();
  const panel=document.createElement('section');panel.className='chat-booking';panel.dataset.vehicle=car.id;inlineBooking=panel;
  const head=document.createElement('div');head.className='chat-booking-head';
  const photo=document.createElement('img');photo.src='photos/'+car.image+'.jpg';photo.alt=car.model+' reference photo';
  const heading=document.createElement('div');const title=document.createElement('h3');title.textContent=car.brand+' '+car.model;const sub=document.createElement('p');sub.textContent=car.id+' / '+money(car.rate)+'/day / '+car.gear;heading.append(title,sub);head.append(photo,heading);panel.append(head);
  const form=document.createElement('form');form.className='request-form chat-request-form';
  form.innerHTML='<div class="chat-dates"><label>Pickup (IST)<input name="pickup" type="datetime-local" required></label><label>Return (IST)<input name="dropoff" type="datetime-local" required></label></div><p class="chat-quote" aria-live="polite"></p><label>Your name or alias<input name="alias" autocomplete="given-name" maxlength="80" required></label><label>Mobile number<input name="phone" type="tel" autocomplete="tel" maxlength="32" placeholder="+91" required></label><small>Your number is shared with the rental owner for pickup arrangements.</small><button class="dark" type="submit">Request this car</button><button class="chat-back" type="button">Choose another car</button><p class="chat-result" role="status"></p>';
  const f=form.elements, button=form.querySelector('[type=submit]'), note=form.querySelector('.chat-result'), quote=form.querySelector('.chat-quote');
  f.pickup.value=prior.pickup;f.dropoff.value=prior.dropoff;
  let token=crypto.randomUUID(),version=0;
  async function refresh(){
    const v=++version;button.disabled=true;quote.textContent='Checking availability...';
    const start=ist(f.pickup.value),end=ist(f.dropoff.value),d=Math.ceil((end-start)/86400000);
    if(!(start>Date.now()&&end>start)){quote.textContent='Choose a future pickup and a later return.';return;}
    try{const rows=await api('quote',{pickup:f.pickup.value,dropoff:f.dropoff.value});if(v!==version||!panel.isConnected)return;
      const match=rows.find(r=>r.id===car.id);if(!match){quote.textContent='Reserved for these dates. Change dates or choose another car.';return;}
      quote.textContent=money(match.total)+' base hire | '+(120*d)+' km included | '+money(2000)+' refundable deposit | '+money(match.total+2000)+' at pickup. Fuel and tolls separate.';button.disabled=false;
    }catch(error){if(v===version)quote.textContent=error.message;}
  }
  f.pickup.onchange=f.dropoff.onchange=()=>{token=crypto.randomUUID();clearComparison();refresh();};
  form.querySelector('.chat-back').onclick=()=>{if(panel.dataset.busy==='true')return;panel.remove();inlineBooking=null;chooseChatCar();};
  form.onsubmit=async e=>{
    e.preventDefault();if(button.disabled||panel.dataset.busy==='true')return;
    const trip={pickup:f.pickup.value,dropoff:f.dropoff.value};panel.dataset.busy='true';button.disabled=true;note.textContent='Submitting for owner review...';
    for(const input of form.querySelectorAll('input'))input.disabled=true;
    try{await sessionReady();const receipt=await api('book',{...trip,vehicle:car.id,alias:f.alias.value,phone:f.phone.value,token});
      panel.dataset.busy='false';inlineBooking=null;clearComparison();
      panel.replaceChildren(head);const result=document.createElement('p');result.className='chat-success';result.textContent='Request #'+receipt.id+' submitted. Awaiting owner approval.';panel.append(result);
      const history=document.createElement('button');history.className='dark';history.type='button';history.textContent='View my bookings';history.onclick=async()=>{$('chat').close();await $('history').onclick();};panel.append(history);
      bubble('Your request has been submitted for owner review. I can still help with rental questions.');prompts(['Trip price','Deposit & fuel','Car condition']);
      if(trip.pickup===$('start').value&&trip.dropoff===$('end').value){availability=await api('quote',trip).catch(()=>null);render();}
    }catch(error){panel.dataset.busy='false';note.textContent=error.message;for(const input of form.querySelectorAll('input'))input.disabled=false;await refresh();}
  };
  panel.append(form);$('messages').append(panel);prompts(['Check availability','Compare cars','Car condition']);panel.scrollIntoView({block:'nearest'});refresh();
}
let previousExchange='', replying=false;
async function answer(text){
  if(replying)return;
  const duplicate=/^(compare cars|check availability|book a car)$/i.test(text.trim());
  if(!duplicate||!comparisonPanel&&!inlineBooking)bubble(text,'user');
  const q=text.toLowerCase().replace(/[\u2010-\u2015\u2212]/g,'-');
  const named=cars.filter(c=>q.includes(c.id.toLowerCase())||q.includes(c.model.toLowerCase()));
  const isBooking=/^(?:please\s+)?(?:i (?:want|would like) to\s+)?(?:book|reserve|rent)(?:\s|$)/.test(q) && !q.includes('?');
  if(named.length===1&&!inlineBooking)selected=named[0];
  if(/^(?:please\s+)?(?:i (?:want|would like) to\s+)?(?:book|reserve|rent)(?:\s|$)/.test(q) && !q.includes('?')){
    replying=true;try{if(named.length>1||!selected){await chooseChatCar();return;}
    inlineBook(named[0]||selected);return;}finally{replying=false;}
  }
  replying=true;$('chatForm').querySelector('button').disabled=true;
  try{
    const data={question:text,vehicle:selected?.id||'',...chatTrip(),context:previousExchange};
    if(q==='check availability'){
      if(!tripDays(data)){bubble('Choose future pickup and return dates first.');return;}
      const rows=await api('quote',{pickup:data.pickup,dropoff:data.dropoff});
      chatCarCards(rows,true,null,rows.length+' of '+cars.length+' cars available for your selected dates. Pickup price includes the refundable deposit.');prompts(['Compare cars','Book a car']);return;
    }
    const comparison=/\b(compare|comparison|versus|vs\.?|list all|show all|all cars|fleet prices)\b/.test(q)&&!/\b(cancel|refund|insurance|condition|damage|mileage|safety)\b/.test(q);
    if(comparison){
      let scope=named.length>1?named:cars;
      const focused=q==='compare cars'&&selected;
      if(focused)scope=[selected,...cars.filter(c=>c.id!==selected.id&&c.body===selected.body).sort((a,b)=>Math.abs(a.rate-selected.rate)-Math.abs(b.rate-selected.rate)).slice(0,3)];
      const body=['suv','hatchback','sedan','mpv'].find(v=>new RegExp('\\b'+v+'s?\\b').test(q));
      if(body&&named.length<2)scope=scope.filter(c=>c.body.toLowerCase()===body);
      for(const spec of ['diesel','petrol','automatic','manual'])if(new RegExp('\\b'+spec+'\\b').test(q)&&named.length<2)scope=scope.filter(c=>[c.gear.toLowerCase(),c.fuel.toLowerCase()].includes(spec));
      if(!scope.length){bubble('No cars match those filters. Try a different type or transmission.');return;}
      const d=tripDays(data);
      if(d){
        const rows=await api('quote',{pickup:data.pickup,dropoff:data.dropoff});const count=scope.filter(c=>rows.some(r=>r.id===c.id)).length;
        chatCarCards(rows,true,scope,(focused?'Similar cars to '+selected.model+' ? ':'')+count+' of '+scope.length+' available for '+d+' day(s). '+data.pickup.replace('T',' ')+' to '+data.dropoff.replace('T',' ')+' IST. Deposit '+money(2000)+' refundable; '+120*d+' km included. Fuel and tolls separate.');
      }else{chatCarCards(scope,false,scope,'Compare '+scope.length+' cars by daily rate. Select future dates for availability.');}
      previousExchange=text.slice(0,250)+' | Compared '+scope.length+' cars using the fleet calendar.';prompts(['Check availability','Book a car','Show all cars','Deposit & fuel']);return;
    }
    const result=await api('ask',data);
    bubble(result.answer);
    previousExchange=text.slice(0,250)+' | '+result.answer.slice(0,550);
    prompts(['Trip price','Deposit & fuel','Car condition','Book a car']);
  }catch(error){bubble(error.message);}
  finally{replying=false;$('chatForm').querySelector('button').disabled=false;}
}
$('chatForm').onsubmit=e=>{e.preventDefault();const v=$('question').value.trim();if(v&&!replying){answer(v);$('question').value='';}};
async function api(action,data={}){
  let response;
  try{
    response=await fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  }catch{throw new Error('The booking desk is offline. Try again shortly.');}
  if(!response.headers.get('content-type')?.includes('application/json'))throw new Error('The booking service is unavailable at this address.');
  const result=await response.json();
  if(!response.ok)throw new Error(result.error || 'Please retry.');
  return result;
}
let sessionPromise;
function sessionReady(){
  if(!sessionPromise)sessionPromise=api('bookings').catch(error=>{sessionPromise=null;throw error;});
  return sessionPromise;
}
$('history').onclick=async()=>{
  if(!$('receipts').open)$('receipts').showModal();
  const list=$('bookingList');list.textContent='Checking the calendar...';
  try{
    await sessionReady();
    const rows=await api('bookings');
    list.replaceChildren();
    if(!rows.length){
      const empty=document.createElement('section');
      empty.className='empty-bookings';
      empty.innerHTML='<h3>No trips booked yet</h3><p>Pick your dates and request a car. You can follow its approval here.</p><a class="dark" href="#trip">Find a car</a>';
      empty.querySelector('a').onclick=()=>$('receipts').close();
      list.append(empty);
    }
    const stamp=new Intl.DateTimeFormat('en-IN',{day:'numeric',month:'short',year:'numeric',hour:'numeric',minute:'2-digit',timeZone:'Asia/Kolkata'});
    for(const row of rows){
      const card=$('bookingCard').content.cloneNode(true);
      const car=cars.find(item=>item.id===row.vehicle);
      const photo=card.querySelector('img');
      if(car)photo.src='photos/'+car.image+'.jpg';else photo.remove();
      card.querySelector('.booking-ref').textContent='Request #'+row.id;
      card.querySelector('h3').textContent=row.model;
      const badge=card.querySelector('.booking-state');
      badge.dataset.state=row.status;
      badge.textContent=({pending:'Awaiting approval',approved:'Approved',declined:'Declined',returned:'Returned',cancelled:'Cancelled'})[row.status]||row.status;
      const [start,end,price]=card.querySelectorAll('dd');
      start.textContent=stamp.format(ist(row.pickup.replace(' ','T')));
      end.textContent=stamp.format(ist(row.dropoff.replace(' ','T')));
      price.textContent=money(row.total);
      if(['approved','pending'].includes(row.status)){
        const cancel=row.status==='pending';
        const button=document.createElement('button');
        button.className='dark';button.textContent=cancel?'Cancel booking':'Return car';
        button.onclick=async()=>{
          if(!confirm(cancel?'Cancel your pending request for '+row.model+'?':'Return '+row.model+' and release this reservation now?'))return;
          button.disabled=true;
          try{await api(cancel?'cancel':'return',{id:String(row.id)});if(days()){availability=await api('quote',{pickup:$('start').value,dropoff:$('end').value}).catch(()=>null);render();}await $('history').onclick();}
          catch(error){button.disabled=false;button.after(document.createTextNode(error.message));}
        };
        card.querySelector('article').append(button);
      }
      list.append(card);
    }
  }catch(error){list.textContent=error.message;}
};
$('trip').onsubmit=async e=>{
  e.preventDefault();
  const version=++searchVersion;
  $('status').textContent='Checking the calendar...';
  try{
    const rows=await api('quote',{pickup:$('start').value,dropoff:$('end').value});
    if(version!==searchVersion)return;
    availability=rows;priced=true;render();
    $('status').textContent=rows.length?rows.length+' available for '+days()+' billable day(s).':'No cars available. Try different dates.';
    $('fleet').scrollIntoView();
  }catch(error){if(version===searchVersion)$('status').textContent=error.message;}
};
async function refreshFleetAvailability(){
  const version=++searchVersion;
  if(!days()){availability=null;render();return;}
  try{const rows=await api('quote',{pickup:$('start').value,dropoff:$('end').value});if(version===searchVersion){availability=rows;render();}}
  catch(error){if(version===searchVersion){$('status').textContent=error.message;}}
}
for(const id of ['start','end'])$(id).oninput=()=>{availability=null;priced=false;$('status').textContent='';render();refreshFleetAvailability();};
$('brand').onchange=render;$('filter').onchange=render;document.querySelectorAll('.ask').forEach(b=>b.onclick=()=>chat());
document.querySelectorAll('.close').forEach(b=>b.onclick=()=>b.closest('dialog').close());
fetch('fleet.json').then(response=>{
  if(!response.ok)throw Error('Fleet could not load.');
  return response.json();
}).then(data=>{cars=data.sort((a,b)=>b.rate-a.rate||a.id.localeCompare(b.id));for(const brand of [...new Set(data.map(c=>c.brand))].sort())$('brand').add(new Option(brand,brand));render();refreshFleetAvailability();}).catch(()=>{$('status').textContent='Fleet unavailable. Refresh to try again.';});

if (['localhost','127.0.0.1'].includes(location.hostname)) {
  const ownerLink=$('ownerPortal');
  ownerLink.href='http://127.0.0.1:8766/';
  ownerLink.hidden=false;
}
