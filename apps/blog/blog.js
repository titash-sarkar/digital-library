async function loadJSON(file){
 const response=await fetch(file,{cache:'no-cache',signal:AbortSignal.timeout(15000)});
 if(!response.ok)throw Error('Could not load '+file);
 return response.json()
}
const {data,images,peopleSources,profiles}=await loadJSON('library.json');
const busy=new Set(),feedback=new Map();
const curated=new Map(Object.entries(profiles).map(([name,profile])=>[name,profile.items]));
function applyUpdates(name,updates){
 const record=updates[name];
 if(!Array.isArray(record?.items)||!Array.isArray(record.feeds))throw Error('Missing profile');
 const items=new Map(curated.get(name).map(item=>[item[2],item]));
 for(const row of record.items){
  if(!Array.isArray(row)||row.length!==4||!Number.isFinite(Date.parse(row[0]))||!/^https?:\/\//i.test(row[2]))continue;
  if(!items.has(row[2]))items.set(row[2],row)
 }
 profiles[name].items=[...items.values()].sort((a,b)=>Date.parse(b[0])-Date.parse(a[0]));
 profiles[name].feeds=record.feeds;
}
const unavailable='Published updates unavailable. Saved links retained.';
const initial=await loadJSON('people-updates.json').catch(()=>null);
for(const name of curated.keys()){
 try{applyUpdates(name,initial)}catch{feedback.set(name,unavailable)}
}
async function refreshPerson(name){
 if(busy.has(name))return;
 busy.add(name);
 function paint(){
  for(const b of document.querySelectorAll('.refresh-person')){
   if(b.dataset.name!==name)continue;
   b.disabled=busy.has(name);
   b.textContent=b.disabled?'Checking…':'↻ Refresh';
   b.nextElementSibling.textContent=b.disabled?'':feedback.get(name)||''
  }
 }
 paint();
 try{
  const previous=new Set(profiles[name].items.map(row=>row[2]));
  applyUpdates(name,await loadJSON('people-updates.json'));
  const added=profiles[name].items.filter(row=>!previous.has(row[2])).length;
  feedback.set(name,added?added+' new published items':'No new published items');
  if(popup.open&&$('#who').textContent===name)showSources(name,'Peopleperson/'+name)
 }catch{feedback.set(name,unavailable)}
 finally{busy.delete(name);paint()}
}
