const $ = id => document.getElementById(id);
const cars = [
  {id:'VIZ-01',model:'Swift AMT',image:'swift',gear:'Automatic',body:'Hatchback',rate:2100},
  {id:'VIZ-02',model:'Grand i10 Nios AMT',image:'i10',gear:'Automatic',body:'Hatchback',rate:2350},
  {id:'VIZ-03',model:'Ertiga',image:'ertiga',gear:'Manual',body:'MPV',rate:3200}
];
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
  for(const c of cars.filter(x=>$('filter').selectedIndex===0||x.gear===$('filter').value)){
    const card=document.createElement('article');card.className='card';
    card.innerHTML='<img src="photos/'+c.image+'.jpg" alt="'+c.model+' model reference"><div class="info"><small>'+c.body.toUpperCase()+'</small><h3>'+c.model+'</h3><p>'+c.gear+' · Vizag</p><div class="price"><strong>'+(priced&&days()?money(days()*c.rate)+' / trip':money(c.rate)+' / day')+'</strong><button>View car</button></div></div>';
    card.querySelector('button').onclick=()=>detail(c);$('cars').append(card);
  }
}
function detail(c){
  selected=c;
  const d=days(), base=d*c.rate;
  const el=$('vehicle');
  el.innerHTML='<img src="photos/'+c.image+'.jpg" alt="'+c.model+' reference photo"><h2>'+c.model+'</h2><p>'+c.gear+' · '+c.body+' · Vizag · '+money(c.rate)+'/day</p><h3>Condition & known issues</h3><p>Inspection pending. Exterior damage, interior wear, tyres, odometer and service history have not been reported for this demo car. Ask the owner for dated photos and an inspection at pickup.</p><h3>Your trip</h3><p>'+(d?$('start').value.replace('T',' ')+' to '+$('end').value.replace('T',' ')+' IST<br>'+d+' billable day(s) · '+money(base)+' base hire · '+(120*d)+' km included.<br>Refundable deposit ₹2,000 · '+money(base+2000)+' at pickup.':'Select a future pickup and a later return.')+'</p><p>Extra distance ₹10/km. Renter pays fuel and tolls.</p>';
  const book=document.createElement('a');book.className='dark';
  if(d){
    const compact=id=>$(id).value.replace(/[-:T]/g,'');
    book.href='https://t.me/AutomateRentalAIbot?start=trip_'+c.id+'_'+compact('start')+'_'+compact('end');
    book.textContent='Check availability in Telegram';
  } else {book.href='#trip';book.textContent='Choose dates';book.onclick=()=>$('details').close();}
  el.append(book);
  const ask=document.createElement('button');ask.className='primary';ask.textContent='Ask about this car';
  ask.onclick=()=>{$('details').close();chat('What would you like to know about the '+c.model+'?');};el.append(' ',ask);
  if(!$('details').open)$('details').showModal();
}
function bubble(text,kind=''){const p=document.createElement('p');p.className='bubble '+kind;p.textContent=text;$('messages').append(p);p.scrollIntoView({block:'nearest'});}
function prompts(items){$('suggestions').replaceChildren();for(const t of items){const b=document.createElement('button');b.textContent=t;b.onclick=()=>answer(t);$('suggestions').append(b);}}
function chat(greeting){$('chat').showModal();if(greeting||!$('messages').children.length)bubble(greeting||'Where would you like to start? I can compare cars, explain a rate or help check a trip.');prompts(['Compare cars','Trip price','Car condition','Book a car']);}
function answer(text){
  bubble(text,'user');let q=text.toLowerCase();
  const c=cars.find(x=>q.includes(x.model.split(' ')[0].toLowerCase()) || (x.image==='i10' && q.includes('i10')));
  if(c){selected=c;if(pending){q+=' '+pending;pending='';}}
  const name=selected?.model, list=cars.map(x=>x.model+' · '+x.gear+' · '+money(x.rate)+'/day').join('\n');
  if(/condition|issue|scratch|damage|tyre|inspection|photo/.test(q)){
    if(!selected){pending='condition';bubble('Which car should I check?');prompts(cars.map(x=>x.model));return;}
    bubble(name+' has a model reference photo. Its inspection, damage and maintenance records are pending. Ask the owner for recent exterior, cabin and tyre photos before confirming.');
  }else if(/book|available|availability/.test(q)){
    if(!selected){pending='book';bubble('Which car would you like for your trip?');prompts(cars.map(x=>x.model));return;}
    $('chat').close();detail(selected);return;
  }else if(/deposit|fuel|distance|kilomet|allowance/.test(q))bubble('Demo terms: ₹2,000 refundable deposit, 120 km per billable day and ₹10 for each extra kilometre. Fuel and tolls are paid separately.');
  else if(/rate|price|cost|budget/.test(q)){
    if(!selected){pending='price';bubble('Which model would you like a quote for?');prompts(cars.map(x=>x.model));return;}
    bubble(name+' costs '+money(selected.rate)+'/day.'+(days()?' For the dates in your trip picker, '+days()+' billable day(s) totals '+money(selected.rate*days())+' base hire.':' Choose dates in the trip picker for a total.'));
  }else if(/compare|fleet|cars|automatic|manual/.test(q))bubble(list);
  else if(c)bubble('You selected '+name+'. Would you like its trip price, condition or booking details?');
  else bubble('I can help with our Vizag cars, rental terms and booking steps. What would you like to check?');
  prompts(['Trip price','Deposit & fuel','Car condition','Book a car']);
}
$('chatForm').onsubmit=e=>{e.preventDefault();const v=$('question').value.trim();if(v)answer(v);$('question').value='';};
$('trip').onsubmit=e=>{e.preventDefault();priced=!!days();$('status').textContent=priced?'Base hire for '+days()+' billable day(s). Availability is checked in Telegram.':'Choose a future pickup and a later return.';render();if(priced)$('fleet').scrollIntoView();};
for(const id of ['start','end'])$(id).onchange=()=>{priced=false;$('status').textContent='';render();};
$('filter').onchange=render;document.querySelectorAll('.ask').forEach(b=>b.onclick=()=>chat());
document.querySelectorAll('.close').forEach(b=>b.onclick=()=>b.closest('dialog').close());
render();
