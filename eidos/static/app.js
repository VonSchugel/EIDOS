"use strict";
// EIDOS displays snapshots from one local process. Only the engine advances time.
const $ = id => document.getElementById(id);
const esc = x => String(x ?? "—").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[c]);
const cap = s => s[0].toUpperCase()+s.slice(1).replaceAll("_"," ");
const pad = n => String(n).padStart(3,"0");
const pct = n => n == null ? "—" : (n*100).toFixed(1)+"%";
const number = n => Number.isInteger(n) ? String(n) : String(Number(n.toPrecision(5)));
const clone = x => JSON.parse(JSON.stringify(x));
const json = x => esc(JSON.stringify(x,null,2));
const colors = ["#78e5d2","#b499ff","#f2c47c","#92c6ff","#ec99c3","#bade89","#f49d8a","#71d3f1"];
const architectures = ["latent","table","fsm","random"];
const kinds = ["algebraic","relational","cellular","logical","computational","combinatorial","causal","resource","information","constructive"];
const policies = ["random","passive","novelty","progress","information","survey"];
const channelKinds = ["information","resource","migration","educational","structural","causal","evolutionary","hierarchical","alignment"];
const names = {latent:"Latent",table:"Table",fsm:"Finite state",random:"Random"};
const iconPaths = {
  cosmos:"M6.5 8a2.5 2.5 0 1 0 0-.01 M15 16a3 3 0 1 0 0-.01 M13 5a2 2 0 1 0 0-.01 M8 10l5 4 M16 7l2 6 M9 7l4-1 M3 19h.1",
  builder:"m12 2 10 5-10 5L2 7z M2 12l10 5 10-5 M2 17l10 5 10-5",
  entities:"M9 3H4v5 M15 3h5v5 M4 16v5h5 M20 16v5h-5 M8 12a4 4 0 1 0 0-.01",
  evolution:"M3 5a2 2 0 1 0 0-.01 M3 19a2 2 0 1 0 0-.01 M16 5a2 2 0 1 0 0-.01 M5 7v10 M18 7a8 8 0 0 1-8 7c-3 0-5 1-5 3",
  latent:"M2 12h4l3-9 5 18 3-12 2 3h3",
  interactions:"M3 7h17l-4-4 M21 17H4l4 4",
  studio:"M9 3h6 M10 3v7L4 19q-1 2 2 2h12q3 0 2-2l-6-9V3 M7 15h10",
  archive:"M3 3h18v5H3z M5 8v13h14V8 M10 12h4",
  branch:"M4 5a2 2 0 1 0 0-.01 M4 19a2 2 0 1 0 0-.01 M16 9a2 2 0 1 0 0-.01 M6 7v10 M6 17q0-8 10-8",
  play:"M6 4v16l14-8z", pause:"M8 5v14 M16 5v14", step:"M4 5v14l11-7z M19 5v14",
  stop:"M12 3v7 M5 6a9 9 0 1 0 14 0", next:"M9 5l7 7-7 7", prev:"M15 5l-7 7 7 7",
  right:"M3 12h18m-6-6 6 6-6 6", menu:"M3 5h18 M3 12h18 M3 19h18", down:"m6 9 6 6 6-6",
  first:"M5 5v14 M19 5l-9 7 9 7", last:"M19 5v14 M5 5l9 7-9 7",
  plus:"M12 4v16 M4 12h16", close:"M5 5l14 14 M19 5 5 19", inspect:"M3 10V3h7 M14 3h7v7 M21 14v7h-7 M10 21H3v-7 M10 12h4 M12 10v4",
  box:"M12 2 3 7v10l9 5 9-5V7z M3 7l9 5 9-5 M12 12v10",
  log:"M4 5h1m4 0h11 M4 12h1m4 0h11 M4 19h1m4 0h11",
  save:"M4 15v5h16v-5 M12 3v12 M7 10l5 5 5-5"
};
const icon = id => `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true" fill="${id==="play"?"currentColor":"none"}" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"><path d="${iconPaths[id]}"/></svg>`;
const workspaces = {cosmos:"Cosmos",builder:"World Builder",entities:"Entity Laboratory",evolution:"Evolution",latent:"Latent",interactions:"Interactions",studio:"Experiment Studio",archive:"Research Archive"};
const groups = {"Environment":["cosmos","builder","entities"],"Observatories":["evolution","latent","interactions"],"Research":["studio","archive"]};
const field = (label,id,value,min=0,max=4096) => `<label>${label}<input required id="${id}" type="number" value="${esc(value)}" min="${min}" max="${max}"></label>`;
const options = (items,selected) => items.map(x=>`<option value="${esc(x)}" ${x===selected?"selected":""}>${esc(x)}</option>`).join("");
const select = (label,id,items,selected) => `<label>${label}<select id="${id}">${options(items,selected)}</select></label>`;
const heading = (title,sub="",extra="") => `<header class="heading"><div><h1>${esc(title)}</h1>${sub&&`<p>${esc(sub)}</p>`}</div>${extra}</header>`;
const strip = obj => `<div class="strip">${Object.entries(obj).map(([k,v])=>`<span>${esc(k)}<b>${esc(v)}</b></span>`).join("")}</div>`;
const pairs = obj => `<dl>${Object.entries(obj).map(([k,v])=>`<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join("")}</dl>`;
const blank = label => `<div class="blank">${esc(label)}</div>`;
const table = (cols,rows) => `<div class="overflow"><table><thead><tr>${cols.map(c=>`<th>${esc(c)}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody></table></div>`;
const compact = x => `<details><summary>View record</summary><pre>${json(x)}</pre></details>`;
const worldColor = id => colors[state.worlds.findIndex(w=>w.id===id)] || colors[0];
const residents = id => state.population.filter(e=>e.world===id);
const accuracy = e => e.age ? pct(e.correct/e.age) : "—";
const selected = () => state.worlds.find(w=>w.id===worldID) || state.worlds[0];
const entityOf = () => state.population.find(e=>e.id===entityID) || residents(selected().id)[0] || state.population[0];
const firstTick = () => state.start || 0;
const historyMode = () => state.tick < state.head;
const latest = () => state.history[state.history.length-1] || {};
const recent = () => [...state.events].reverse();

let page = "cosmos", state, archive, draft, editor=0, code="EXP-001", result;
let worldID, entityID, eventFilter="", chartMetric="accuracy", focused=false;
let busy=false, playing=false, stopped=false, timer, studySeed, comparison;
let repeats=1, batch, panel, runNotice="", chosenStudies=new Map();
let archiveCode="", studyOffset=0;
let anchorCase, sourceIndex=0, depthSize="All";

async function api(endpoint, body) {
  const res = await fetch("/api/"+endpoint, body===undefined ? {cache:"no-store"} :
    {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  const data = await res.json();
  if (!res.ok || data.error) throw Error(data.error || `Request failed (${res.status})`);
  return data;
}
function fail(err) {
  pause();
  const message = err instanceof TypeError ? "Local service unavailable. Check the server, then reload this page." : err.message;
  $("notice").innerHTML=`<button class="bare" data-do="dismiss" aria-label="Dismiss">${icon("close")}</button>${esc(message)}`;
  $("notice").hidden=false;
}
function pause() {clearTimeout(timer); playing=false; if (state) toolbar();}
function toolbar() {
  const locked=stopped||!state;
  const ready=!locked && (state.tick<state.limit || historyMode()) && !["builder","studio","archive"].includes(page);
  const mode=stopped?"Ended":playing?(historyMode()?"Replaying":"Running"):historyMode()?"History":state?.tick>=state?.limit?"Limit reached":"Paused";
  const status=state&&!["cosmos","builder","studio","archive"].includes(page)?mode+" · t"+state.tick:mode;
  $("status").className=playing?"live":"";
  if($("status").textContent!==status) $("status").textContent=status;
  $("run-label").innerHTML=state?`${icon("box")} Run ${pad(state.run)} <small class="mono">Seed ${state.config.seed}</small>${icon("down")}`:"EIDOS";
  $("play").innerHTML=playing?icon("pause")+" Pause":icon("play")+(historyModeSafe()?" Replay":" Run");
  $("play").disabled=!playing&&(!ready||busy);
  $("step").disabled=!ready||playing||busy;
  $("branch").disabled=locked||busy;
  $("step").title=ready?"Advance one tick":"Open a live workspace to advance time";
}
function historyModeSafe(){return state&&historyMode();}
function render() {
  if(!state || stopped) return;
  toolbar();
  const previous = document.activeElement;
  const focusID = previous.id;
  const tag = previous.dataset.focus;
  const scroll = document.querySelector(".side-list")?.scrollTop || 0;
  for(const btn of $("nav").querySelectorAll("button")) {
    if(btn.dataset.page===page) btn.setAttribute("aria-current","page");
    else btn.removeAttribute("aria-current");
  }
  $("main").innerHTML=pages[page]();
  const list=document.querySelector(".side-list");
  if(list) list.scrollTop=scroll;
  if(!previous.isConnected) {
    if(focusID) $(focusID)?.focus({preventScroll:true});
    if(tag) document.querySelector(`[data-focus="${CSS.escape(tag)}"]`)?.focus({preventScroll:true});
  }
}

// Geometric display coordinates only. Each link corresponds to a declared channel
// or to a transition in a world. A marker fills on the tick of a logged transfer.
const angle = (i,n) => Math.PI*2*i/n-Math.PI/2;
const polar = (r,a) => [r*Math.cos(a),r*Math.sin(a)];
const xy = ([x,y]) => `${x.toFixed(2)},${y.toFixed(2)}`;
function circle(x,y,r,fill,stroke="none",extra="") {
  return `<circle cx="${x}" cy="${y}" r="${r}" fill="${fill}" stroke="${stroke}" ${extra}/>`;
}
function transitions(w,c) {
  const graph = ["relational","constructive"].includes(w.kind);
  const n=w.size, pts=Array.from({length:n},(_,i)=>polar(graph?41+25*((i*5)%7)/6:67,angle(i,n)));
  const seen=new Set();
  let edges="",nodes="";
  for(const [a,b] of w.edges) {
    if(seen.has(a+","+b)) continue;
    seen.add(a+","+b);
    const [x,y]=pts[a], [u,v]=pts[b];
    const bend = graph?.08:.18;
    const mid=[(x+u)*.5+(y-v)*bend,(y+v)*.5+(u-x)*bend];
    const path=a===b ? `M${xy(pts[a])}c-17 -19 17 -19 0 0` : `M${xy(pts[a])} Q${xy(mid)} ${xy(pts[b])}`;
    edges+=`<path d="${path}"><title>${a} → ${b}</title></path>`;
  }
  pts.forEach(([x,y],i)=>{
    const k=w.values[i], r=Math.max(1.75,Math.min(6.4,28/n))+(k?Math.min(4,k*1.65):0);
    nodes+=`<g><title>State ${i} · ${k} entities</title>`;
    if(k) nodes+=circle(x,y,r+5,c,"none",'opacity=".22"')+circle(x,y,r+2,"none",c,'stroke-width="1"');
    nodes+=circle(x,y,r,k?"#f0fffe":"#142332",c,'stroke-width="1.6"')+"</g>";
  });
  return `<g fill="none" stroke="${c}" stroke-opacity="${n>24?.32:.64}" stroke-width="${n>24?.85:1.55}">${edges}</g>${nodes}`;
}
function cells(w,c) {
  const rows=w.rows.length?w.rows:[w.values];
  const dx=106/w.size, dy=Math.min(12,108/rows.length);
  let s="";
  rows.forEach((row,i)=>row.forEach((on,j)=>{
    const x=j*dx-53, y=(i-rows.length/2)*dy;
    s+=`<rect x="${x}" y="${y}" rx="${Math.min(1.2,dx*.15)}" width="${dx*.88}" height="${dy*.8}" fill="${c}" opacity="${on?.5+.5*(i+1)/rows.length:.095}"><title>Tick ${state.tick-rows.length+i+1} · cell ${j} = ${on}</title></rect>`;
  }));
  return s;
}
// Trusted renderers can register additional substrates before the first snapshot.
const renderers = new Map([["cellular",cells]]);
function glyph(w,index,x,y,scale,showLabel=true) {
  const c=colors[index], active=selected().id===w.id, n=w.size, pop=residents(w.id);
  const count = w.kind==="cellular"?w.values.reduce((sum,v)=>sum+v,0)+" active cells":n+" states";
  const gradient="halo"+index;
  let ticks="", tracks="";
  const subdivisions=n<=16?4:n<=32?2:1;
  for(let i=0;i<n*subdivisions;i++) {
    const a=angle(i,n*subdivisions), mark=i%subdivisions===0;
    ticks+=`<path d="M${xy(polar(90,a))} L${xy(polar(mark?98:93,a))}" stroke-width="${mark?1.9:1}" opacity="${mark?.85:.4}"/>`;
  }
  // Occupant counts are rings at the actual state indices. Cell occupancy is
  // ambiguous under relabeling; display bit marks there instead.
  w.values.forEach((v,i)=>{
    if(!v)return;
    const a=angle(i,n);
    const [p,q]=polar(88,a);
    tracks+=circle(p,q,3.8,c,"#101723");
  });
  const compactMap = window.matchMedia("(max-width: 600px)").matches && state.worlds.length<=3;
  const weight = w.id.length>15 ? 13 : w.id.length>10 ? 15 : compactMap ? 25 : 19;
  const above = state.worlds.length>=4 && y<190;
  return `<g transform="translate(${x} ${y}) scale(${scale})" role="button" tabindex="0" aria-label="Inspect ${esc(w.id)}, ${w.kind}, ${count}, ${pop.length} entities" aria-pressed="${active}" class="world" data-do="world" data-id="${esc(w.id)}" data-focus="world-${index}">
    <defs><radialGradient id="${gradient}"><stop stop-color="${c}" stop-opacity=".13"/><stop offset=".62" stop-color="${c}" stop-opacity=".08"/><stop offset="1" stop-color="${c}" stop-opacity="0"/></radialGradient></defs>
    ${circle(0,0,150,"url(#"+gradient+")","none",'pointer-events="none"')}
    ${circle(0,0,104,"#0d131e",c,'fill-opacity=".7" stroke-opacity=".3"')}
    <g class="focus" stroke="${c}" fill="none" stroke-width="2.25" opacity="${active?1:0}"><circle r="109" stroke-dasharray="40 131.22" transform="rotate(-10.5)"/></g>
    ${circle(0,0,84,"url(#"+gradient+")",c,'stroke-opacity=".57" stroke-width="1.2"')}
    <g stroke="${c}">${ticks}</g>${tracks}
    ${(renderers.get(w.kind)||transitions)(w,c)}
    ${showLabel?`<g text-anchor="middle" transform="translate(0 ${above?-281:0})"><text y="136" fill="#f4f7ff" font-weight="600" font-size="${weight}">${esc(w.id)}</text><text y="${compactMap?162:155}" fill="${c}" font-size="${compactMap?19:13.5}" letter-spacing="1.15" font-weight="550">${esc(w.kind.toUpperCase())}</text></g>`:""}
  </g>`;
}
function channel(ch,positions,scale,index,all) {
  const a=state.worlds.findIndex(w=>w.id===ch.source), b=state.worlds.findIndex(w=>w.id===ch.target);
  if(a<0||b<0||a===b) return "";
  const [x,y]=positions[a], [u,v]=positions[b];
  const distance=Math.hypot(u-x,v-y), dx=(u-x)/distance,dy=(v-y)/distance;
  const offset=all.slice(0,index).filter(k=>k.source===ch.source&&k.target===ch.target).length;
  const reverse=all.some(k=>k.source===ch.target&&k.target===ch.source);
  // Route the base of the three-world triangle below the upper caption.
  const base = positions.length===3 && y===v ? 60*Math.sign(dx) : 0;
  const bend=base+(reverse?21:0)+offset*23;
  const mx=(x+u)/2-dy*bend, my=(y+v)/2+dx*bend;
  const color=ch.kind==="resource"?colors[2]:ch.kind==="information"?colors[0]:colors[3];
  const active=state.events.some(e=>e.applied!==false&&e.tick===state.tick&&e.type===ch.kind&&e.source===ch.source&&e.target===ch.target);
  const path=`M${x} ${y}Q${2*mx-(x+u)/2} ${2*my-(y+v)/2} ${u} ${v}`;
  const rot = Math.atan2(v-y,u-x)*180/Math.PI;
  return `<g><title>${esc(ch.source)} → ${esc(ch.target)} · ${esc(ch.kind)} every ${ch.period} ticks</title>
    <path d="${path}" fill="none" stroke="${color}" stroke-opacity="${active?.22:.08}" stroke-width="7"/>
    <path d="${path}" fill="none" stroke="${color}" stroke-opacity="${active?1:.72}" stroke-width="1.8" ${ch.kind==="resource"?'stroke-dasharray="6 5"':""}/>
    <g transform="translate(${mx} ${my}) rotate(${rot}) scale(${Math.max(.8,scale)})">
      ${circle(0,0,13,active?color:"#0e1824",color,'stroke-width="1.4"')}
      <path d="M-5 0H5M0-5L5 0 0 5" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" fill="none" stroke="${active?"#0e1824":color}"/>
    </g></g>`;
}
function worldMap() {
  const worlds=state.worlds, count=worlds.length;
  const single=focused||count===1;
  let scale=count<=3?1:count<=6?.77:.68;
  let pos;
  if(single){pos=[[410,213]];scale=1.55;}
  else if(count===2) pos=[[220,217],[600,217]];
  else if(count===3) pos=[[156,270],[410,118],[664,270]];
  else {
    const cols=Math.ceil(count/2);
    pos=worlds.map((_,i)=>[(i%cols+.5)*820/(i<cols?cols:count-cols),i<cols?123:323]);
  }
  const channels=state.config.channels;
  const mask=single?"":`<defs><mask id="routes"><rect x="-40" y="-40" width="900" height="530" fill="white"/>${pos.map(([x,y])=>circle(x,y,104*scale,"black")).join("")}</mask></defs>`;
  const edges=single?[]:channels.map((ch,i)=>channel(ch,pos,scale,i,channels));
  const group=single?glyph(selected(),worlds.indexOf(selected()),410,205,1.65,false):
    mask+'<g mask="url(#routes)">'+edges.join("")+'</g>'+worlds.map((w,i)=>glyph(w,i,...pos[i],scale)).join("");
  const legend=single?selected().kind==="cellular"?"Cell history · newest row at bottom":"White nodes are occupied · arcs show possible transitions":
    `<span><i class="dot occupied"></i>Occupied</span>${[...new Set(channels.map(ch=>ch.kind))].map(kind=>`<span><i class="${kind==="resource"?"dashed":"solid"}" ${["resource","information"].includes(kind)?"":'style="border-color:'+colors[3]+'"'}></i>${cap(kind)}</span>`).join("")}`;
  return `<div class="map">
    <div class="map-head"><span class="eyebrow">${icon("cosmos")} ${single?"World detail":"Meta-graph"}</span>
    ${count>1?`<button class="bare minor" data-do="focus" title="${focused?"Show all worlds":"Enlarge selected world"}">${icon(focused?"prev":"inspect")} ${focused?"Show all":"Focus"}</button>`:""}</div>
    <svg viewBox="0 0 820 450" role="group" aria-label="Universe connections. Select a world to inspect.">${group}</svg><div class="map-legend">${legend}</div></div>`;
}
function timeline() {
  const min=firstTick(), end=state.head, cur=state.tick;
  return `<div class="timeline">
    <span class="eyebrow">Tick</span><output for="scrub" id="tick">${pad(cur)}</output>
    <button class="bare" data-do="first" title="Start of run" aria-label="Start of run" ${min===cur?"disabled":""}>${icon("first")}</button>
    <input id="scrub" type="range" min="${min}" max="${end}" value="${cur}" aria-label="Inspect historical tick" style="--pct:${100*(cur-min)/Math.max(1,end-min)}%" ${min===end?"disabled":""}>
    <button class="bare" data-do="last" title="Latest tick" aria-label="Latest tick" ${cur===end?"disabled":""}>${icon("last")}</button>
    <span class="mono small muted">${pad(end)}</span>
  </div>`;
}
function inspector() {
  const w=selected(), people=residents(w.id);
  const total=people.reduce((sum,e)=>sum+e.age,0);
  const hits=people.reduce((sum,e)=>sum+e.correct,0);
  return `<section class="panel side">
    <div class="between"><span class="eyebrow">World inspector</span>
      <div class="row tight"><button data-do="prev-world" class="bare" aria-label="Previous world">${icon("prev")}</button><button data-do="next-world" class="bare" aria-label="Next world">${icon("next")}</button></div></div>
    <div class="world-name"><i class="dot" style="color:${worldColor(w.id)};background:currentColor"></i><h2>${esc(w.id)}</h2></div>
    <p class="small">${cap(w.kind)} universe</p>
    ${strip({[w.kind==="cellular"?"Cells":"States"]:w.size,Law:w.law,Stock:w.stock})}
    ${pairs({"Resident accuracy":total?pct(hits/total):"—","Energy":people.reduce((sum,e)=>sum+e.energy,0)})}
    <hr>
    <div class="between"><h3>Population</h3><span class="pill">${people.length}</span></div>
    <div class="side-list">${people.map((e,i)=>`<button data-do="entity" data-id="${esc(e.id)}" class="entity-row" title="${esc(e.id)} · lifetime prediction accuracy">
      <i class="dot" style="background:${colors[architectures.indexOf(e.brain.kind)]}"></i><b>${names[e.brain.kind]}</b><span class="n">${accuracy(e)}</span>${icon("next")}</button>`).join("")}</div>
    <button class="wide" data-do="edit">${icon("builder")} Edit as new run</button>
  </section>`;
}
const metricLabels={accuracy:"Cumulative prediction accuracy",energy:"Population energy",compute:"Internal steps per tick",diversity:"Distinct architectures"};
function chart(metric, color=colors[0]) {
  const h=state.history.filter(x=>x[metric]!=null), values=h.map(x=>x[metric]);
  if(!h.length)return blank("No history yet.");
  const hi=Math.max(...values,1);
  const points=values.map((v,i)=>`${1000*i/Math.max(h.length-1,1)},${96-v/hi*90}`).join(" ");
  const id="area"+metric;
  return `<div class="between"><span class="big">${metric==="accuracy"?(latest().trials===0?"—":pct(values.at(-1))):number(values.at(-1))}</span><small>${esc(metricLabels[metric])}</small></div>
    <svg viewBox="0 0 1000 100" class="spark" role="img" aria-label="${metricLabels[metric]} by tick, range 0 to ${hi}" preserveAspectRatio="none">
      <defs><linearGradient x2="0" y2="1" id="${id}"><stop stop-color="${color}" stop-opacity=".22"/><stop offset="1" stop-color="${color}" stop-opacity="0"/></linearGradient></defs>
      <path d="M0 6H1000 M0 51H1000 M0 96H1000" stroke="#283444" stroke-dasharray="5 5"/>
      ${h.length>1?`<polygon points="0,100 ${points} 1000,100" fill="url(#${id})"/><polyline points="${points}" fill="none" stroke="${color}" vector-effect="non-scaling-stroke" stroke-width="1.8" stroke-linejoin="round"/>`:""}
    </svg><div class="chart-axis"><span>Tick ${h[0].tick}</span><span>${h.at(-1).tick}</span></div>`;
}
function eventText(e) {
  if(e.source) return `${e.source} → ${e.target} · ${e.applied===false?"skipped":e.value}`;
  if(e.type==="action") return `${e.actor} · ${e.obs} → ${e.target} · ${e.correct?"hit":"miss"}`;
  if(e.type==="birth")return `${e.parent} → ${e.actor}`;
  if(e.type==="message")return `${e.actor} → ${e.recipient} · ${e.value}`;
  if(e.type==="construct")return `${e.actor} · ${e.before} → ${e.target}`;
  if(e.type==="law"||e.type==="intervention")return `${e.world} · ${e.field||"law"} ${e.before} → ${e[e.field||"law"]}`;
  return String(e.actor||e.world);
}
function logRow(e) {
  return `<details class="log event-row"><summary><span class="mono">${pad(e.tick)}</span>
    <span class="pill" style="color:${worldColor(e.world)}">${esc(e.type)}</span>
    <span>${esc(eventText(e))}</span>${icon("down")}</summary><pre>${json(e)}</pre></details>`;
}
function cosmos(){
  const events=recent(), special=events.filter(e=>e.type!=="action");
  return heading("Cosmos","",`<div class="subhead"><span><strong>${state.worlds.length}</strong> worlds</span><span><strong>${state.population.length}</strong> entities</span><span><strong>${state.config.channels.length}</strong> channels</span></div>`)+
  `<div class="stack"><div class="cosmos"><section class="field">${worldMap()}${timeline()}</section>${inspector()}</div>
  <div class="dual"><section class="panel"><header><h2>Run history</h2><select aria-label="Metric" id="chart-metric">${options(Object.keys(metricLabels),chartMetric)}</select></header>${chart(chartMetric)}</section>
  <section class="panel"><header><h2>Recent events</h2><button class="bare minor" data-page="interactions">View log ${icon("right")}</button></header>${(special.length?special:events).slice(0,4).map(logRow).join("")||blank("No events at this tick.")}</section></div></div>`;
}
function entityLab(){
  const e=entityOf(), b=e.brain;
  const rows=state.population.map(a=>`<tr><td><button class="${e.id===a.id?"selected":"bare"}" data-do="entity" data-id="${esc(a.id)}">${esc(a.id)}</button></td>
    <td>${esc(a.world)}</td><td>${names[a.brain.kind]}</td><td class="n">${a.age}</td><td class="n">${a.energy}</td><td class="n">${accuracy(a)}</td></tr>`);
  return heading("Entity Laboratory","Accuracy counts correct next observations over each lifetime.",`<button data-do="edit">${icon("builder")} Configure population</button>`)+
    `<div class="split"><section class="panel"><header><h2>Population</h2><span class="pill">${rows.length} entities</span></header>
    ${table(["Identity","World","Model","Age","Energy","Accuracy"],rows)}</section>
    <section class="panel stack"><header><h2>${esc(e.id)}</h2><span class="pill">${names[b.kind]}</span></header>
    ${pairs({World:e.world,Generation:e.generation,Parent:e.parent||"Founder",Policy:b.policy,"Internal steps":b.steps,"Current observation":e.obs,"Last action":e.age?e.action:null,"Last prediction":e.age?e.prediction:null,"Received signal":e.signal})}
    <hr><h3>Lifetime action counts</h3>${strip(Object.fromEntries(e.counts.map((count,i)=>["Action "+i,count])))}
    <details><summary>Heritable configuration</summary><pre>${json(b.genome)}</pre></details>
    ${b.kind==="latent"?`<button data-page="latent">${icon("latent")} Inspect computation</button>`:""}</section></div>`;
}
function evolution(){
  const evo=state.config.evolution;
  const lineages=state.population.filter(e=>e.parent);
  const count=Object.fromEntries(architectures.map(kind=>[names[kind],state.population.filter(e=>e.brain.kind===kind).length]));
  return heading("Evolution Observatory","Selection operates on heredity. Online updates change a controller during its lifetime.",`<button data-do="edit">Configure selection</button>`)+
    `<div class="dual"><section class="panel stack"><h2>Selection</h2>
    ${pairs({Mode:cap(evo.mode),Interval:evo.mode==="off"?"—":evo.interval+" ticks","Parameter inheritance":evo.inherit?"Enabled":"Disabled","Highest generation":Math.max(...state.population.map(e=>e.generation))})}
    <h3>Current architectures</h3>${strip(count)}${chart("diversity",colors[1])}</section>
    <section class="panel stack"><h2>Resident lineages</h2>
    <p class="small">Primary parent → living descendant. The historical record retains replacements.</p>
    ${lineages.map(e=>`<div class="lineage"><div>${esc(e.parent)}</div>${icon("right")}<div>${esc(e.id)}<br><small>Gen ${e.generation} · ${names[e.brain.kind]}</small></div></div>`).join("")||blank(evo.mode==="off"?"No descendants. Selection is off.":"No descendants at this tick.")}
    <h3>Recent replacements</h3>${[...(state.lineage||state.events)].reverse().filter(e=>["birth","death","evolutionary"].includes(e.type)).map(logRow).join("")||blank("No replacements in the recent event window.")}</section></div>`;
}
// Center observations; approximate two principal directions with power iteration
// on the covariance operator. Degenerate directions are explicitly left at 0.
function projection(rows) {
  const dot=(a,b)=>a.reduce((v,x,j)=>v+x*b[j],0);
  const mean=rows[0].map((_,j)=>rows.reduce((s,r)=>s+r[j],0)/rows.length);
  const x=rows.map(row=>row.map((v,j)=>v-mean[j]));
  const basis=[];
  for(let k=0;k<2;k++){
    let v=mean.map((_,j)=>Math.sin((j+1)*(k+1)));
    for(let i=0;i<32;i++){
      const t=x.map(row=>dot(row,v));
      v=v.map((_,j)=>x.reduce((s,row,r)=>s+row[j]*t[r],0));
      for(const b of basis){const coef=dot(b,v);v=v.map((z,j)=>z-coef*b[j]);}
      const norm=Math.hypot(...v);
      v=v.map(z=>norm>1e-11?z/norm:0);
    }
    basis.push(v);
  }
  const coords=x.map(row=>basis.map(b=>dot(row,b)));
  const extent=Math.max(1e-9,...coords.flat().map(Math.abs));
  const pts=coords.map(([u,v])=>[230+u*100/extent,130-v*100/extent]);
  return `<svg viewBox="0 0 460 260" role="img" aria-label="Hidden state trajectory in its first two approximate principal components">
    <path d="M18 130H442 M230 8V250" stroke="#364356" stroke-dasharray="4 5"/>
    <polyline points="${pts.map(xy).join(" ")}" stroke="${colors[1]}" stroke-width="2" fill="none"/>
    ${pts.map(([u,v],i)=>`<g><title>Iteration ${i+1}</title>${circle(u,v,i===pts.length-1?6:4,i===pts.length-1?colors[0]:colors[1])}<text x="${u+9}" y="${v-6}" font-family="monospace" font-size="12" fill="#e8e9f3">${i+1}</text></g>`).join("")}
  </svg>`;
}
function latent() {
  const pool=state.population.filter(e=>e.brain.kind==="latent");
  const e=pool.find(e=>e.id===entityID)||pool[0];
  const top=heading("Latent Observatory","Inspect the last computation separately from environmental time.",e?select("Entity","latent-id",pool.map(a=>a.id),e.id):"");
  if(!e)return top+`<section class="panel stack"><p>No latent entities remain in this population.</p><button data-do="edit">Configure a new population</button></section>`;
  const b=e.brain, rows=b.trajectory;
  const heat=(row,label)=>`<span>${label}</span><div>${row.map((v,i)=>`<i style="background:${v<0?colors[1]:colors[0]};opacity:${Math.min(1,.1+.9*Math.abs(v))}" title="${label} [${i}] = ${number(v)}"></i>`).join("")}</div>`;
  return top+`<div class="dual"><section class="panel stack"><h2>Hidden activations</h2>
    ${strip({"Tick":state.tick,Iterations:b.steps,"Depth cap":b.depth,Width:b.latent.length})}
    <div class="heat">${rows.map((r,i)=>heat(r,"K "+(i+1))).join("")}${b.forecast?.length?heat(b.forecast,"Next"):""}</div>
    <p class="small">Violet is negative, mint positive. Opacity increases with magnitude up to one. Next shows the predicted latent vector.</p>
    ${compact({trajectory:rows,forecast:b.forecast})}
    ${pairs({"Adaptive depth":b.adaptive?"On":"Off",Observation:e.obs,"Last prediction":e.age?e.prediction:null,Accuracy:accuracy(e)})}</section>
    <section class="panel stack"><h2>Computation trajectory</h2>
    ${rows.length>1?projection(rows):blank("At least two iterations are needed for a projection.")}
    <p class="small">Approximate PCA, fitted separately to this trajectory. Iterations can overlap. Axis directions and scale can change each tick. Separation alone cannot establish abstraction.</p>
    ${chart("compute",colors[1])}</section></div>`;
}
function network(events){
  // Count recorded deliveries, including individual recipients of broadcasts.
  // These observations alone do not tell us whether receivers use a message.
  const links=new Map();
  for(const e of events){
    if(!e.actor||e.applied===false)continue;
    for(const id of e.recipients||[e.recipient]){
      if(!id)continue;
      const k=[e.actor,id,e.type].join("|");
      if(!links.has(k))links.set(k,{source:e.actor,target:id,type:e.type,n:0});
      links.get(k).n++;
    }
  }
  const list=[...links.values()].sort((a,b)=>b.n-a.n).slice(0,12);
  if(!list.length)return blank("No addressed deliveries in the recent event window.");
  const senders=[...new Set(list.map(a=>a.source))],receivers=[...new Set(list.map(a=>a.target))];
  const height=Math.max(116,Math.max(senders.length,receivers.length)*32);
  const y=(arr,id)=>height*(arr.indexOf(id)+.5)/arr.length;
  const label=(id,arr,left)=>{
    const h=y(arr,id), x=left?144:336;
    const color=worldColor(state.population.find(e=>e.id===id)?.world);
    const short=id.length<=16?id:id.slice(0,6)+"…"+id.slice(-8);
    return `<g><title>${esc(id)}</title>${circle(x,h,4,color)}<text x="${left?x-12:x+12}" y="${h+4}" font-size="12" font-family="monospace" text-anchor="${left?"end":"start"}" fill="#d1dae9">${esc(short)}</text></g>`;
  };
  const paths=list.map(({source,target,type,n})=>{
    const a=y(senders,source), b=y(receivers,target);
    const col=type==="message"?colors[1]:colors[0];
    return `<path d="M144 ${a} C245 ${a} 235 ${b} 336 ${b}" stroke="${col}" stroke-opacity=".65" fill="none" stroke-width="${1+Math.sqrt(n)}"><title>${esc(source)} → ${esc(target)} · ${type} × ${n}</title></path>`;
  }).join("");
  return `<div class="between"><span class="eyebrow">Sender</span>${icon("right")}<span class="eyebrow">Receiver</span></div>
    <svg viewBox="0 0 480 ${height}" role="img" aria-label="Recent directed deliveries by entity">${paths}${senders.map(id=>label(id,senders,true)).join("")}${receivers.map(id=>label(id,receivers,false)).join("")}</svg>
    <p class="small">${list.length} of ${links.size} recent routes. Width increases with delivery count. Violet means local messages, mint cross-world transfers. Delivery alone does not establish influence.</p>
    <details><summary>Delivery counts</summary>${table(["Sender","Receiver","Type","Count"],list.map(a=>`<tr><td>${esc(a.source)}</td><td>${esc(a.target)}</td><td>${esc(a.type)}</td><td>${a.n}</td></tr>`))}</details>`;
}
function interactions(){
  const events=recent();
  const types=[...new Set(events.map(e=>e.type))].sort();
  const log=events.filter(e=>!eventFilter||(eventFilter==="channel"?e.source:e.type===eventFilter));
  const channels=state.config.channels.map(ch=>{
    const event=events.find(e=>e.source===ch.source&&e.target===ch.target&&e.type===ch.kind);
    return `<tr><td>${esc(ch.source)} → ${esc(ch.target)}</td><td>${esc(ch.kind)}</td><td class="n">${ch.period}</td><td>${event?`t${event.tick} · ${event.applied===false?"skipped":event.value}`:"—"}</td></tr>`;
  });
  return heading("Interaction Observatory","Inspect permitted routes and the recent event window. Expand an event to see its fields.")+
  `<div class="dual"><div class="stack"><section class="panel"><header><h2>Cross-world permissions</h2><button class="bare minor" data-do="edit">Edit ${icon("right")}</button></header>
    ${channels.length?table(["Channel","Type","Period","Recent value"],channels):blank("These worlds are isolated.")}</section>
    <section class="panel stack"><h2>Delivery network</h2>${network(events)}</section>
    <section class="panel stack"><h2>Resource history</h2>${chart("energy",colors[2])}${pairs(Object.fromEntries(state.worlds.map(w=>[w.id+" stock",w.stock])))}</section>
    <section class="field">${timeline()}</section></div>
    <section class="panel"><header><h2>Event log</h2>
    <select id="filter" aria-label="Filter events"><option value="">All types</option><option value="channel" ${eventFilter==="channel"?"selected":""}>All channels</option>${options([...new Set([...types,...(eventFilter&&eventFilter!=="channel"?[eventFilter]:[])])],eventFilter)}</select></header>
    ${log.map(logRow).join("")||blank("No matching events in this window.")}</section></div>`;
}
const check = (label,id,on) => `<label><input id="${id}" type="checkbox" ${on?"checked":""}>${label}</label>`;
let raw=null;
function editDraft(){
  draft=clone(state.config);
  editor=Math.max(0,draft.worlds.findIndex(w=>w.id===worldID));raw=null;
}
function builder(){
  if(!draft)editDraft();
  const w=draft.worlds[editor], evo=draft.evolution;
  const ids=draft.worlds.map(x=>x.id);
  const title=heading("World Builder","Start from the original specification. Existing runs are preserved.",`<button data-do="reset">Reset to run ${pad(state.run)}</button>`);
  if(raw!==null)return title+`<form id="new" class="panel stack"><header><h2>Configuration JSON</h2><button type="button" data-do="form">Return to form</button></header>
    <label>Full specification · validated before launch<textarea spellcheck="false" id="raw">${esc(raw)}</textarea></label>
    <div class="actions"><button class="accent">Create run ${icon("right")}</button></div></form>`;
  const links=draft.channels.map((c,i)=>`<div class="row"><span class="mono small grow">${esc(c.source)} → ${esc(c.target)} · ${esc(c.kind)} / ${c.period}</span>
    <button type="button" class="bare" aria-label="Remove channel ${i+1}" data-do="unlink" data-id="${i}">${icon("close")}</button></div>`).join("");
  return title+`<form id="new" class="dual">
    <section class="panel stack">
      <div class="between"><h2>Worlds</h2><button type="button" data-do="add-world" ${ids.length>=8?"disabled":""}>${icon("plus")} Add world</button></div>
      <div class="row">${ids.map((id,i)=>`<button type="button" class="minor ${i===editor?"selected":""}" data-do="draft" data-id="${i}">${esc(id)}</button>`).join("")}</div>
      <div class="dual"><label>World ID<input id="world-id" required maxlength="24" pattern="[A-Za-z][A-Za-z0-9_\\-]{0,23}" value="${esc(w.id)}"></label>${select("Substrate","kind",kinds,w.kind)}</div>
      <div class="triptych">${field("Size","size",w.size,2,64)}${field("Law","law",w.law,0,255)}${field("Period","period",w.period,1)}</div>
      <div class="triptych">${field("Stock","stock",w.stock)}${field("Recharge","recharge",w.recharge)}${field("Initial energy","energy",w.energy)}</div>
      <h3>Founding entities</h3>
      <label>Comma-separated controllers<input id="controllers" required value="${esc(w.entities.join(", "))}"></label>
      <p class="small">Choose 1–32 controllers per world from fsm, random, table and latent. Across all worlds, the limit is 64.</p>
      <div class="dual">${select("Exploration","policy",policies,w.policy)}${field("Depth cap","depth",w.depth,1,16)}</div>
      <div class="row">${check("Adaptive depth","adaptive",w.adaptive)}${check("Learning","learning",w.learning)}${check("Local messages","mixed",w.mixed)}</div>
      <details><summary>Learning and environment</summary><div class="stack">
        ${select("Latent loss","objective",["squared","huber"],w.objective||"squared")}
        <div class="dual">${["noise","drift"].map(k=>`<label>${k==="noise"?"Transition noise":"Law drift"}<input id="${k}" type="number" step="any" min="0" max="1" required value="${w[k]??0}"></label>`).join("")}</div>
        ${check("Allow changes to this world","mutable",w.mutable!==false)}
        <p class="small">Noise replaces a successor with a uniform draw. Drift flips a random law bit. Both values are probabilities.</p>
      </div></details>
      <div class="actions"><button type="button" data-do="remove-world" class="bare danger" ${ids.length<2?"disabled":""}>Remove world & routes</button></div>
    </section>
    <div class="stack"><section class="panel stack"><h2>Selection</h2>
      ${check("Mate within architecture","assortative",evo.assortative)}
      <div class="dual">${select("Mode","mode",["off","objective","novelty","quality_diversity"],evo.mode)}${field("Interval","interval",evo.interval,2)}</div>${check("Inherit acquired parameters","inherit",evo.inherit)}
    </section>
    <section class="panel stack"><h2>Channel permissions</h2><div>${links||blank("No routes enabled.")}</div>
      ${ids.length>1?`<details><summary>Add a directed channel</summary><div class="stack">
        <div class="dual">${select("Source","from",ids,ids[0])}${select("Target","to",ids,ids[1])}</div>
        <div class="dual">${select("Type","channel",channelKinds,"information")}${field("Period","freq",1,1)}</div>
        <p class="small" id="alignment-help" hidden>Use equal sizes of at least four with a table learner in each world. Survey exploration traces an action-0 cycle before testing other operations. The channel can abstain.</p>
        <button type="button" data-do="link">Add channel</button></div></details>`:""}
    </section><section class="panel stack">${field("Seed","seed",draft.seed,0,2147483647)}
      <p class="small">For custom rules, relabeling, noise, boundary conditions and channel mappings, edit the full specification. JSON edits apply when creating a run.</p>
      <div class="actions"><button type="button" data-do="json">Edit JSON</button><button class="accent">Create run ${icon("right")}</button></div>
    </section></div></form>`;
}
function saveDraft(){
  if(raw!==null){raw=$("raw").value;return;}
  const w=draft.worlds[editor], id=$("world-id").value;
  if(w.size!==+$("size").value) delete w.labels;
  for(const c of draft.channels){
    if(c.source===w.id)c.source=id;
    if(c.target===w.id)c.target=id;
  }
  w.id=id;
  for(const k of ["size","law","stock","energy","period","recharge","depth"])w[k]=$(k).valueAsNumber;
  for(const k of ["adaptive","learning","mixed","mutable"])w[k]=$(k).checked;
  for(const k of ["noise","drift"])w[k]=$(k).valueAsNumber;
  w.objective=$("objective").value;
  for(const k of ["kind","policy"])w[k]=$(k).value;
  w.entities=$("controllers").value.split(",").map(s=>s.trim()).filter(Boolean);
  draft.seed=$("seed").valueAsNumber;
  draft.evolution={mode:$("mode").value,interval:$("interval").valueAsNumber,inherit:$("inherit").checked,assortative:$("assortative").checked};
}
function editAction(action,id){
  if(action==="reset"){editDraft();render();return;}
  if(action==="form"){raw=null;render();return;}
  if(!$("new").reportValidity())return;
  const c=action==="link"?{source:$("from").value,target:$("to").value,kind:$("channel").value,period:$("freq").valueAsNumber}:null;
  saveDraft();
  let w=draft.worlds[editor];
  if(action==="json")raw=JSON.stringify(draft,null,2);
  if(action==="draft")editor=+id;
  if(action==="add-world"){
    let i=1;while(draft.worlds.some(x=>x.id==="World"+i))i++;
    draft.worlds.push({id:"World"+i,kind:"algebraic",size:8,law:0,period:1,stock:40,recharge:3,energy:32,entities:["fsm","table"],depth:3,adaptive:true,policy:"random",learning:true,mixed:false});
    editor=draft.worlds.length-1;
  }
  if(action==="remove-world"){
    draft.channels=draft.channels.filter(ch=>ch.source!==w.id&&ch.target!==w.id);
    draft.worlds.splice(editor,1);editor=0;
  }
  if(action==="link")draft.channels.push(c);
  if(action==="unlink")draft.channels.splice(+id,1);
  render();
}
// Protocol graphics consume stored observations. All inference, including
// resampling, stays in the versioned computation layer.
const highlights={
  "EXP-001":["latent_held_out","table_held_out","symbolic_held_out","latent_seen"],
  "EXP-002":["adaptive","fixed","shuffled","step_budget"],
  "EXP-003":["objective_panel","off_panel","novelty_panel","quality_diversity_panel"],
  "EXP-004":["live","shuffled","listening","chance"],
  "EXP-005":["aligned_auc","cold_auc","raw_auc","latent_aligned_auc"],
  "EXP-006":["coupled_agreement","isolated_agreement","partial_agreement"],
  "EXP-007":["coupled_response_gain","fixed_response_gain","coupled_diversity"],
  "EXP-008":["stable_accuracy","regrouped_accuracy","isolated_accuracy"],
  "EXP-009":["continuous_late","detector_late","oracle_late","stationary_false_alarms"],
  "EXP-010":["stable_live","stable_erased","stable_net_savings","shifted_net_savings"],
  "EXP-012":["adaptive","fixed","shuffled","oracle"],
  "EXP-013":["shifted_objective_on_held_out","shifted_objective_off_held_out"]
};
const signed = x => (x>0?"+":"")+number(x);
const metricList = (m,keys) => pairs(Object.fromEntries(keys.filter(k=>Number.isFinite(m[k])).map(k=>[cap(k),number(m[k])])));
const allMetrics = m => `<details><summary>All ${Object.keys(m).length} metrics</summary>${metricList(m,Object.keys(m))}</details>`;
const scorebar = (label,x,color) => `<div class="scorebar"><span>${esc(label)}</span><span class="track"><i style="width:${x*100}%;background:${color}"></i></span><output>${pct(x)}</output></div>`;

function alignmentView(d){
  const cases=d.cases;
  const chosen=cases[anchorCase]||cases[0];
  const anchors=new Set(chosen.anchors.map(pair=>pair[0]));
  const n=d.size, step=276/n, pos=i=>24+(i+.5)*step;
  const source=d.source[sourceIndex], target=chosen.mapping[sourceIndex];
  let marks="";
  for(let i=0;i<n;i++){
    const x=pos(i), y=pos(i);
    marks+=`<path d="M24 ${y}H300M${x} 24V300" stroke="#2a374a" stroke-width=".65"/>`;
    if(i%4===0)marks+=`<g fill="#aab9cf" text-anchor="middle" font-family="monospace" font-size="9"><text x="${x}" y="16">${i}</text><text x="12" y="${y+3}">${i}</text></g>`;
  }
  for(let i=0;i<n;i++){
    const y=pos(i), j=chosen.mapping[i], correct=j===d.truth[i];
    marks+=circle(pos(d.truth[i]),y,4.5,"none","#b4c0d8");
    if(j!=null)marks+=circle(pos(j),y,3.1,anchors.has(i)?colors[2]:correct?colors[0]:"#ff9188");
    marks+=`<rect x="24" y="${y-step/2}" width="276" height="${step}" fill="#82cbff" fill-opacity="${i===sourceIndex?.15:0}" data-do="matrix-row" data-id="${i}"><title>Source ${i} · predicted ${esc(j)} · true ${esc(d.truth[i])}</title></rect>`;
  }
  const rows=cases.map((c,i)=>`<tr><td><button class="minor ${chosen===c?"selected":""}" data-do="anchors" data-id="${i}" aria-pressed="${c===chosen}">${c.anchors.length} ${c.anchors.length===1?"anchor":"anchors"}</button></td>
    <td class="n">${pct(c.coverage)}</td><td class="n">${pct(c.match)}</td><td class="n">${pct(c.scores.learned)}</td></tr>`);
  const names={learned:"Learned",lookup:"Lookup",raw:"Raw labels",uniform:"Uniform",symbolic:"Symbolic",scrambled:"Scrambled",rewired:"Rewired",oracle:"Oracle"};
  const successors=pair=>pair.map(x=>x??"—").join(", ");
  return `<div class="stack">
    <h3>Anchor sensitivity</h3>
    ${table(["Case","Assigned","Matched","Test accuracy"],rows)}
    <p class="small">Select a case. Matched counts all source nodes, including abstentions as misses. Test accuracy uses the held-out operation.</p>
    <div class="diagnostic-grid">
      <div>
        <h3>Source rows × target columns</h3>
        <svg class="matrix" viewBox="0 0 310 310" role="img" aria-label="Estimated node alignments over true node correspondences">${marks}</svg>
        <div class="row small muted"><span>○ True</span><span class="jade">● Matched</span><span class="danger">● Missed</span><span style="color:var(--gold)">● Anchor</span></div>
      </div>
      <div class="stack"><h3>Operation 2 · ${chosen.anchors.length} anchors</h3>
        ${Object.entries(names).filter(([k])=>Number.isFinite(chosen.scores[k])).map(([k,label])=>scorebar(label,chosen.scores[k],k==="learned"?colors[0]:k==="rewired"?colors[2]:colors[1])).join("")}
        <p class="small">Rewired changes the tested operation. Only anchors reveal true matches to the learner. The oracle receives all matches.</p>
      </div>
    </div>
    <div class="inspect-row">${select("Inspect source","source-node",d.source.map((_,i)=>i),sourceIndex)}
      ${pairs({"Predicted target":target??"Abstained","True target":d.truth[sourceIndex],"Source successors":successors(source),"Mapped target successors":target==null?"—":successors(d.target[target])})}
    </div>
  </div>`;
}
function depthView(d){
  const sizes=[...new Set(d.cells.map(c=>c.size))];
  const cells=d.cells.filter(c=>depthSize==="All"||String(c.size)===depthSize);
  const lengths=[...new Set(cells.map(c=>c.length))].sort((a,b)=>a-b);
  const mean=(rows,k)=>rows.reduce((sum,r)=>sum+r[k]*r.n,0)/rows.reduce((sum,r)=>sum+r.n,0);
  const series=lengths.map(size=>{
    const subset=cells.filter(c=>c.length===size);
    return `<div class="depth-pair"><div class="between"><strong>Length ${size}</strong><small>Mean depth ${mean(subset,"mean_depth").toFixed(2)}</small></div>
      ${scorebar("Adaptive",mean(subset,"adaptive"),colors[0])}${scorebar("Fixed",mean(subset,"fixed"),colors[1])}</div>`;
  }).join("");
  const controls=["shuffled","oracle","symbolic","untrained","rewired"];
  return `<section class="stack"><div class="between"><h3>Accuracy by composition length</h3>
    ${select("Graph size","depth-size",["All",...sizes.map(String)],depthSize)}</div>
    <div class="depth-grid">${series}</div>
    <p class="small">${cells.reduce((sum,c)=>sum+c.n,0)} queries. Each graph size has the same average update budget across the adaptive, fixed, shuffled and oracle conditions. Individual lengths can receive different allocations.</p>
    <details><summary>Control accuracy by length</summary>
      ${table(["Length",...controls.map(cap)],lengths.map(len=>`<tr><td>${len}</td>${controls.map(k=>`<td class="mono">${pct(mean(cells.filter(c=>c.length===len),k))}</td>`).join("")}</tr>`))}
      <p class="small">Symbolic receives the rules and timing. Untrained and rewired use oracle timing.</p>
    </details></section>`;
}
function inheritanceView(d){
  const rows=["stationary","shifted"].flatMap(regime=>["random","objective","niche"].map(selector=>{
    const subset=d.arms.filter(a=>a.regime===regime&&a.selector===selector);
    const off=subset.find(a=>!a.inherit), on=subset.find(a=>a.inherit);
    if(!off||!on)return "";
    return `<tr><td>${cap(regime)} · ${selector}</td><td class="n">${pct(off.held_out)}</td><td class="n">${pct(on.held_out)}</td><td class="n">${signed(on.held_out-off.held_out)}</td><td class="n">${signed(on.diversity-off.diversity)}</td></tr>`;
  }));
  return `<h3>Held-out prediction accuracy</h3>${table(["Regime · selector","Fresh","Inherited","Δ accuracy","Δ diversity"],rows)}
    <p class="small">Each change is inherited minus fresh. Diversity measures architectural variety using the Gini–Simpson index. The learning-only arm has no inheritance contrast.</p>`;
}

function resultView(r){
  let graphic="";
  if(r.code==="EXP-011"&&r.details?.cases?.length)graphic=alignmentView(r.details);
  if(r.code==="EXP-012"&&r.details?.cells?.length)graphic=depthView(r.details);
  if(r.code==="EXP-013"&&r.details?.arms?.length)graphic=inheritanceView(r.details);
  const keys=highlights[r.code]||Object.keys(r.metrics).filter(k=>k!=="effect").slice(0,4);
  return `<section class="panel stack" id="single-result"><div class="between"><h2>${esc(r.code)} · Seed ${esc(r.seed)}</h2>
    <span class="mono">Effect <strong class="jade">${signed(r.metrics.effect)}</strong></span></div>
    <p>${esc(r.description)}</p>${graphic||metricList(r.metrics,keys)}
    <p class="small">${esc(r.caveat)}</p>${allMetrics(r.metrics)}${compact(r)}</section>`;
}
function panelView({summary:s,records}){
  const width=Math.max(...s.by_seed.map(r=>Math.abs(r.effect)))||1;
  const bars=s.by_seed.map(r=>{
    const id=records.find(x=>x.seed===r.seed)?.id;
    const w=50*Math.abs(r.effect)/width;
    return `<button class="seedbar bare" data-do="inspect-seed" data-id="${esc(id)}" title="Open saved details for seed ${esc(r.seed)}" aria-pressed="${result?.id===id}">
      <span class="mono">${esc(r.seed)}</span><span class="track"><i style="width:${w}%;margin-left:${r.effect<0?50-w:50}%;background:${r.effect<0?colors[1]:colors[0]}"></i></span>
      <span class="mono">${signed(r.effect)}</span>${icon("next")}</button>`;
  }).join("");
  return `<section class="panel stack" id="panel-result">
    <div class="between"><h2>${esc(s.code)} · Paired results</h2><span class="pill">${s.n} seeds</span></div>
    <p>${esc(s.description)}</p>
    <div class="between"><div><div class="eyebrow">Mean effect</div><strong class="big jade">${signed(s.effect)}</strong></div>
      <div><div class="eyebrow">95% bootstrap interval</div><span class="mono">${s.percentile95.map(signed).join(" to ")}</span></div>
      <div><div class="eyebrow">SD</div><span class="mono">${number(s.sd)}</span></div></div>
    <div><div class="between small muted"><span>Seed</span><span>${s.wins} positive · ${s.ties} zero · ${s.n-s.wins-s.ties} negative</span><span>Effect</span></div>${bars}</div>
    <p class="small">Choose a seed to inspect its measurements. The line marks zero. The interval resamples seeds and can be unstable with so few independent observations.</p>
    <p class="small">${esc(s.caveat)}</p>
    <details><summary>Mean measurements</summary>${metricList(s.means,Object.keys(s.means))}</details>${compact(s)}</section>`;
}
function studio(){
  const seed=studySeed??state.config.seed;
  const running=!!batch;
  const lock=running?"disabled":"";
  const buttons=Object.entries(state.titles).map(([id,name])=>`<button class="study-item ${id===code?"selected":""}" data-do="protocol" data-id="${esc(id)}" aria-pressed="${id===code}" ${lock}><span class="mono">${esc(id)}</span>${esc(name)}</button>`).join("");
  const currentResult=result?.code===code;
  const currentPanel=panel?.summary.code===code;
  return heading("Experiment Studio","Run a protocol independently of the open simulation. Each seed is one paired observation.",
    `<button data-page="archive">${icon("archive")} Saved results</button>`)+
    `<div class="studio-layout">
      <section class="stack tight protocol-list">${buttons}</section>
      <div class="stack">
        <form class="panel stack" id="study">
          <div class="between"><h2>${esc(state.titles[code])}</h2><span class="pill">${esc(code)}</span></div>
          <fieldset class="study-fields" ${lock}>
            ${field("First seed","study-seed",seed,0,2147483648-repeats)}
            ${select("Seeds","repeats",[1,2,3,4,5,6,7,8],repeats)}
            <button class="accent" id="run-study">${icon("studio")} Run ${esc(code)}</button>
          </fieldset>
          <div id="study-progress" role="status" class="small muted">${esc(runNotice||"Seeds run consecutively. Each completed result is saved in the archive.")}</div>
          ${running?`<div class="row"><progress class="grow" aria-label="Completed seeds" id="completed" max="${batch.count}" value="${batch.records.length}"></progress><button type="button" data-do="cancel-study" id="cancel-study">Stop after current seed</button></div>`:""}
        </form>
        ${currentPanel?panelView(panel):""}${currentResult?resultView(result):""}
      </div>
    </div>`;
}
function showResult(r){
  result=r;anchorCase=undefined;sourceIndex=0;depthSize="All";
}
async function runStudy(){
  studySeed=$("study-seed").valueAsNumber;repeats=+$("repeats").value;
  const job={code,seed:studySeed,count:repeats,records:[],cancelled:false};
  batch=job;busy=true;panel=null;runNotice="Starting…";showResult(null);render();
  const status=message=>{runNotice=message;if($("study-progress"))$("study-progress").textContent=message;};
  try{
    for(let i=0;i<job.count&&!job.cancelled;i++){
      status(`${i} / ${job.count} saved · Running seed ${job.seed+i}`);
      const record=await api("study",{code:job.code,seed:job.seed+i});
      job.records.push(record);
      if($("completed"))$("completed").value=job.records.length;
    }
    if(stopped)return;
    if(job.records.length===job.count&&job.count>1){
      status("All seeds saved · Computing paired summary…");
      if($("cancel-study"))$("cancel-study").disabled=true;
      const summary=await api("summary",{ids:job.records.map(r=>r.id)});
      panel={summary,records:job.records};
    }else showResult(job.records.at(-1));
    status(job.records.length===job.count?`Saved ${job.count} of ${job.count} results.`:`Stopped after ${job.records.length} of ${job.count} seeds. Completed records are in the archive.`);
  }catch(err){
    showResult(job.records.at(-1));
    status(`Interrupted. ${job.records.length} of ${job.count} records confirmed saved. Check the archive before retrying.`);throw err;
  }finally{
    batch=null;busy=false;toolbar();
    if(page==="studio")render();
    if(page==="archive")await readArchive();
  }
}
async function compareRun(id){
  const other=archive.runs.find(r=>r.run===id);
  const target=Math.min(state.tick,other.tick);
  if(target<Math.max(firstTick(),other.start)) throw Error("These histories do not overlap at or before the displayed tick. Open a later frame to compare.");
  busy=true;toolbar();
  try {
    const frame=run=>api(`state?run=${run}&tick=${target}`);
    comparison=await Promise.all([target===state.tick?state:frame(state.run),frame(id)]);
    if(page==="archive"){render();$("comparison").scrollIntoView({block:"center"});}
  }finally{busy=false;toolbar();}
}
function comparisonView([left,right]){
  const tick=left.tick;
  const cell=(x,v)=>`<td class="n">${esc(v(x))}</td>`;
  const last=x=>x.history.at(-1);
  const metrics={
    Seed:x=>x.config.seed,
    "Parent run":x=>x.parent,
    "Start tick":x=>x.start,
    "Selection":x=>x.config.evolution.mode,
    "Permitted channels":x=>x.config.channels.length,
    "Prediction accuracy":x=>last(x).trials?pct(last(x).accuracy):"—",
    "Predictions":x=>last(x).trials,
    "Internal steps":x=>last(x).compute,
    "Population energy":x=>last(x).energy,
    "Architectures":x=>last(x).diversity,
    "World laws":x=>x.worlds.map(w=>w.id+" "+w.law).join(", ")
  };
  return `<section id="comparison" class="panel stack">
    <div class="between"><h2>Common tick · ${tick}</h2><button class="bare" data-do="clear" aria-label="Close comparison">${icon("close")}</button></div>
    <p class="small">Latest shared tick up to the displayed frame. Branches include earlier lifetime counts. Different seeds or initial conditions can change these results.</p>
    ${table(["Metric","Run "+pad(left.run),"Run "+pad(right.run)],Object.entries(metrics).map(([k,v])=>`<tr><td>${k}</td>${cell(left,v)}${cell(right,v)}</tr>`))}
    <div class="dual">${[left,right].map(x=>`<details><summary>Run ${pad(x.run)} specification</summary><pre>${json({changes:x.changes,config:x.config})}</pre></details>`).join("")}</div></section>`;
}
function archiveEndpoint(code,offset){
  const params=new URLSearchParams();
  if(code)params.set("code",code);
  if(offset)params.set("offset",String(offset));
  return "archive"+(params.toString()?"?"+params:"");
}
async function readArchive(filter=archiveCode,offset=studyOffset,restore=false){
  const index=await api(archiveEndpoint(filter,offset));
  if(page!=="archive")return;
  if(filter!==archiveCode)chosenStudies.clear();
  archive=index;archiveCode=filter;studyOffset=offset;render();
  if(restore)$("studies").scrollIntoView({block:"start"});
}
function archiveControls(){
  return `<div class="between" id="study-browser">
    <select id="archive-code" aria-label="Filter by protocol">
      <option value="">All protocols</option>
      ${Object.entries(state.titles).map(([id,title])=>`<option value="${esc(id)}" ${archiveCode===id?"selected":""}>${esc(id)} · ${esc(title)}</option>`).join("")}
    </select>
    <div class="row tight">
      <button class="minor" data-do="newer" ${studyOffset?"":"disabled"}>${icon("prev")} Newer</button>
      <span class="mono small">${archive.studies.length?`${studyOffset+1}–${studyOffset+archive.studies.length}`:"0"}</span>
      <button class="minor" data-do="older" ${archive.has_more?"":"disabled"}>Older ${icon("next")}</button>
    </div></div>`;
}
function savedStudies(){
  if(!archive.studies.length)return blank("No protocol results yet.");
  const chosen=[...chosenStudies.values()];
  const rows=archive.studies.map((r,i)=>{
    const ticked=chosenStudies.has(r.id);
    const blocked=r.id==null||!ticked&&(chosen.length>=8||chosen.some(other=>other.code!==r.code||other.seed===r.seed||other.source!==r.source||other.version!==r.version));
    return `<tr><td><input type="checkbox" class="study-check" value="${esc(r.id)}" aria-label="Select ${esc(r.code)} seed ${esc(r.seed)} saved record ${esc(r.id)}" ${ticked?"checked":""} ${blocked?"disabled":""}></td>
      <td>${esc(r.code)} · ${esc(r.title||state.titles[r.code])}</td><td class="n">${esc(r.seed)}</td><td class="n">${signed(r.metrics.effect)}</td><td class="mono small">${esc(r.created)}</td>
      <td><button data-do="result" data-id="${i}">Inspect</button></td></tr>`;
  });
  return `<div class="stack"><div class="between"><p class="small">Select 2–8 distinct seeds from one protocol and source version. This reuses saved measurements.</p>
    <div class="row"><button class="bare minor" data-do="clear-panel" ${chosen.length?"":"disabled"}>Clear</button><button id="reanalyze" class="accent" data-do="reanalyze" ${chosen.length<2?"disabled":""}>Analyze ${chosen.length} seeds</button></div></div>
    ${table(["Use","Protocol","Seed","Effect","Created",""],rows)}</div>`;
}
async function inspectSaved(r){
  if(busy)return;
  busy=true;toolbar();
  try{
    const full=r.id!=null?await api("study?id="+encodeURIComponent(r.id)):r;
    if(page!=="archive")return;
    panel=null;code=full.code;studySeed=full.seed;repeats=1;
    runNotice=`Saved record ${full.id??""} · ${full.created}`;showResult(full);
    await openPage("studio");
  }finally{busy=false;toolbar();}
}
async function analyzeSaved(){
  if(busy)return;
  const records=[...chosenStudies.values()];
  busy=true;toolbar();
  try{
    const summary=await api("summary",{ids:records.map(r=>r.id)});
    if(page!=="archive")return;
    code=summary.code;studySeed=Math.min(...summary.seeds);repeats=1;
    panel={summary,records};showResult(null);
    runNotice="Reanalysis of saved records. New runs use the seed controls above.";
    await openPage("studio");
  }finally{busy=false;toolbar();}
}
async function inspectSeed(id){
  if(busy)return;
  const saved=panel.records.find(r=>r.id===id);
  busy=true;toolbar();
  try{
    const full=saved.details?saved:await api("study?id="+encodeURIComponent(id));
    if(page!=="studio"||code!==full.code)return;
    showResult(full);render();$("single-result").scrollIntoView({block:"start"});
  }finally{busy=false;toolbar();}
}
function archiveView() {
  const title=heading("Research Archive","Open one of the latest 100 runs or review stored results in groups of 50.",`<button data-do="refresh">Refresh</button>`);
  if(!archive)return title+blank("Reading records…");
  return title+`<div class="stack">${comparison?comparisonView(comparison):""}<section class="panel"><header><h2>Simulation runs</h2><button data-do="download" class="minor">${icon("save")} Run ${pad(state.run)} config</button></header>
    ${table(["Run","Parent","Seed","Start","Head","Created","Compare with "+pad(state.run),""],archive.runs.map(r=>`<tr><td class="n">${pad(r.run)}</td><td>${r.parent?pad(r.parent):"—"}</td><td class="n">${r.seed}</td><td>${r.start}</td><td>${r.tick}</td><td class="mono small">${esc(r.created)}</td><td>${r.run===state.run?"Current":`<button data-do="compare" data-id="${r.run}">Compare</button>`}</td><td><button data-do="load" data-id="${r.run}">Open ${icon("right")}</button></td></tr>`))}
    </section>
    <section class="panel stack"><h2>Open run · ${pad(state.run)}</h2>
      ${pairs({Version:state.version,"Source matches":state.source_matches?"Yes":"No",Parent:state.parent,"Start tick":state.start})}
      <details><summary>Configuration and branch changes</summary><pre>${json({config:state.config,changes:state.changes})}</pre></details>
    </section>
    <section class="panel" id="studies"><header><h2>Protocol results</h2><button class="bare" data-page="studio">Experiment Studio ${icon("right")}</button></header>
      ${archiveControls()}
      <div id="saved-studies">${savedStudies()}</div>
    </section></div>`;
}
const pages={cosmos,builder,entities:entityLab,evolution,latent,interactions,studio,archive:archiveView};
function branchDialog(){
  const w=selected();
  $("dialog").innerHTML=`<form id="fork" class="stack">
    <h2 id="dialog-title">Branch at tick ${state.tick}</h2>
    <p>Copy the current state to a new run. Run ${pad(state.run)} keeps its original history.</p>
    ${select("World","fork-id",state.worlds.map(v=>v.id),w.id)}
    <label>Intervention<select id="change"><option value="">Exact copy</option><option value="law">Replace law</option><option value="stock">Set stock</option><option value="recharge">Set recharge</option><option value="noise">Set noise</option><option value="learning">Set learning</option></select></label>
    <div id="change-input"></div>
    <div class="actions"><button type="button" class="bare" data-do="cancel">Cancel</button><button class="accent">${icon("branch")} Create branch</button></div>
    <p id="fork-error" class="danger" role="alert"></p>
  </form>`;
  $("dialog").showModal();
}
function branchInput(){
  const w=state.worlds.find(v=>v.id===$("fork-id").value), key=$("change").value;
  $("change-input").innerHTML=key==="learning"?select("Learning","value",["Enabled","Disabled"],w.learning?"Enabled":"Disabled"):
    key==="noise"?`<label>New noise probability<input id="value" type="number" required min="0" max="1" step="any" value="${w.noise}"></label>`:
      key?field("New "+key,"value",w[key]??0,0,key==="law"?255:4096):"";
}
async function openPage(next){
  pause();
  if(page==="builder"&&$("new"))saveDraft();
  if(page==="studio"&&$("study-seed"))studySeed=$("study-seed").valueAsNumber;
  if(batch&&next!=="studio")batch.cancelled=true;
  page=next;
  if(page==="archive"){archive=null;comparison=null;chosenStudies.clear();studyOffset=0;archiveCode="";}
  if(page==="latent"){
    const e=entityOf();
    entityID=e?.brain.kind==="latent"?e.id:state.population.find(a=>a.brain.kind==="latent")?.id;
  }
  render();window.scrollTo(0,0);
  if(page==="archive")await readArchive();
}
function accept(data,reset=false){
  state=data;
  if(reset){worldID=state.worlds[0].id;entityID=undefined;focused=false;page="cosmos";draft=null;window.scrollTo(0,0);}
  if(state.tick>=state.limit)pause();
  render();
}
async function seek(tick){
  pause();
  if(busy)return;
  busy=true;toolbar();
  try{accept(await api(`state?run=${state.run}&tick=${tick}`));}
  finally{busy=false;toolbar();}
}
async function advance(n){
  if(busy || stopped) return;
  const replay=historyMode();
  const count=Math.min(n,(replay?state.head:state.limit)-state.tick);
  if(count<=0){pause();return;}
  busy=true;toolbar();
  try{
    const next=replay?await api(`state?run=${state.run}&tick=${state.tick+count}`):await api("step",{run:state.run,tick:state.tick,count});
    if(replay&&next.tick>=next.head)pause();
    accept(next);
  } catch(err){fail(err);}
  finally{busy=false;toolbar();}
  if(playing) timer=setTimeout(()=>advance(+$("speed").value),320);
}
async function changeRun(path,body){
  if(busy)return;
  pause();busy=true;toolbar();
  try{
    const data=await api(path,body);
    $("dialog").close();accept(data,true);
    if(path==="branch"){worldID=body.changes.world||$("fork-id")?.value||worldID;render();}
  }finally{busy=false;toolbar();}
}
async function submit(form) {
  if(busy)return;
  if(form.id==="new"){
    saveDraft();
    await changeRun("new",{config:raw!==null?JSON.parse(raw):draft});
  }else if(form.id==="fork"){
    const key=$("change").value;
    const changes=key?{world:$("fork-id").value,[key]:key==="learning"?$("value").value==="Enabled":$("value").valueAsNumber}:{};
    try{await changeRun("branch",{run:state.run,tick:state.tick,changes});}
    catch(err){$("fork-error").textContent=err.message;}
  }else if(form.id==="study"){
    $("notice").hidden=true;
    await runStudy();
  }
}
function saveSpec(){
  const link=document.createElement("a");
  link.href=URL.createObjectURL(new Blob([JSON.stringify(state.config,null,2)],{type:"application/json"}));
  link.download=`eidos-run-${state.run}-initial.json`;
  link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
}
function menu(open){
  $("rail").classList.toggle("open",open);
  $("menu").setAttribute("aria-expanded",String(open));
}
async function clickAction(el) {
  const {do:action,id,page:next}=el.dataset;
  if(action==="menu"){menu(!$("rail").classList.contains("open"));return;}
  menu(false);
  $("notice").hidden=true;
  if(action==="cancel"){$("dialog").close();return;}
  if(action==="dismiss")return;
  if(action==="stop"){
    if(batch)batch.cancelled=true;
    pause();
    $("dialog").innerHTML=`<div class="stack"><h2 id="dialog-title">End local session?</h2><p>Execution is paused. Stop the local server for all tabs? Saved records remain on disk.</p><div class="actions"><button data-do="cancel">Cancel</button><button class="danger" data-do="terminate">End session</button></div></div>`;
    $("dialog").showModal();return;
  }
  if(action==="terminate"){
    $("dialog").close();pause();await api("stop",{});stopped=true;toolbar();
    $("main").innerHTML=heading("Session ended","Your records are on disk. Restart the local server to continue.");return;
  }
  if(stopped||!state)return;
  if(action==="play"){
    if(playing)pause();else if(!busy){playing=true;await advance(+$("speed").value);}
    return;
  }
  if(next){await openPage(next);return;}
  switch(action){
    case "step":await advance(1);return;
    case "first":await seek(firstTick());return;
    case "last":await seek(state.head);return;
    case "world":worldID=id;break;
    case "prev-world":case "next-world":{
      const ws=state.worlds;
      worldID=ws[(ws.indexOf(selected())+ws.length+(action==="prev-world"?-1:1))%ws.length].id;break;
    }
    case "focus":focused=!focused;break;
    case "entity":{
      entityID=id;worldID=entityOf().world;
      if(page!=="entities"){await openPage("entities");return;}break;
    }
    case "edit":editDraft();await openPage("builder");return;
    case "branch":pause();branchDialog();return;
    case "protocol":
      studySeed=$("study-seed").valueAsNumber;
      if(code!==id)runNotice="";
      code=id;break;
    case "cancel-study":
      if(batch){batch.cancelled=true;el.disabled=true;el.textContent="Stopping…";}
      return;
    case "anchors":anchorCase=+id;break;
    case "matrix-row":sourceIndex=+id;break;
    case "inspect-seed":await inspectSeed(+id);return;
    case "clear-panel":chosenStudies.clear();$("saved-studies").innerHTML=savedStudies();return;
    case "older":await readArchive(archiveCode,studyOffset+50,true);return;
    case "newer":await readArchive(archiveCode,Math.max(0,studyOffset-50),true);return;
    case "reanalyze":await analyzeSaved();return;
    case "refresh":await openPage("archive");return;
    case "compare":if(!busy)await compareRun(+id);return;
    case "clear":comparison=null;break;
    case "load":await changeRun("load",{run:+id});return;
    case "result":await inspectSaved(archive.studies[+id]);return;
    case "download":saveSpec();return;
    default:if(page==="builder")editAction(action,id);return;
  }
  render();
}
document.addEventListener("click",ev=>{
  const el=ev.target.closest("[data-page],[data-do]");
  if(el)clickAction(el).catch(fail);
  else if(!ev.target.closest("#rail"))menu(false);
});
document.addEventListener("keydown",ev=>{
  if(ev.key==="Escape"){menu(false);pause();}
  if(ev.target.classList.contains("world")&&["Enter"," "].includes(ev.key)){
    ev.preventDefault();clickAction(ev.target).catch(fail);
  }
});
document.addEventListener("input",ev=>{
  if(ev.target.id==="scrub"){
    pause();$("tick").textContent=pad(ev.target.value);
    ev.target.style.setProperty("--pct",100*(+ev.target.value-firstTick())/Math.max(1,state.head-firstTick())+"%");
  }
});
document.addEventListener("change",ev=>{
  const {id,value}=ev.target;
  if(id==="channel")$("alignment-help").hidden=value!=="alignment";
  if(id==="repeats"){repeats=+value;$("study-seed").max=2147483648-repeats;}
  if(id==="study-seed")studySeed=ev.target.valueAsNumber;
  if(id==="source-node"){sourceIndex=+value;render();}
  if(id==="depth-size"){depthSize=value;render();}
  if(id==="archive-code")readArchive(value,0,true).catch(fail);
  if(ev.target.matches(".study-check")){
    if(ev.target.checked)chosenStudies.set(+value,archive.studies.find(r=>r.id===+value));else chosenStudies.delete(+value);
    const scroll=$("saved-studies").querySelector(".overflow").scrollLeft;
    $("saved-studies").innerHTML=savedStudies();
    $("saved-studies").querySelector(".overflow").scrollLeft=scroll;
    $("saved-studies").querySelector(`.study-check[value="${CSS.escape(value)}"]`)?.focus({preventScroll:true});
  }
  if(id==="scrub")seek(+value).catch(fail);
  if(id==="filter"){eventFilter=value;render();}
  if(id==="chart-metric"){chartMetric=value;render();}
  if(id==="latent-id"){entityID=value;render();}
  if(["change","fork-id"].includes(id))branchInput();
});
document.addEventListener("submit",ev=>{ev.preventDefault();submit(ev.target).catch(fail);});
document.addEventListener("visibilitychange",()=>{if(document.hidden)pause();});
$("nav").innerHTML=Object.entries(groups).map(([title,keys])=>`<span class="eyebrow">${title}</span>${keys.map(id=>`<button class="bare" data-page="${id}">${icon(id)}${workspaces[id]}</button>`).join("")}`).join("");
$("menu").innerHTML=icon("menu");
$("stop").innerHTML=icon("stop")+" End session";
$("step").innerHTML=icon("step")+" Step";
$("branch").innerHTML=icon("branch")+" Branch";
api("state").then(data=>accept(data,true)).catch(fail);
