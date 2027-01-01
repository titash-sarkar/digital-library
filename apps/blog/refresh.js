const channels=/*CHANNELS*/;
const busy=new Set(), feedback=new Map();
const refreshKey=name=>'fieldnotes.updates.'+name;
function mergeUpdates(name,rows){
 const byURL=new Map(profiles[name].items.map(r=>[r[2],r]));
 for(const row of rows){
  if(!/^https?:\/\//i.test(row[2])||!Number.isFinite(Date.parse(row[0])))continue;
  if(!byURL.has(row[2]))byURL.set(row[2],row)
 }
 profiles[name].items=[...byURL.values()].sort((a,b)=>Date.parse(b[0])-Date.parse(a[0]))
}
for(const name of Object.keys(profiles)){
 try{
  const saved=JSON.parse(localStorage.getItem(refreshKey(name)));
  if(saved){
   mergeUpdates(name,saved.items);
   for(const feed of saved.feeds||[]){
    const old=profiles[name].feeds.find(f=>f[0]===feed[0]);
    if(old&&feed[1]&&(!old[1]||Date.parse(feed[1])>Date.parse(old[1])))old.splice(0,3,...feed)
   }
   feedback.set(name,saved.message)
  }
 }catch{}
}
async function browserFeed(url){
 const response=await fetch(url,{credentials:'omit',referrerPolicy:'no-referrer',cache:'no-store',signal:AbortSignal.timeout(12000)});
 if(!response.ok)throw Error('Feed unavailable');
 const raw=await response.text();
 if(raw.length>12000000||/<!ENTITY/i.test(raw))throw Error('Invalid feed');
 if(new URL(url).pathname==='/the-batch/tag/letters'){
  const letters=[];
  for(const block of raw.matchAll(/<article\b[^>]*>([\s\S]*?)<\/article>/g)){
   const card=block[1],title=card.match(/<h3[^>]*>(.*?)<\/h3>/)?.[1];
   const day=card.match(/<footer[^>]*>\s*<span>([^<]+)/)?.[1];
   const path=card.match(/href="(\/the-batch\/[^/"]+)"/)?.[1];
   const date=Date.parse(day+' 00:00:00 GMT+0530');
   if(title&&path&&date<=Date.now())letters.push([new Date(date).toISOString(),title,new URL(path,url).href])
  }
  if(!letters.length)throw Error('No dated letters');
  return letters.slice(0,5)
 }
 const xml=new DOMParser().parseFromString(raw,'application/xml'),rows=[];
 const source=new URL(url);
 const normalize=s=>s.normalize('NFKD').toLowerCase().replace(/[^\p{L}\p{N}]/gu,'');
 const author=source.hostname==='export.arxiv.org'?normalize(source.searchParams.get('search_query').slice(3)):null;
 for(const node of xml.querySelectorAll('item,entry')){
  if(author&&![...node.querySelectorAll('author > name')].some(n=>normalize(n.textContent)===author))continue;
  const value=key=>node.querySelector(key)?.textContent.trim();
  const date=Date.parse(value('pubDate')||value('published')||value('updated'));
  const title=value('title'),link=node.querySelector('link[rel="alternate"],link:not([rel])');
  const href=link?.getAttribute('href')||link?.textContent.trim();
  if(!href||!title||!Number.isFinite(date)||date>Date.now())continue;
  try{
   const target=new URL(href,response.url||url);
   if(author&&target.hostname==='arxiv.org')target.protocol='https:';
   if(['http:','https:'].includes(target.protocol))rows.push([new Date(date).toISOString(),title.slice(0,300),target.href])
  }catch{}
 }
 if(!rows.length)throw Error('No dated posts');
 return rows
}
async function directRefresh(name){
 const feeds=peopleSources[name].filter(([label])=>label.startsWith('Feed · '));
 const sources=[...feeds,...Object.entries(channels).filter(([,url])=>!feeds.some(([,link])=>link===url))],items=[],status=[];
 const results=await Promise.allSettled(sources.map(([,url])=>browserFeed(url)));
 const person=name.split(' (')[0].toLowerCase();
 results.forEach((result,i)=>{
  const personal=i<feeds.length,label=sources[i][0],ok=result.status==='fulfilled';
  if(personal)status.push([label.slice(7),ok?new Date().toISOString():profiles[name].feeds.find(f=>f[0]===label.slice(7))?.[1],!ok]);
  if(ok)for(const row of personal?result.value.slice(0,5):result.value){
   if(label.endsWith(' archive'))row[2]=row[2].split('?utm_')[0];
   let guest=row[1];
   if(label==='Lex Fridman archive')guest=guest.split(':')[0];
   if(label==='Dwarkesh Podcast archive')guest=guest.split(/ [–—-] /)[0];
   if(label==='All-In archive'&&/^E\d+:/.test(guest))guest=guest.split(/ with /i)[1]||'';
   if(person==='michael jordan')guest=guest.replace(/Michael I\.? Jordan/g,'Michael Jordan');
   if(!personal&&guest.toLowerCase().includes(person+' award'))continue;
   if(personal||guest.toLowerCase().includes(person))items.push([...row,personal?label.slice(7):label+' · Title match'])
  }
 });
 return {items,feeds:status,ok:results.filter(r=>r.status==='fulfilled').length,total:results.length}
}
async function refreshPerson(name){
 if(busy.has(name))return;
 busy.add(name);
 function paint(){
  for(const b of document.querySelectorAll('.refresh-person')){
   if(b.dataset.name!==name)continue;
   b.disabled=busy.has(name);b.textContent=b.disabled?'Checking…':'↻ Refresh';
   b.nextElementSibling.textContent=b.disabled?'':feedback.get(name)||''
  }
 }
 paint();
 try{
  let result;
  if(location.origin==='http://127.0.0.1:8765'){
   const response=await fetch('/refresh',{method:'POST',headers:{'Content-Type':'text/plain'},body:name,signal:AbortSignal.timeout(95000)});
   if(!response.ok)throw Error('Local refresh failed');
   result=await response.json()
  }else result=await directRefresh(name);
  const profile=profiles[name],before=profile.items.length;
  mergeUpdates(name,result.items);profile.feeds=result.feeds;
  const message=result.ok?result.ok+'/'+result.total+' feeds checked · '+(profile.items.length-before)+' new · '+new Date().toLocaleString([], {day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}):'Feeds unavailable. Saved links retained.';
  feedback.set(name,message);
  if(result.ok)try{localStorage.setItem(refreshKey(name),JSON.stringify({items:profile.items,feeds:profile.feeds,message}))}catch{feedback.set(name,message+' · Session only')}
  if(popup.open&&$('#who').textContent===name)showSources(name,'People'+data.People.find(row=>row[1]===name)[2])
 }catch{feedback.set(name,'Refresh failed. Saved links retained.')}
 finally{busy.delete(name);paint()}
}
