(async()=>{
document.querySelector('h1').textContent='Loading Library…';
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
const localRefresh=location.origin==='http://127.0.0.1:8765'&&!location.pathname.startsWith('/blog/');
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
  let result;
  if(localRefresh){
   const response=await fetch('/refresh',{method:'POST',headers:{'Content-Type':'text/plain'},body:name,signal:AbortSignal.timeout(95000)});
   if(!response.ok)throw Error('Local refresh failed');
   result=await response.json();
   applyUpdates(name,{[name]:result});
  }else applyUpdates(name,await loadJSON('people-updates.json'));
  const added=profiles[name].items.filter(row=>!previous.has(row[2])).length;
  if(localRefresh)feedback.set(name,result.ok+'/'+result.total+' feeds checked · '+added+' new');
  else feedback.set(name,added?added+' new published items':'No new published items');
  if(popup.open&&$('#who').textContent===name)showSources(name,'Peopleperson/'+name)
 }catch{feedback.set(name,localRefresh?'Refresh failed. Saved links retained.':unavailable)}
 finally{busy.delete(name);paint()}
}

const $=s=>document.querySelector(s);
function el(parent,tag,text,cls){
 const n=document.createElement(tag);n.textContent=text;if(cls)n.className=cls;parent.append(n);return n
}
const lanes={
 'Long-term study':{Courses:'Work through one series at a time. Prioritize LLM foundations and choose either CS229 edition.',Papers:'Read at your own pace, one research question at a time.'},
 'Listen & watch':{Podcasts:'Choose a show for your next listening session.','YT channels and Playlists':'Browse video channels and lecture playlists.'},
 'Follow & revisit':{Saved:'Return to one saved item when you have time.',Blogs:'Read writers, research commentary and engineering blogs at your own pace.',People:'Select Latest updates to browse posts from the last Library refresh.',Finance:'Check disclosures and compare perspectives.',Books:'One book a month. Keep your page or chapter here.'}
};
const pace=Object.assign({},...Object.values(lanes));
let category='Home',filter='All',notes={},persistent=true;
const key='fieldnotes.v1';
try{notes=JSON.parse(localStorage.getItem(key)||'{}');localStorage.setItem(key,JSON.stringify(notes))}catch{persistent=false}
function status(){
 $('footer').textContent=persistent?'Stars and notes stay in this browser for this file. Search links open a lookup for the listed resource.':'Browser storage unavailable. Stars and notes last only for this session.'
}
function save(){try{localStorage.setItem(key,JSON.stringify(notes))}catch{persistent=false}status()}
const paths={
 menu:'M3 5h18M3 12h18M3 19h18',search:'M17 17l5 5M19 10.5a8.5 8.5 0 1 1-17 0 8.5 8.5 0 1 1 17 0',
 Home:'M3 10l9-8 9 8v11h-6v-7H9v7H3z',Pinned:'M12 2l3 6.5 7 1-5 5 1.2 7L12 18l-6.2 3.5 1.2-7-5-5 7-1z',
 Courses:'M1 9l11-6 11 6-11 6zM6 12v6q6 5 12 0v-6M22 10v7',
 Books:'M12 6Q7 3 2 5v15q5-2 10 1 5-3 10-1V5q-5-2-10 1v15',
 Papers:'M5 2h10l5 5v15H5zM14 2v6h6M9 12h7M9 16h7',
 Podcasts:'M3 16v-5a9 9 0 1 1 18 0v5M3 13h4v7H3zM21 13h-4v7h4z',
 'YT channels and Playlists':'M2 5h20v14H2zM10 9l5 3-5 3z',Saved:'M5 3h14v19l-7-5-7 5z',
 Blogs:'M4 3h16v18H4zM8 8h8M8 12h8M8 16h5',
 People:'M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21a8 6 0 0 1 16 0z',
 Finance:'M3 3v18h18M6 15l5-6 4 3 6-8'
};
function icon(name){
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
 svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('width',22);svg.setAttribute('height',22);
 svg.setAttribute('aria-hidden','true');
 svg.innerHTML='<path d="'+paths[name]+'" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" fill="none"/>';
 return svg
}
$('#menu').append(icon('menu'));$('.search').append(icon('search'));
$('.brand').insertAdjacentHTML('afterbegin','<svg width="38" height="27" viewBox="0 0 24 24"><path fill="white" d="M5 2L22 12 5 22Z"/></svg>');
const popup=$('#other');
popup.querySelector('button').onclick=()=>popup.close();
popup.onclick=e=>{
 if(e.target!==popup)return;
 const b=popup.getBoundingClientRect();
 if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)popup.close()
};
function external(parent,label,url,cls){
 const link=el(parent,'a',label,cls);
 link.href=url;link.target='_blank';link.rel='noopener noreferrer';
 return link
}
function showSources(title,id){
 const list=$('#entries'),profile=profiles[title];
 $('#who').textContent=title;list.replaceChildren();
 const seen=new Set();
 for(const [stamp,headline,href,kind] of profile.items){
  const post=external(list,'',href,'entry');
  const day=new Date(stamp).toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric',timeZone:'Asia/Kolkata'});
  el(post,'small',day+' · '+kind);
  el(post,'span',(headline==='-'?'Untitled post':headline)+' ↗');
  seen.add(href)
 }
 const other=peopleSources[title].filter(([label,url])=>!profile.official.some(([,href])=>href===url)&&!seen.has(url));
 if(other.length&&seen.size)el(list,'h3','More sources');
 for(const [label,url] of other)external(list,label+' ↗',url,'entry');
 if(!list.childElementCount)el(list,'p','No appearances saved yet.');
 if(!profile.feeds.length)el(list,'div','Shared interviews and saved links only · No dedicated feed verified','meta');
 for(const [kind,checked,failed] of profile.feeds){
  el(list,'div',kind+' · '+(failed?'Refresh failed · ':'')+(checked?'Checked '+checked.slice(0,10):'No successful check'),'meta')
 }
 if(notes[id]!==undefined){
  const note=el(list,'input','');note.value=notes[id];note.placeholder='What to follow next…';
  note.setAttribute('aria-label','Notes for '+title);
  note.oninput=()=>{notes[id]=note.value;save()}
 }
 popup.showModal();popup.scrollTop=0
}
// Decorative covers for papers and reading lists without publisher artwork.
function paperCover(cover,title,group,url){
 const labels=[
  ['unreasonable','Mathematics'],['Loss Surfaces','Loss surfaces'],['Memorization','Memorization'],
  ['back-propagating','Backpropagation'],['LARGE-BATCH','Sharp minima'],['Qualitatively','Optimization'],
  ['REGULARIZING','Regularization'],['Sutton','RL readings'],['Deepseek','DeepSeek V3'],
  ['LLaMa','LLaMA'],['ResNET','ResNet']
 ];
 const label=labels.find(([part])=>title.includes(part))?.[1]||title.replace(/ paper$| \(\d{4}\)$/i,'');
 const seed=Array.from(title).reduce((n,c)=>(31*n+c.charCodeAt(0))>>>0,0);
 const palettes=[
  ['#102947','#114e67','#72e4dc'],['#372348','#77385c','#ffc1a2'],
  ['#193d38','#176359','#c2ef9c'],['#242453','#484590','#b9ccff'],
  ['#512b28','#934933','#ffda93']
 ];
 cover.classList.add('paper');
 const colors=palettes[seed%palettes.length];
 ['--ink','--shade','--accent'].forEach((key,i)=>cover.style.setProperty(key,colors[i]));
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
 svg.setAttribute('viewBox','0 0 220 180');
 cover.append(svg);
 const shape=group==='Vision'?'rect':'ellipse';
 for(let i=0;i<22;i++){
  const ring=document.createElementNS(svg.namespaceURI,shape);
  const attrs=shape==='rect'?{x:-53,y:-53,width:106,height:106,rx:5}:
   {cx:0,cy:0,rx:76,ry:18+seed%24};
  const angle=i*(3+seed%7)+seed%180;
  const y=90+Math.sin(i/6)*24;
  Object.assign(attrs,{fill:'none',stroke:'currentColor','stroke-opacity':.65,
   transform:'translate('+(70+i*5)+' '+y+') rotate('+angle+')'});
  for(const [key,value] of Object.entries(attrs))ring.setAttribute(key,value);
  svg.append(ring)
 }
 el(cover,'small',url.startsWith('https://arxiv.org/')?'arXiv '+url.split('/').pop():group==='RL'?'READING LIST':'SCHOLAR');
 const heading=el(cover,'strong',label);
 if(label.length>12)heading.style.fontSize='6.7cqw'
}
function card(grid,r){
 const {c,title,url,group,search,summary}=r,id=c+url,pinned=notes[id]!==undefined;
 const a=el(grid,'article','');
 if(c==='People'){
  a.classList.add('person');
  const portrait=images[url],initials=title.split(' ').slice(0,2).map(w=>w[0]).join('');
  if(portrait?.src){
   const avatar=external(a,'',portrait.credit,'avatar');
   avatar.title='Photo source · '+title;
   avatar.setAttribute('aria-label','Photo source for '+title);
   const img=el(avatar,'img','');
   img.alt='';img.referrerPolicy='no-referrer';img.loading='lazy';
   img.onerror=()=>{
    const host=new URL(img.src).hostname;
    if(host==='thumb.wikimedia.org'||host==='upload.wikimedia.org'){
     img.onerror=()=>{avatar.textContent=initials};
     img.src=img.src.replace(host,host==='thumb.wikimedia.org'?'upload.wikimedia.org':'thumb.wikimedia.org');
    }else avatar.textContent=initials;
   };
   img.src=portrait.src
  }else el(a,'span',initials,'avatar');
  const info=el(a,'div','','info');
  el(el(info,'div',title,'name'),'div',group,'meta');
  const sources=el(info,'div','','source-links');
  for(const [label,target] of profiles[title].official){
   external(sources,label,target)
  }
  const actions=el(a,'div','','person-actions');
  const more=el(actions,'button','More sources','more');
  more.setAttribute('aria-haspopup','dialog');
  more.onclick=()=>showSources(title,id);
  const refresh=el(actions,'button',busy.has(title)?'Checking…':'↻ Refresh','refresh-person');
  refresh.dataset.name=title;refresh.disabled=busy.has(title);
  refresh.setAttribute('aria-label','Refresh '+title);
  refresh.onclick=()=>refreshPerson(title);
  el(actions,'div',feedback.get(title)||'','meta').setAttribute('role','status')
 }else{
 const link=el(a,'a','');link.href=url;link.target='_blank';link.rel='noopener noreferrer';
 const cover=el(link,'div','','cover');cover.setAttribute('aria-hidden','true');
 const src=images[url]||'';
 function fallback(){
  if(c==='Papers')return paperCover(cover,title,group,url);
  if(c==='Blogs'){
   cover.classList.add('blog-cover');
   el(cover,'strong',title.replace(/^Blog - /,''));
   return
  }
  cover.classList.add('missing');
  el(cover,'span',displayName(c)||group,'fallback')
 }
 if(src){
  const img=el(cover,'img','');img.referrerPolicy='no-referrer';img.loading='lazy';img.alt='';
  if(src.endsWith('#contain'))img.className='contain';
  img.onerror=()=>{img.remove();fallback()};
  img.src=src;
 }else fallback()
 const type=search?'Search ↗':url.includes('list=')?'▶ Playlist':url.includes('watch?')?'▶ Video':summary?group:displayName(c);
 if(!cover.classList.contains('paper')||search)el(cover,'span',type,'badge');
 const info=el(link,'div','','info');
 const name=el(info,'div',title,'name');
 el(name,'div',summary?r.source:group+' · '+new URL(url).hostname.replace(/^www\./,''),'meta');
 if(summary){el(a,'p',summary);return}
 }
 const star=el(a,'button','','star');star.append(icon('Pinned'));
 star.title=(pinned?'Unpin ':'Pin ')+title;star.setAttribute('aria-label',star.title);star.setAttribute('aria-pressed',pinned);
 star.onclick=()=>{
  if(pinned){if(notes[id]&&!confirm('Unpin and remove your note?'))return;delete notes[id]}
  else notes[id]='';
  save();render()
 };
 if(pinned&&c!=='People'){
  const input=el(a,'input','');input.value=notes[id];input.placeholder=c==='People'?'What to follow next…':'Lecture, page or next step…';
  input.setAttribute('aria-label','Progress for '+title);
  input.oninput=()=>{notes[id]=input.value;save()}
 }
}
const library=Object.keys(pace).flatMap(c=>data[c].map(([group,title,url,search,legacy])=>({c,group,title,url,search,legacy})));
for(const r of library){
 const old=r.c==='Saved'&&r.url==='https://jalammar.github.io/illustrated-transformer/'?'Blogs'+r.url:
  r.title==='NeetCode — Blind 75 Solutions'?r.c+'https://neetcode.io/practice':r.c==='Saved'?'Courses'+r.url:r.title.startsWith('Veritasium,')?r.c+'https://www.veritasium.com/':null;
 if(old&&notes[old]!==undefined&&notes[r.c+r.url]===undefined){
  notes[r.c+r.url]=notes[old];delete notes[old];save()
 }
}
for(const r of library.filter(r=>r.c==='People')){
 const key=r.c+r.url;
 const old=[r.legacy,...peopleSources[r.title].map(([,url])=>url)].map(url=>r.c+url).find(k=>notes[k]!==undefined);
 if(notes[old]!==undefined&&notes[key]===undefined){notes[key]=notes[old];delete notes[old];save()}
}
const pinned=r=>notes[r.c+r.url]!==undefined;
const mobile=matchMedia('(max-width:900px)');
const searchBox=$('.search input');
function choose(c){
 category=c;filter='All';searchBox.value='';
 if(mobile.matches)document.body.classList.remove('fold');
 const hash=c==='People'?'#people':'#library';
 if(location.hash!==hash)location.hash=hash;else route()
}
const positions=new Map(), selections=new Map();
const resizeRails=new ResizeObserver(entries=>entries.forEach(({target})=>target.onscroll()));
const displayName=c=>c==='YT channels and Playlists'?'YouTube':c;
function render(){
 resizeRails.disconnect();
 const q=searchBox.value.toLowerCase().trim();
 const side=$('aside'),chips=$('.chips'),out=$('#results');
 const offset=chips.scrollLeft;
 side.replaceChildren();chips.replaceChildren();out.replaceChildren();
 function shortcut(c,count){
  const b=el(side,'button',displayName(c),!q&&category===c?'active':'');b.prepend(icon(c));
  if(count!==undefined)el(b,'small',count);
  b.onclick=()=>choose(c)
 }
 shortcut('Home');shortcut('Pinned',library.filter(pinned).length);
 for(const [lane,items] of Object.entries(lanes)){
  el(side,'h3',lane);
  for(const c in items)shortcut(c,data[c].length)
 }
 const home=!q&&category==='Home';
 let rows=library;
 if(q)rows=rows.filter(r=>[r.c,r.group,r.title,r.source,r.summary,r.c==='People'?[...peopleSources[r.title],...profiles[r.title].items].flat().join(' '):''].join(' ').toLowerCase().includes(q));
 else if(!home)rows=rows.filter(r=>category==='Pinned'?pinned(r):r.c===category);
 const field=(home||q||category==='Pinned')?'c':'group';
 const options=['All',...new Set(rows.map(r=>r[field]))];
 const latest=r=>profiles[r.title]?.items[0]?.[0]||'';
 if(!q&&category==='People')options.splice(1,0,'Latest updates');
 if(!options.includes(filter))filter='All';
 for(const opt of options){
  const b=el(chips,'button',displayName(opt),opt===filter?'active':'');
  b.onclick=()=>{
   if(home&&opt!=='All'){choose(opt);return}
   filter=opt;render();window.scrollTo(0,0)
  }
 }
 chips.scrollLeft=offset;
 if(filter==='Latest updates')rows=rows.filter(latest).sort((a,b)=>Date.parse(latest(b))-Date.parse(latest(a)));
 else if(filter!=='All')rows=rows.filter(r=>r[field]===filter);
 $('h1').hidden=home;
 $('h1').textContent=q?'Search results':displayName(category);
 $('#intro').textContent=q?rows.length+' matches':home?'':pace[category]||'Your starred resources and progress notes';
 function shelf(items,title,c){
  const section=el(out,'section','');
  if(title){
   const line=el(section,'div','','line');el(line,'h2',displayName(title));
   if(c)el(line,'button','View all ('+items.length+') →').onclick=()=>choose(c)
  }
  if(!c){
   const grid=el(section,'div','','grid');
   for(const r of items)card(grid,r);
   return
  }
  const groups=['All',...new Set(items.map(r=>r.group))];
  let selected=selections.get(c)||'All';
  const tabs=el(section,'div','','chips subgroups');
  tabs.setAttribute('role','group');
  tabs.setAttribute('aria-label',c+' topics');
  for(const group of groups){
   const b=el(tabs,'button',group);
   b.onclick=()=>{selected=group;selections.set(c,group);fill()}
  }
  const grid=el(section,'div','','grid');
  function fill(){
   for(const b of tabs.children){
    const active=b.textContent===selected;
    b.classList.toggle('active',active);
    b.setAttribute('aria-pressed',String(active))
   }
   grid.replaceChildren();
   for(const r of items)if(selected==='All'||r.group===selected)card(grid,r);
   grid.scrollLeft=positions.get(c+'|'+selected)||0;
   grid.onscroll()
  }
  grid.classList.add('rail');
  if(c!=='People')grid.classList.add('compact-rail');
  grid.tabIndex=0;
  grid.setAttribute('role','region');
  grid.setAttribute('aria-label',title);
  function arrow(direction,label,glyph){
   const b=el(section.querySelector('.line'),'button',glyph,'arrow');
   b.setAttribute('aria-label',label+' '+title);
   b.onclick=()=>{
    if(grid.childElementCount<2)return;
    const step=grid.children[1].offsetLeft-grid.children[0].offsetLeft;
    const count=Math.max(1,Math.round(grid.clientWidth/step));
    grid.scrollBy({left:direction*step*count,behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});
   };
   return b
  }
  const prev=arrow(-1,'Previous','‹'),next=arrow(1,'Next','›');
  grid.onscroll=()=>{
   positions.set(c+"|"+selected,grid.scrollLeft);
   prev.disabled=grid.scrollLeft<=1;
   next.disabled=grid.scrollLeft+grid.clientWidth>=grid.scrollWidth-1;
  };
  fill();
  const active=tabs.querySelector('.active');
  if(active.offsetLeft+active.offsetWidth>tabs.getBoundingClientRect().right)tabs.scrollLeft=active.offsetLeft-tabs.firstChild.offsetLeft;
  resizeRails.observe(grid);
 }
 if(home){
  for(const c of ['YT channels and Playlists','Podcasts','People','Blogs','Courses','Saved','Papers','Finance','Books']){
   shelf(rows.filter(r=>r.c===c).sort((a,b)=>pinned(b)-pinned(a)),c,c)
  }
 }else if(rows.length)shelf(rows);
 else el(out,'p',q?'Try a different name or topic.':'Star a library card to add it here.');
}
function route(){
 if(location.hash==='#people')category='People';else if(category==='People')category='Home';
 searchBox.placeholder='Search the library';
 searchBox.value='';filter='All';$('.chips').scrollLeft=0;
 document.querySelectorAll('nav a').forEach(a=>a.classList.toggle('active',a.hash==='#library'));
 if(mobile.matches)document.body.classList.remove('fold');
 render();window.scrollTo(0,0)
}
$('#menu').onclick=()=>document.body.classList.toggle('fold');
$('main').onclick=()=>{if(mobile.matches)document.body.classList.remove('fold')};
$('nav a:last-child').onclick=()=>choose('Home');
searchBox.oninput=()=>{filter='All';render();window.scrollTo(0,0)};
window.onhashchange=route;status();route();})().catch(()=>{
 document.querySelector('h1').hidden=false;
 document.querySelector('h1').textContent='Library unavailable';
 document.querySelector('#intro').textContent='Could not load the Library. Please reload the page.';
});
