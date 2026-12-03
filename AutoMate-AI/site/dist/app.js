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
  for(const c of cars.filter(x=>(!$('brand').value || x.brand===$('brand').value) && (!availability || availability.some(row=>row.id===x.id)) && ($('filter').selectedIndex===0||x.gear===$('filter').value))){
    const card=document.createElement('article');card.className='card';
    card.innerHTML='<img src="photos/'+c.image+'.jpg" alt="'+c.model+' model reference"><div class="info"><small>'+c.brand+' / '+c.body.toUpperCase()+'</small><h3>'+c.model+'</h3><p>'+c.gear+' · Vizag</p><div class="price"><strong>'+(priced&&days()?money(days()*c.rate)+' / trip':money(c.rate)+' / day')+'</strong><button>View car</button></div></div>';
    card.querySelector('button').onclick=()=>detail(c);$('cars').append(card);
  }
}
function detail(c){
  selected=c;
  const d=days(), base=d*c.rate;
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
function bubble(text,kind=''){const p=document.createElement('p');p.className='bubble '+kind;p.textContent=text;$('messages').append(p);p.scrollIntoView({block:'nearest'});}
function prompts(items){$('suggestions').replaceChildren();for(const t of items){const b=document.createElement('button');b.textContent=t;b.onclick=()=>answer(t);$('suggestions').append(b);}}
function chat(greeting){$('chat').showModal();if(greeting||!$('messages').children.length)bubble(greeting||'Where would you like to start? I can compare cars, explain a rate or help check a trip.');prompts(['Check availability','Compare cars','Car condition','Book a car']);}
async function answer(text){
  bubble(text,'user');let q=text.toLowerCase().replace(/[\u2010-\u2015\u2212]/g,'-');
  const words=q.split(/\W+/);
  const shortMatches=cars.filter(x=>words.includes(x.model.split(' ')[0].toLowerCase()));
  const c=cars.find(x=>q.includes(x.id.toLowerCase())) || cars.find(x=>q.includes(x.model.toLowerCase())) ||
    (words.includes('i10') && cars.find(x=>x.image==='i10')) ||
    (shortMatches.length===1 && shortMatches[0]);
  if(c){selected=c;if(pending){q+=' '+pending;pending='';}}
  const name=selected?.model, list=cars.map(x=>x.model+' · '+x.gear+' · '+money(x.rate)+'/day').join('\n');
  if(/condition|issue|scratch|damage|tyre|inspection|photo/.test(q)){
    if(!selected){pending='condition';bubble('Which car should I check?');prompts(cars.map(x=>x.model));return;}
    bubble(name+' has a model reference photo. Its inspection, damage and maintenance records are pending. Ask the owner for recent exterior, cabin and tyre photos before confirming.');
  }else if(/available|availability|free for/.test(q)){
    if(!days()){bubble('Choose future pickup and return dates in the trip picker first.');return;}
    try{
      const rows=await api('quote',{pickup:$('start').value,dropoff:$('end').value});
      const match=c?rows.filter(row=>row.id===c.id):rows;
      bubble(match.length?'Available for your selected dates:\n'+match.map(row=>row.model+' - '+money(row.total)+' base hire').join('\n'):'No matching car is available for those dates. Try a different car or change the dates.');
      prompts(match.length?match.map(row=>'Book '+row.model):['Compare cars']);
    }catch(error){bubble(error.message);}
    return;
  }else if(/book/.test(q)){
    if(!selected){pending='book';bubble('Which car would you like for your trip?');prompts(cars.map(x=>x.model));return;}
    $('chat').close();detail(selected);return;
  }else if(/fuel|petrol|diesel|cng|electric|hybrid/.test(q) && !/deposit|pays?|paid|charge|cost|included|policy|toll/.test(q)){
    if(!selected){pending='fuel type';bubble('Which car would you like the fuel type for?');prompts(cars.map(x=>x.model));return;}
    bubble(selected.brand+' '+name+' ('+selected.id+') uses '+selected.fuel.toLowerCase()+' in our demo fleet.');
  }else if(/deposit|fuel|distance|kilomet|allowance/.test(q))bubble('Demo terms: ₹2,000 refundable deposit, 120 km per billable day and ₹10 for each extra kilometre. Fuel and tolls are paid separately.');
  else if(/rate|price|cost|budget/.test(q)){
    if(!selected){pending='price';bubble('Which model would you like a quote for?');prompts(cars.map(x=>x.model));return;}
    bubble(name+' costs '+money(selected.rate)+'/day.'+(days()?' For the dates in your trip picker, '+days()+' billable day(s) totals '+money(selected.rate*days())+' base hire.':' Choose dates in the trip picker for a total.'));
  }else if(q==='compare cars'||q==='fleet'||q==='cars')bubble(list);
  else if(c)bubble('You selected '+name+'. Would you like its trip price, condition or booking details?');
  else {
    try {
      const result=await api('ask',{question:text,vehicle:selected?.id||'',pickup:$('start').value,dropoff:$('end').value});
      bubble(result.answer);
    } catch(error){bubble(error.message);}
  }
  prompts(['Trip price','Deposit & fuel','Car condition','Book a car']);
}
$('chatForm').onsubmit=e=>{e.preventDefault();const v=$('question').value.trim();if(v)answer(v);$('question').value='';};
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
      badge.textContent=({pending:'Awaiting approval',approved:'Approved',declined:'Declined',returned:'Returned'})[row.status]||row.status;
      const [start,end,price]=card.querySelectorAll('dd');
      start.textContent=stamp.format(ist(row.pickup.replace(' ','T')));
      end.textContent=stamp.format(ist(row.dropoff.replace(' ','T')));
      price.textContent=money(row.total);
      if(row.status==='approved'){
        const button=document.createElement('button');
        button.className='dark';button.textContent='Return car';
        button.onclick=async()=>{
          if(!confirm('Return '+row.model+' and release this reservation now?'))return;
          button.disabled=true;
          try{await api('return',{id:String(row.id)});await $('history').onclick();}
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
for(const id of ['start','end'])$(id).oninput=()=>{searchVersion++;availability=null;priced=false;$('status').textContent='';render();};
$('brand').onchange=render;$('filter').onchange=render;document.querySelectorAll('.ask').forEach(b=>b.onclick=()=>chat());
document.querySelectorAll('.close').forEach(b=>b.onclick=()=>b.closest('dialog').close());
fetch('fleet.json').then(response=>{
  if(!response.ok)throw Error('Fleet could not load.');
  return response.json();
}).then(data=>{cars=data.sort((a,b)=>b.rate-a.rate||a.id.localeCompare(b.id));for(const brand of [...new Set(data.map(c=>c.brand))].sort())$('brand').add(new Option(brand,brand));render();}).catch(()=>{$('status').textContent='Fleet unavailable. Refresh to try again.';});

if (['localhost','127.0.0.1'].includes(location.hostname)) {
  const ownerLink=$('ownerPortal');
  ownerLink.href='http://127.0.0.1:8766/';
  ownerLink.hidden=false;
}
