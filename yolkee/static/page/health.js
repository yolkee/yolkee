/* ---------- Health: Apple Health numbers, sent each evening by a Shortcut on the iPhone ---------- */
function spark(series,color){
  if(series.length<2) return "";
  const v=series.map(s=>s.value), lo=Math.min(...v), hi=Math.max(...v), W=120, H=34, sp=hi-lo||1;
  const pts=v.map((x,i)=>`${(i/(v.length-1)*W).toFixed(1)},${(H-3-(x-lo)/sp*(H-6)).toFixed(1)}`).join(" ");
  return `<svg viewBox="0 0 ${W} ${H}" width="100%" height="${H}" preserveAspectRatio="none"><polyline points="${pts}" fill="none" stroke="${color}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/></svg>`;
}
/* ---------- one chart style for the whole app (Health tiles, history, and every AI's chart cards) ----------
   soft gradient areas, rounded bars, a quiet grid, the latest point called out. Colors are Apple's system colors. */
const VZC={red:"#ff375f",orange:"#ff9f0a",yellow:"#ffd60a",green:"#30d158",mint:"#63e6e2",teal:"#40c8e0",cyan:"#64d2ff",blue:"#0a84ff",indigo:"#5e5ce6",purple:"#bf5af2",pink:"#ff2d55",gray:"#8e8e93"};
const vzCol=c=>VZC[c]||(/^#[0-9a-f]{3,8}$/i.test(c||"")?c:VZC.blue);
let VZN=0;
function vzSmooth(P){if(P.length<3)return P.map((p,i)=>(i?"L":"M")+p[0].toFixed(1)+","+p[1].toFixed(1)).join("");
  let d=`M${P[0][0].toFixed(1)},${P[0][1].toFixed(1)}`;for(let i=0;i<P.length-1;i++){const p0=P[i-1]||P[i],p1=P[i],p2=P[i+1],p3=P[i+2]||p2,t=.18;
    d+=`C${(p1[0]+(p2[0]-p0[0])*t).toFixed(1)},${(p1[1]+(p2[1]-p0[1])*t).toFixed(1)} ${(p2[0]-(p3[0]-p1[0])*t).toFixed(1)},${(p2[1]-(p3[1]-p1[1])*t).toFixed(1)} ${p2[0].toFixed(1)},${p2[1].toFixed(1)}`;}return d;}
function vzNice(v){const a=Math.abs(v);return a>=1e4?(v/1e3).toFixed(a>=1e5?0:1)+"k":a>=100?Math.round(v).toLocaleString():a>=10?(Math.round(v*10)/10).toLocaleString():(Math.round(v*100)/100).toLocaleString();}
// mini: a tile's chart (no axes). kind "bar" | "line"; vals: numbers (null = no data)
function vzMini(vals,kind,col,{W=160,H=46,hiLast=true,minSpan=0}={}){
  const xs=vals.filter(v=>v!=null);if(!xs.length)return "";const id="vz"+(++VZN);
  let lo=kind==="bar"?0:Math.min(...xs),hi=Math.max(...xs);if(hi===lo){hi+=1;lo=kind==="bar"?0:lo-1;}
  if(minSpan&&kind!=="bar"){const m=xs.reduce((a,b)=>a+b,0)/xs.length,need=Math.abs(m)*minSpan;if(hi-lo<need){const c=(hi+lo)/2;lo=c-need/2;hi=c+need/2;}}   // small changes stay small
  const n=vals.length,Y=v=>H-3-(v-lo)/(hi-lo)*(H-8);
  if(kind==="bar"){const bw=W/n,g=Math.max(1.5,bw*.28);
    return `<svg class="vz-mini" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none"><defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${col}"/><stop offset="1" stop-color="${col}" stop-opacity=".55"/></linearGradient></defs>
      ${vals.map((v,i)=>v==null?"":`<rect x="${(i*bw+g/2).toFixed(1)}" y="${Y(v).toFixed(1)}" width="${(bw-g).toFixed(1)}" height="${Math.max(2,H-Y(v)).toFixed(1)}" rx="${Math.min(3,(bw-g)/2).toFixed(1)}" fill="${hiLast&&i===n-1?col:`url(#${id})`}" opacity="${hiLast&&i!==n-1?.42:1}"/>`).join("")}</svg>`;}
  const P=vals.map((v,i)=>v==null?null:[n<2?W/2:i/(n-1)*(W-6)+3,Y(v)]).filter(Boolean), d=vzSmooth(P), last=P[P.length-1];
  return `<svg class="vz-mini" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none"><defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${col}" stop-opacity=".28"/><stop offset="1" stop-color="${col}" stop-opacity="0"/></linearGradient></defs>
    <path d="${d}L${last[0].toFixed(1)},${H}L${P[0][0].toFixed(1)},${H}Z" fill="url(#${id})"/><path d="${d}" fill="none" stroke="${col}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/>
    <circle cx="${last[0].toFixed(1)}" cy="${last[1].toFixed(1)}" r="3.4" fill="${col}" stroke="var(--cell)" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>`;}
// full: a chart with a quiet grid and labels. pts [{label,value}], opts {kind,color,unit,range:[lo,hi],avg}
function vzChart(pts,o={}){
  pts=(pts||[]).filter(p=>p&&p.value!=null&&!isNaN(+p.value)).map(p=>({label:String(p.label??""),value:+p.value}));if(!pts.length)return "";
  const col=vzCol(o.color),kind=o.kind==="bar"?"bar":"line",W=340,H=190,L=8,R=42,T=16,B=24,id="vz"+(++VZN),n=pts.length;
  const v=pts.map(p=>p.value),band=Array.isArray(o.range)&&o.range.length===2?o.range.map(Number):null;
  let lo=kind==="bar"?Math.min(0,...v):Math.min(...v,...(band?band.filter(x=>!isNaN(x)):[])),hi=Math.max(...v,...(band?band.filter(x=>!isNaN(x)):[]));
  if(hi===lo){hi+=Math.abs(hi)*.1||1;}const pad=(hi-lo)*.12;hi+=pad;if(kind!=="bar")lo=Math.max(v.every(x=>x>=0)?0:-Infinity,lo-pad);
  const X=i=>L+(kind==="bar"?(i+.5)*(W-L-R)/n:(n<2?(W-L-R)/2:i/(n-1)*(W-L-R))),Y=y=>T+(1-(y-lo)/(hi-lo))*(H-T-B);
  const step=(()=>{const raw=(hi-lo)/3,p=Math.pow(10,Math.floor(Math.log10(raw||1))),m=raw/p;return (m<=1?1:m<=2?2:m<=2.5?2.5:m<=5?5:10)*p;})();
  lo=Math.floor(lo/step)*step;hi=Math.ceil(hi/step)*step;                       // round grid lines: 0, 5k, 10k
  const ticks=[];for(let t=lo;t<=hi+step/1e6;t+=step)ticks.push(t);const every=n<=12?1:Math.ceil(n/6);
  const grid=ticks.map(t=>`<line x1="${L}" x2="${W-R}" y1="${Y(t).toFixed(1)}" y2="${Y(t).toFixed(1)}" class="vz-g"/><text x="${W-R+6}" y="${(Y(t)+3.5).toFixed(1)}" class="vz-t">${vzNice(t)}</text>`).join("");
  const xl=pts.map((p,i)=>(n<=7||i%every===0||i===n-1)&&p.label?`<text x="${X(i).toFixed(1)}" y="${H-6}" class="vz-t vz-x">${esc(p.label.slice(0,8))}</text>`:"").join("");
  const bandEl=band&&band.every(x=>!isNaN(x))?`<rect x="${L}" y="${Y(Math.max(...band)).toFixed(1)}" width="${W-L-R}" height="${Math.abs(Y(band[0])-Y(band[1])).toFixed(1)}" fill="${col}" opacity=".08" rx="4"/>`:"";
  const avg=o.avg===false?"":(()=>{const a=v.reduce((x,y)=>x+y,0)/n;return `<line x1="${L}" x2="${W-R}" y1="${Y(a).toFixed(1)}" y2="${Y(a).toFixed(1)}" stroke="${col}" stroke-width="1" stroke-dasharray="3 4" opacity=".55"/>`;})();
  let marks;
  if(kind==="bar"){const bw=(W-L-R)/n,g=Math.max(2,bw*.3);
    marks=pts.map((p,i)=>{const y0=Y(Math.max(0,lo)),y=Y(p.value);return `<rect x="${(X(i)-(bw-g)/2).toFixed(1)}" y="${Math.min(y,y0).toFixed(1)}" width="${(bw-g).toFixed(1)}" height="${Math.max(2,Math.abs(y0-y)).toFixed(1)}" rx="${Math.min(5,(bw-g)/2).toFixed(1)}" fill="url(#${id})" opacity="${i===n-1?1:.75}"/>`;}).join("");}
  else{const P=pts.map((p,i)=>[X(i),Y(p.value)]),d=vzSmooth(P);
    marks=`<path d="${d}L${P[n-1][0].toFixed(1)},${H-B}L${P[0][0].toFixed(1)},${H-B}Z" fill="url(#${id})"/><path d="${d}" fill="none" stroke="${col}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>`+
      (n<=14?P.map((q,i)=>`<circle cx="${q[0].toFixed(1)}" cy="${q[1].toFixed(1)}" r="${i===n-1?4.2:2.6}" fill="${i===n-1?col:"var(--cell)"}" stroke="${col}" stroke-width="2"/>`).join(""):`<circle cx="${P[n-1][0].toFixed(1)}" cy="${P[n-1][1].toFixed(1)}" r="4.2" fill="${col}" stroke="var(--cell)" stroke-width="2"/>`);}
  const lp=[X(n-1),Y(pts[n-1].value)],tag=vzNice(pts[n-1].value)+(o.unit?" "+o.unit:""),tw=tag.length*6.4+14,tx=Math.min(Math.max(lp[0]-tw/2,L),W-R-tw),ty=Math.max(lp[1]-30,0);
  const bubble=kind==="bar"?"":`<g><rect x="${tx.toFixed(1)}" y="${ty.toFixed(1)}" width="${tw.toFixed(1)}" height="20" rx="10" fill="${col}"/><text x="${(tx+tw/2).toFixed(1)}" y="${(ty+14).toFixed(1)}" class="vz-b">${esc(tag)}</text></g>`;
  return `<svg class="vz-chart" viewBox="0 0 ${W} ${H}"><defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${col}" stop-opacity="${kind==="bar"?1:.26}"/><stop offset="1" stop-color="${col}" stop-opacity="${kind==="bar"?.6:0}"/></linearGradient></defs>
    ${bandEl}${grid}${avg}${marks}${bubble}${xl}</svg>`;}
// Activity rings, like the Watch: [{value,goal,color}]
function vzRings(R,size=132){const c=size/2,sw=size*.105;return `<svg class="vz-rings" viewBox="0 0 ${size} ${size}" width="${size}" height="${size}">${R.map((r,i)=>{const rad=c-sw/2-i*(sw+2.5),C=2*Math.PI*rad,f=Math.max(0,Math.min(r.goal?r.value/r.goal:0,1.999));
  return `<circle cx="${c}" cy="${c}" r="${rad.toFixed(1)}" fill="none" stroke="${r.color}" stroke-opacity=".18" stroke-width="${sw.toFixed(1)}"/>
   <circle cx="${c}" cy="${c}" r="${rad.toFixed(1)}" fill="none" stroke="${r.color}" stroke-width="${sw.toFixed(1)}" stroke-linecap="round" stroke-dasharray="${(C*Math.min(f,1)).toFixed(1)} ${C.toFixed(1)}" transform="rotate(-90 ${c} ${c})"/>`;}).join("")}</svg>`;}
// one date style everywhere in Health and Insurance: "Oct 17, 2026" (a bare "2026-10" shows as "Oct 2026")
function hDate(s){if(!s)return "";s=String(s);if(/^\d{4}$/.test(s))return s;const ym=/^\d{4}-\d{2}$/.test(s);const d=new Date((ym?s+"-15":s.slice(0,10))+"T12:00");
  return isNaN(d)?s:d.toLocaleDateString("en-US",ym?{month:"short",year:"numeric"}:{month:"short",day:"numeric",year:"numeric"});}
// Apple Health on the Overview: today's rings, then one section per area, each number as a tile with its trend
const HGROUPS=[["Activity","#ff9500",'<path d="M13 2 4.5 13.5H11l-1 8.5 8.5-11.5H12z"/>',["steps","distance","flights","energy","exercise","stand","walkspeed"]],
  ["Heart","#ff2d55",HEART_I,["resting","heart","walkhr","hrv","vo2","bp_sys","bp_dia"]],
  ["Sleep & mind","#30b0c7",'<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>',["sleep","mindful"]],
  ["Breathing","#32ade6",'<path d="M12 4v8M12 12c-2 0-3 1.5-3.5 4S6 21 4.5 20 3 13 6 9.5M12 12c2 0 3 1.5 3.5 4s2.5 5 4 4 1.5-7-1.5-10.5"/>',["oxygen","respiratory"]],
  ["Body","#af52de",'<circle cx="12" cy="4.5" r="2"/><path d="M5 8.5h14M12 8.5v6M12 14.5 9 21M12 14.5l3 6.5"/>',["weight","bodyfat","bmi","glucose"]]];
const HBETTER={steps:1,distance:1,flights:1,energy:1,exercise:1,stand:1,walkspeed:1,sleep:1,mindful:1,hrv:1,vo2:1,oxygen:1,resting:-1,walkhr:-1};
const HLEVEL={"Great":"#30d158","Good":"#0a84ff","Fair":"#ff9f0a","Needs attention":"#ff453a"};
function vzGauge(score,color,size=64,stroke=7){const r=size/2-stroke/2-1,c=size/2,C=2*Math.PI*r,arc=C*.75,f=Math.max(0,Math.min(1,(score||0)/100));
  return `<svg class="vz-gauge" viewBox="0 0 ${size} ${size}" width="${size}" height="${size}"><g transform="rotate(135 ${c} ${c})">
    <circle cx="${c}" cy="${c}" r="${r.toFixed(1)}" fill="none" stroke="${color}" stroke-opacity=".16" stroke-width="${stroke}" stroke-linecap="round" stroke-dasharray="${arc.toFixed(1)} ${C.toFixed(1)}"/>
    <circle cx="${c}" cy="${c}" r="${r.toFixed(1)}" fill="none" stroke="${color}" stroke-width="${stroke}" stroke-linecap="round" stroke-dasharray="${(arc*f).toFixed(1)} ${C.toFixed(1)}"/></g>
    <text x="${c}" y="${c+size*.11}" class="vz-gn" style="font-size:${size*.32}px">${score==null?"—":score}</text></svg>`;}
// The Overview, Apple Health style: Health Age, Highlights, then your areas as a list (tap one to see its numbers).
// Everything is "as of" the last whole day; today is still arriving.
const HAGE_I='<path d="M6 3h12M6 21h12M7 3c0 5 10 5 10 9s-10 4-10 9M17 3c0 5-10 5-10 9"/>';
function areaInfo(d){const M=d.metrics||{}, A=(d.scores||{}).areas||[], grp=["activity","heart","sleep","breathing","body"];
  return HGROUPS.map((g,i)=>({key:grp[i],label:g[0].replace(" & mind",""),color:g[1],icon:g[2],keys:g[3].filter(k=>M[k]),a:A.find(x=>x.key===grp[i])})).filter(x=>x.keys.length||x.a);}
function hgOf(k){return HGROUPS.find(g=>g[3].includes(k))||["",HCOL[k]||"#8e8e93",HEART_I];}
function aHead(icon,label,color,date){return `<span class="ac-h"><span class="ac-l" style="color:${color}">${I(icon)}${esc(label)}</span><span class="ac-d">${esc(date||"")}<svg viewBox="0 0 8 14"><path d="M1 1l6 6-6 6" stroke="currentColor" stroke-width="2" fill="none"/></svg></span></span>`;}
function aRing(score,col,icon,big){   // a score as a thin ring (Apple Fitness style); no score yet → just the glyph
  const r=big?19:15.5,sz=big?46:38,c=2*Math.PI*r,has=score!=null&&!isNaN(score);
  return `<span class="ar-ring${big?" big":""}" style="--c:${col}"><svg viewBox="0 0 ${sz} ${sz}"><circle cx="${sz/2}" cy="${sz/2}" r="${r}" class="rt"/>${has?`<circle cx="${sz/2}" cy="${sz/2}" r="${r}" class="rp" stroke-dasharray="${(c*Math.max(.02,Math.min(1,score/100))).toFixed(1)} ${c.toFixed(1)}" transform="rotate(-90 ${sz/2} ${sz/2})"/>`:""}</svg>${has?`<b>${score}</b>`:icon?`<i>${I(icon)}</i>`:""}</span>`;
}
function healthAreas(d){
  H_D=d;
  const sc=d.scores||{}, me=sc.me||{}, o=sc.overall, ha=sc.health_age, hl=(sc.highlights||[]).slice(0,2), areas=areaInfo(d);
  const ask=!me.age?`<button class="hme-ask" id="hMe2"><span>${I('<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>')}</span><b>Add your age</b>${CHEV}</button>`:"";
  const age=!ha||ha.hidden?"":ha.alert?`<div class="acard hage alert">${aHead(HAGE_I,"Health Age","#ff3b30","")}<span class="hl-t">Please talk to a doctor</span>${ha.alert.map(a=>`<small class="ha-al">${esc(a)}</small>`).join("")}</div>`
    :ha.paused?`<div class="acard hage">${aHead(HAGE_I,"Health Age","#34c759","")}<span class="ha-p">${esc(ha.paused)}</span></div>`
    :ha.need_data?`<div class="acard hage">${aHead(HAGE_I,"Health Age","#34c759","")}<span class="ha-p">Needs a few more days of data</span></div>`
    :(()=>{const pv=ha.previous;return `<button class="acard hage" id="hAge">${aHead(HAGE_I,"Health Age","#34c759",hDate(ha.asof))}
      <span class="ac-b"><span class="ac-v">${ha.health_age}<small>yrs</small></span><span class="ha-me">${pv&&pv.change?`<i class="${pv.change<0?"down":"up"}">${pv.change<0?"↓":"↑"}${Math.abs(pv.change)}</i>`:""}Your age ${ha.age}</span></span></button>`;})();
  const hcard=h=>{const g=hgOf(h.key), col=HCOL[h.key]||g[1], mx=Math.max(h.now,h.before)||1, f=v=>h.key==="sleep"?`${Math.floor(v)}h ${Math.round((v%1)*60)}m`:vzNice(v);
    return `<button class="acard hl" data-hm="${h.key}">${aHead(g[2],h.label,col,"Lately")}<span class="hl-t">${esc(h.text)}</span>
      <span class="hl-r"><span class="hl-v"><em>Last 3 months</em><b>${f(h.now)}</b><small>${esc(h.unit||"")}</small></span><span class="hl-bar"><i style="width:${(h.now/mx*100).toFixed(1)}%;background:${col}"></i></span></span>
      <span class="hl-r"><span class="hl-v"><em>${esc(h.before_label||"Your usual")}</em><b class="dim">${f(h.before)}</b><small>${esc(h.unit||"")}</small></span><span class="hl-bar"><i style="width:${(h.before/mx*100).toFixed(1)}%"></i></span></span></button>`;};
  const arrow=dir=>dir==="up"?`<span class="ar-tr up">${I('<path d="M7 17 17 7M9 7h8v8"/>')}</span>`:dir==="down"?`<span class="ar-tr down">${I('<path d="M7 7l10 10M17 9v8H9"/>')}</span>`:`<span class="ar-tr">${I('<path d="M5 12h14M13 6l6 6-6 6"/>')}</span>`;
  const row=x=>{const a=x.a, ys=a?.years||[];
    return `<button class="arow" data-area="${x.key}">${aRing(a?.score,a?HLEVEL[a.status]:x.color,x.icon)}<span class="ar-t"><b>${esc(x.label)}</b></span>
      ${ys.length>=2?`<span class="ar-sp" title="${esc(a.years_of)} ${esc(ys[0].label)}–${esc(ys[ys.length-1].label)}">${vzMini(ys.map(y=>y.value),"line",x.color,{W:72,H:24,minSpan:.3})}</span>`:""}
      ${a?arrow(a.dir):""}${CHEV}</button>`;};
  const overall=o?`<div class="arow ov">${aRing(o.score,HLEVEL[o.status],"",true)}<span class="ar-t"><b>Overall</b><small style="color:${HLEVEL[o.status]};font-weight:600">${esc(o.status||"")}</small></span></div>`:"";
  return `${ask}${age}
    ${hl.length?`<div class="ahs"><h2>Highlights</h2></div><div class="ahl">${hl.map(hcard).join("")}</div>`:""}
    <div class="ahs"><h2>Your Health</h2><span>${o?esc(hDate(o.asof)):""}<button class="ahs-i" id="hHow" aria-label="How scores work">${I('<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>')}</button></span></div>
    <div class="alist">${overall}${areas.map(row).join("")}</div>`;
}
let H_D=null;
const PILL_I='<path d="M10.5 20.5 3.5 13.5a5 5 0 0 1 7-7l7 7a5 5 0 0 1-7 7z"/><path d="m8.5 8.5 7 7"/>';
// Medicines you take (or treatments you're doing): yours to add and edit; Yolkee also keeps it in step with your records

/* ---------- treatments, vaccines: yours to add and edit ---------- */
const SURG_I='<path d="M4 20 14 10"/><path d="m14 10 3-3a2.1 2.1 0 0 1 3 3l-3 3"/><path d="M9 15l-2-2"/>', VAX_I='<path d="m18 2 4 4"/><path d="m17 7 3-3"/><path d="M19 9 8.7 19.3a2.4 2.4 0 0 1-3.4 0l-.6-.6a2.4 2.4 0 0 1 0-3.4L15 5"/><path d="m9 11 4 4"/><path d="m5 19-3 3"/>';
const VAX_COMMON=["Flu","COVID-19","Tdap","Shingles","HPV","Hepatitis B","Hepatitis A","Pneumococcal","RSV","MMR","Meningococcal"];
function procSection(L){
  return `<div class="ahs"><h2>Treatments</h2></div><div class="alist">${L.map((x,i)=>`<button class="arow med" data-dold="procedures|${i}"><span class="ar-t"><b>${esc(x.name)}</b>${x.date||x.result?`<small>${esc([x.date?hDate(x.date):"",x.result].filter(Boolean).join(" · "))}</small>`:""}</span>${CHEV}</button>`).join("")}
    <button class="arow" data-dadd="procedures"><span class="ar-t"><b style="color:var(--tint)">Add Treatment</b></span></button></div>`;
}
function vaccinesTab(L){   // one row per vaccine: latest dose, how many doses; tap for every date
  const today=ymd(new Date()), soon=ymd(new Date(Date.now()+60*864e5));
  const G={};L.forEach((x,i)=>{(G[x.name]=G[x.name]||[]).push({...x,i});});
  const groups=Object.entries(G).map(([n,ds])=>({n,ds:ds.sort((a,b)=>(b.date||"").localeCompare(a.date||"")),nx:ds.map(d=>d.next_due).filter(Boolean).sort()[0]||""}))
    .sort((a,b)=>(b.ds[0].date||"").localeCompare(a.ds[0].date||""));
  VXG=groups;
  const rows=groups.map((g,k)=>`<button class="arow" data-vxg="${k}"><span class="ar-t"><b>${esc(g.n)}</b><small>${g.ds[0].date?"Last "+esc(hDate(g.ds[0].date)):""}${g.ds.length>1?` · ${g.ds.length} doses`:""}</small></span>
      ${g.nx?`<span class="hx-due ${g.nx<today?"over":g.nx<=soon?"soon":""}">${g.nx<today?"Overdue":"Next "+esc(hDate(g.nx))}</span>`:""}${CHEV}</button>`).join("");
  return `<div class="ahs"><h2>Vaccines</h2></div>
    <div class="alist">${rows||`<div class="arow" style="cursor:default"><span class="ar-t"><small style="font-size:15px">No vaccines yet</small></span></div>`}
    <button class="arow" data-dadd="immunizations"><span class="ar-t"><b style="color:var(--tint)">Add Vaccine</b></span></button></div>`;
}
let VXG=[];
function vaxGroupSheet(g){if(!g)return;
  sheet({title:"",left:"Done",onOpen:(el,close)=>{el.classList.add("pg-sheet");
      el.querySelectorAll("[data-vxd]").forEach(b=>b.onclick=()=>{close();setTimeout(()=>datedSheet("immunizations",g.ds[+b.dataset.vxd]),300);});
      el.querySelector("#vxAsk").onclick=()=>{close();healthAllowed(()=>askChat(`My ${g.n} vaccine doses: ${g.ds.map(d=>d.date).join(", ")}. What does it protect against, am I up to date, and when should I get the next one?`));};
      el.querySelector("#vxAdd").onclick=()=>{close();setTimeout(()=>datedSheet("immunizations",null,g.n),300);};},
    body:`<div class="pg"><div class="pg-top"><h1 class="pg-title" style="margin:0">${esc(g.n)}</h1></div>
      <div class="alist" style="margin:16px 0 0">${g.ds.map((d,k)=>`<button class="arow" data-vxd="${k}"><span class="ar-t"><b>${d.date?esc(hDate(d.date)):"Date unknown"}</b>${d.manual?`<small>Added by you</small>`:`<small>From your records</small>`}</span>${CHEV}</button>`).join("")}
        <button class="arow" id="vxAdd"><span class="ar-t"><b style="color:var(--tint)">Add a Dose</b></span></button></div>
      <button class="hs-go" id="vxAsk" style="margin-top:22px">Ask ${esc(name())}</button></div>`});
}
function datedSheet(kind,old,preset){
  const vax=kind==="immunizations", o=old||(preset?{name:preset}:{});
  sheet({title:old?(vax?"Vaccine":"Treatment"):(vax?"Add Vaccine":"Add Treatment"),left:"Cancel",right:old?"Save":"Add",
    body:`<div class="me-box">
      <div class="me-sec">Name</div><input class="me-in" id="dtN" placeholder="${vax?"e.g. Flu, Tdap, Shingles":"e.g. Physical therapy, acupuncture, a procedure"}" value="${esc(o.name||"")}" autocomplete="off">
      ${vax&&!old?`<div class="md-often" style="margin-top:10px">${VAX_COMMON.map(v=>`<button data-vx="${v}">${v}</button>`).join("")}</div>`:""}
      <div class="me-sec">Date</div><input class="me-in" id="dtD" type="date" value="${esc(old?o.date||"":new Date().toLocaleDateString("en-CA"))}">
      ${vax?`<div class="me-sec">Next dose due</div><input class="me-in" id="dtX" type="date" value="${esc(o.next_due||"")}">`
           :`<div class="me-sec">Note</div><input class="me-in" id="dtR" placeholder="e.g. Left knee, 6 weeks" value="${esc(o.result||"")}" autocomplete="off">`}</div>
      ${old?`<button class="hs-go" id="dtAsk" style="margin-top:22px">Ask ${esc(name())}</button><button class="rm-go" id="dtDel">Delete</button>`:""}`,
    onOpen:(el,close)=>{el.querySelectorAll("[data-vx]").forEach(b=>b.onclick=()=>{el.querySelector("#dtN").value=b.dataset.vx;el.querySelectorAll("[data-vx]").forEach(x=>x.classList.toggle("on",x===b));});
      const dl=el.querySelector("#dtDel");if(dl)dl.onclick=()=>askRemove(vax?"vaccine":"treatment",`${o.name}~${o.date||""}`,o.name,()=>{close();loadHealth();});
      const ak=el.querySelector("#dtAsk");if(ak)ak.onclick=()=>{close();healthAllowed(()=>askChat(vax?`About my ${o.name} vaccine${o.date?" ("+o.date+")":""}: what it protects against, and when I should get the next one.`:`About my ${o.name}${o.date?" ("+o.date+")":""}: what to keep an eye on now, and anything it means for my check-ups.`));};},
    onRight:async el=>{const n=el.querySelector("#dtN").value.trim();if(!n){toast("Add a name");return false;}
      const add={name:n,date:el.querySelector("#dtD").value,next_due:el.querySelector("#dtX")?.value||"",result:el.querySelector("#dtR")?.value.trim()||""};
      try{await post("/api/health/dated",{kind,add,remove:old?{name:o.name,date:o.date}:null});loadHealth();}catch(e){toast(e.message);return false;}}});
}

/* ---------- mental health check-ins: PHQ-9 (mood) and GAD-7 (anxiety), the questionnaires doctors use ---------- */
const MH_COL={"Minimal":"#34c759","Mild":"#e8a400","Moderate":"#ff9500","Moderately severe":"#ff6b35","Severe":"#ff3b30"};
function mentalSection(M){
  if(!M||!M.forms)return "";
  return `<div class="ahs"><h2>Mental Health</h2></div><div class="alist">${M.forms.map(f=>{const L=f.latest;
    return `<button class="arow" data-mh="${f.key}">${aRing(L?Math.round(L.score/f.max*100):null,L?MH_COL[L.level]:"#5e5ce6",f.key==="phq9"?'<path d="M12 21s-7-4.5-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 11c0 5.5-7 10-7 10z"/>':'<path d="M3 12h3l3-7 4 14 3-7h5"/>')}
      <span class="ar-t"><b>${esc(f.name)}</b><small>${L?`${esc(L.level)} · ${esc(hDate(L.day))}`:`${esc(f.test)} · ${f.minutes} min`}</small></span>
      ${L?`<span class="mh-sc" style="color:${MH_COL[L.level]}">${L.score}<small>/${f.max}</small></span>`:`<span class="mh-go">Start</span>`}${CHEV}</button>`;}).join("")}</div>`;
}
function mentalSheet(key){
  const M=HR.mental, f=M?.forms.find(x=>x.key===key); if(!f)return;
  if(!f.history.length)return mentalQuiz(f);
  const L=f.latest, H=f.history;
  sheet({title:"",left:"Done",onOpen:(el,close)=>{el.classList.add("pg-sheet");
      el.querySelector("#mhGo").onclick=()=>{close();setTimeout(()=>mentalQuiz(f),300);};
      el.querySelectorAll("[data-mhdel]").forEach(b=>b.onclick=()=>actionSheet({title:"Delete this check-in?",actions:[{label:"Delete",style:"destructive",fn:async()=>{try{HR.mental=await post("/api/health/mental/remove",{id:b.dataset.mhdel});close();loadHealth();}catch(e){toast(e.message);}}},{label:"Cancel",style:"cancel"}]}));},
    body:`<div class="pg"><div class="pg-top"><h1 class="pg-title" style="margin:0">${esc(f.name)}</h1><small class="mh-test">${esc(f.test)} check-in</small></div>
      <div class="mh-big"><b style="color:${MH_COL[L.level]}">${L.score}<small>/${f.max}</small></b><span><em style="color:${MH_COL[L.level]}">${esc(L.level)}</em><small>${esc(hDate(L.day))}</small></span></div>
      <p class="mh-note">${esc(f.note)}</p>
      ${H.length>=2?`<div class="yr-card">${vzChart(H.slice(-12).map(h=>({label:new Date(h.day+"T12:00").toLocaleDateString("en-US",{month:"short",day:"numeric"}),value:h.score})),{kind:"bar",color:"#5e5ce6",avg:false,unit:""})}</div>`:""}
      <div class="mh-scale">${f.bands.map(([top,l],i)=>`<span style="--c:${MH_COL[l]}" class="${l===L.level?"on":""}"><i></i>${esc(l)}<small>${i?f.bands[i-1][0]+1:0}–${top}</small></span>`).join("")}</div>
      <div class="ahs" style="margin:22px 0 8px"><h2 style="font-size:20px">History</h2></div>
      <div class="alist" style="margin:0">${H.slice().reverse().map(h=>`<div class="arow" style="cursor:default"><span class="ar-t"><b>${esc(hDate(h.day))}</b><small style="color:${MH_COL[h.level]}">${esc(h.level)}</small></span><span class="mh-sc">${h.score}</span><button class="mh-x" data-mhdel="${h.id}" aria-label="Delete">${I('<path d="M6 6l12 12M18 6 6 18"/>')}</button></div>`).join("")}</div>
      <button class="hs-go" id="mhGo" style="margin-top:22px">Take the Check-in</button>
      <p class="foot" style="padding:0;margin-top:12px">A screening, not a diagnosis.</p></div>`});
}
function mentalQuiz(f){
  const opts=HR.mental.options, ans=[]; let i=0;
  sheet({title:f.name,left:"Cancel",body:`<div class="mq" id="mq"></div>`,onOpen:(el,close)=>{const box=el.querySelector("#mq");
    const step=()=>{box.innerHTML=`<div class="mq-bar"><i style="width:${(i/f.items.length*100).toFixed(1)}%"></i></div>
        <div class="mq-n">${i+1} of ${f.items.length}</div><div class="mq-stem">${esc(HR.mental.stem)}…</div>
        <div class="mq-q">${esc(f.items[i])}</div>
        <div class="mq-o">${opts.map((o,v)=>`<button data-v="${v}" class="${ans[i]===v?"on":""}">${esc(o)}</button>`).join("")}</div>
        ${i?`<button class="mq-back" id="mqB">Back</button>`:""}`;
      box.querySelectorAll("[data-v]").forEach(b=>b.onclick=async()=>{ans[i]=+b.dataset.v;b.classList.add("on");
        if(i<f.items.length-1){i++;setTimeout(step,160);return;}
        try{const r=await post("/api/health/mental",{kind:f.key,answers:ans});HR.mental={forms:r.forms,options:r.options,stem:r.stem};done(r);}catch(e){toast(e.message);}});
      const bk=box.querySelector("#mqB");if(bk)bk.onclick=()=>{i--;step();};};
    const done=r=>{el.querySelector(".sheet-nav .l").textContent="Done";
      box.innerHTML=`<div class="mq-res">${aRing(Math.round(r.score/r.max*100),MH_COL[r.level],"",true)}
        <div class="mh-big" style="justify-content:center"><b style="color:${MH_COL[r.level]}">${r.score}<small>/${r.max}</small></b></div>
        <div class="mq-lvl" style="color:${MH_COL[r.level]}">${esc(r.level)}</div><p class="mh-note" style="text-align:center">${esc(r.note)}</p>
        ${r.safety?`<div class="mq-safe"><b>You don't have to carry this alone.</b><span>You said you've had thoughts of being better off dead or of hurting yourself. You can call or text 988 (Suicide & Crisis Lifeline, US) any time, day or night. If you might act on these thoughts, call 911 or go to the nearest emergency room.</span>
          <div><a class="hs-go" href="tel:988">Call 988</a><a class="hs-go alt" href="sms:988">Text 988</a></div></div>`:""}
        <p class="foot" style="padding:0;margin-top:14px;text-align:center">A screening, not a diagnosis.</p></div>`;
      loadHealth();};
    step();}});
}
function medsSection(meds){
  const row=m=>{const [nm,...r0]=m.split(" · "), rest=r0.map(p=>/^\d{4}-\d{2}-\d{2}$/.test(p)?"Since "+hDate(p):p);return `<button class="arow med" data-med="${esc(m)}"><span class="ar-i" style="background:#5ac8fa">${I(PILL_I)}</span><span class="ar-t"><b>${esc(nm)}</b>${rest.length?`<small>${esc(rest.join(" · "))}</small>`:""}</span>${CHEV}</button>`;};
  return `<div class="ahs"><h2>Medications</h2></div><div class="alist">${meds.map(m=>{const nm=m.split(" · ")[0];return edRow(`med|${esc(nm)}|${esc(nm)}`,row(m));}).join("")}
    <button class="arow" id="medAdd"><span class="ar-t"><b style="color:var(--tint)">Add Medication</b></span></button></div>`;
}
function medSheet(old){
  const parts=(old||"").split(" · "), name0=parts[0]||"", date0=parts.find(p=>/^\d{4}-\d{2}-\d{2}$/.test(p))||(old?"":new Date().toLocaleDateString("en-CA")), dose0=parts.find(p=>/\d/.test(p)&&!/^\d{4}-\d{2}-\d{2}$/.test(p)&&!/day|week|month|need/i.test(p))||"", often0=parts.find(p=>/day|week|month|need|night|morning/i.test(p))||"";
  const OFTEN=["Once a day","Twice a day","Three times a day","At night","Once a week","As needed"];
  sheet({title:old?"Medication":"Add Medication",left:"Cancel",right:old?"Save":"Add",body:`<div class="me-box">
      <div class="me-sec">Name</div><input class="me-in" id="mdN" placeholder="e.g. Metformin, Vitamin D" value="${esc(name0)}" autocomplete="off">
      <div class="me-sec">Dose</div><input class="me-in" id="mdD" placeholder="e.g. 500 mg" value="${esc(dose0)}" autocomplete="off">
      <div class="me-sec">How often</div><div class="md-often">${OFTEN.map(o=>`<button data-of="${o}" class="${o.toLowerCase()===often0.toLowerCase()?"on":""}">${o}</button>`).join("")}</div>
      <div class="me-sec">Started</div><input class="me-in" id="mdS" type="date" value="${esc(date0)}"></div>
      ${old?`<button class="hs-go" id="mdAsk" style="margin-top:22px">Ask ${esc(name())}</button><button class="rm-go" id="mdDel">Delete Medication</button>`:""}`,
    onOpen:(el,close)=>{el.querySelectorAll("[data-of]").forEach(b=>b.onclick=()=>el.querySelectorAll("[data-of]").forEach(x=>x.classList.toggle("on",x===b&&!b.classList.contains("on"))));
      setTimeout(()=>{if(!old)el.querySelector("#mdN").focus();},120);
      const dl=el.querySelector("#mdDel");if(dl)dl.onclick=()=>askRemove("med",name0,name0,()=>{close();loadHealth();});
      const ak=el.querySelector("#mdAsk");if(ak)ak.onclick=()=>{close();healthAllowed(()=>askChat(`Tell me about ${old}: what it's for, how to take it, side effects to watch for, and anything it doesn't mix well with among my other medicines.`));};},
    onRight:async el=>{const n=el.querySelector("#mdN").value.trim();if(!n){toast("Add a name");return false;}
      const line=[n,el.querySelector("#mdD").value.trim(),el.querySelector("[data-of].on")?.dataset.of||"",el.querySelector("#mdS").value].filter(Boolean).join(" · ");
      try{await post("/api/health/medications",old?{replace:name0,add:line}:{add:line});memDrop("/api/health");loadHealth();}catch(e){toast(e.message);return false;}}});
}
function aCard(k,M){const m=M[k], g=hgOf(k), col=HCOL[k]||g[1], ser=m.series||[], sum=["steps","distance","flights","energy","exercise","stand","sleep","mindful"].includes(k);
  const raw=ser.map(x=>x.value), roll=raw.map((_,i)=>{const w=raw.slice(Math.max(0,i-4),i+1);return w.reduce((a,b)=>a+b,0)/w.length;});
  const v=hval(k,m), num=k==="sleep"?v:v.replace(/\s*[A-Za-z%/°·₂]+.*$/,""), unit=v.slice(num.length).trim();
  const shown=ser.slice(sum?-14:-30), md=s=>new Date(s+"T12:00").toLocaleDateString("en-US",{month:"short",day:"numeric"});
  return `<button class="acard" data-hm="${k}">${aHead(g[2],m.label,col,hDate(m.latest_day))}<span class="ac-b"><span class="ac-v">${esc(num)}${unit?`<small>${esc(unit)}</small>`:""}</span>
    <span class="ac-c">${vzMini(sum?raw.slice(-14):roll.slice(-30),sum?"bar":"line",col,{W:130,H:44})}${shown.length?`<small class="ac-rg">${md(shown[0].day)} – ${md(shown[shown.length-1].day)}</small>`:""}</span></span></button>`;}
function areaSheet(key){
  const d=H_D; if(!d)return; const x=areaInfo(d).find(a=>a.key===key); if(!x)return; const a=x.a, M=d.metrics||{};
  sheet({title:"",left:"Done",share:a?el=>shareReport({eyebrow:x.label,svg:el.querySelector(".yr-card svg"),color:/^#[0-9a-f]{6}$/i.test(x.color)?x.color:"#ff7a45",
      headline:[`${x.label}: ${a.status}.`,a.dir==="up"?"Better than usual lately.":a.dir==="down"?"Below your usual lately.":"Close to your usual."],
      hero:{value:String(a.score),unit:"/ 100",caption:a.years?.length>=2?`${a.years_of} by year · ${a.years[0].label}–${a.years[a.years.length-1].label}`:""},
      stats:(a.metrics||[]).slice(0,3).map(m=>[m.label,String(m.score)]),advice:areaAdvice(x)}):null,
    onOpen:(el,close)=>{el.classList.add("pg-sheet");
      el.querySelectorAll("[data-hm]").forEach(b=>b.onclick=()=>{close();setTimeout(()=>metricSheet(b.dataset.hm),320);});
      const q=el.querySelector("#arAsk");if(q)q.onclick=()=>{close();healthAllowed(()=>askChat(`Look at my ${x.label.toLowerCase()} numbers from Apple Health (score ${a?a.score:"?"}, ${a?a.reason:""}). Explain simply what's going on and give me 2 small things to try.`));};},
    body:`<div class="pg"><div class="ar-top"><h1 class="pg-title" style="color:${x.color}">${esc(x.label)}</h1></div>
      ${a?`<div class="ar-sum">${vzGauge(a.score,HLEVEL[a.status],76,7)}<span><b style="color:${HLEVEL[a.status]}">${esc(a.status)}</b><small>${a.dir==="up"?"Better than your usual lately":a.dir==="down"?"Below your usual lately":"Close to your usual"}</small></span>
</div>
      ${a.years?.length>=2?`<div class="yr-card"><div class="yr-h"><b>${esc(a.years_of)} by year</b><small>${esc(a.years[0].label)} – ${esc(a.years[a.years.length-1].label)} · ${(k=>k==="sleep"?"hours a night, on average":["steps","distance","flights","energy","exercise"].includes(k)?"average per day":"yearly average")((a.metrics||[]).find(m=>m.label===a.years_of)?.key)}</small></div>
        ${vzChart(a.years.map(y=>({label:y.label,value:y.value})),{kind:"bar",color:x.color,avg:false,unit:""})}</div>`:""}
      <div class="hp-rows" style="margin:0 0 22px">${(a.metrics||[]).map(m=>`<button class="hp-row" data-hm="${m.key}"><span class="hp-n">${esc(m.label)}${m.score<70&&m.note?`<small>${esc(m.note)}</small>`:""}</span>
        <span class="hp-bar"><i style="width:${m.score}%;background:${HLEVEL[m.score>=85?"Great":m.score>=70?"Good":m.score>=55?"Fair":"Needs attention"]}"></i></span><span class="hp-s">${m.score}</span></button>`).join("")}</div>`:""}
      <div class="ac-list">${x.keys.map(k=>aCard(k,M)).join("")}</div>
      ${a?`<button class="hs-go" id="arAsk" style="margin-top:22px">Ask ${esc(name())}</button>`:""}</div>`});
}
function healthAgeSheet(){
  const ha=H_D?.scores?.health_age; if(!ha||!ha.factors)return;
  const good=ha.factors.filter(f=>f.status==="good"), work=ha.factors.filter(f=>f.status==="work"||f.status==="ok"), skip=ha.factors.filter(f=>f.status==="skip"), pv=ha.previous;
  const yrs=f=>f.years?`<b class="${f.years>0?"up":"down"}">${f.years>0?"+":"−"}${Math.abs(f.years)} y</b>`:"";
  const sec=(t,L,tips)=>L.length?`<div class="me-sec" style="margin:18px 0 8px">${t}</div><div class="hf">${L.map(f=>`<div class="hf-r2"><span class="hf-n">${esc(f.label)}<small>${esc(f.detail)}</small>${tips&&f.tip?`<span class="hf-tip">${esc(f.tip)}</span>`:""}${f.why?`<span class="hf-why">${esc(f.why)}</span>`:""}</span>${yrs(f)}</div>`).join("")}</div>`:"";
  sheet({title:"",left:"Done",onOpen:(el,close)=>{el.classList.add("pg-sheet");
      el.querySelector("#haAsk").onclick=()=>{close();healthAllowed(()=>askChat(`My Health Age is about ${ha.health_age} (range ${ha.low}-${ha.high}; I'm ${ha.age}). ${ha.factors.filter(f=>f.counted).map(f=>`${f.label}: ${f.detail} (${f.years>0?"+":""}${f.years} y)`).join("; ")}. Be encouraging: tell me what I'm doing well, then make me a simple 4-week plan for the one or two changes that help most.`));};},
    body:`<div class="pg"><div class="ar-top"><span class="ar-i big" style="background:#30b07a">${I(HAGE_I)}</span><h1 class="pg-title">Health Age</h1></div>
      <div class="hage-big"><b>${ha.health_age}</b><span>range ${ha.low}–${ha.high}<br>your age ${ha.age}</span></div>
      ${pv?`<div class="ha-since ${pv.change<0?"down":pv.change>0?"up":""}">${pv.change<0?`${Math.abs(pv.change)} year${Math.abs(pv.change)===1?"":"s"} younger than in ${esc(new Date(pv.month+"-15").toLocaleDateString("en-US",{month:"long"}))}. Nice work.`:pv.change>0?`Up ${pv.change} since ${esc(new Date(pv.month+"-15").toLocaleDateString("en-US",{month:"long"}))}. Small steps add up.`:`Same as ${esc(new Date(pv.month+"-15").toLocaleDateString("en-US",{month:"long"}))}.`}</div>`:`<div class="ha-since">Updates monthly</div>`}
      ${sec("Doing well",good,true)}${sec("Room to improve",work,true)}${sec("Not counted",skip,false)}
      <p class="foot" style="padding:0;margin-top:14px">An estimate, not a medical test.</p>
      <button class="hs-go" id="haAsk" style="margin-top:18px">Make a Plan with ${esc(name())}</button></div>`});
}
function hTile(k,M,gc,gi){const m=M[k],col=HCOL[k]||gc,ser=m.series||[],sum=["steps","distance","flights","energy","exercise","stand","sleep","mindful"].includes(k);
    const raw=ser.map(x=>x.value), roll=raw.map((_,i)=>{const w=raw.slice(Math.max(0,i-4),i+1);return w.reduce((a,b)=>a+b,0)/w.length;});
    const vals=sum?raw.slice(-14):roll.slice(-30);
    const base=m.avg30, ch=base?((m.latest-base)/Math.abs(base))*100:0, dir=Math.abs(ch)<3?0:Math.sign(ch), good=HBETTER[k]?dir*HBETTER[k]:0;
    const v=hval(k,m), num=k==="sleep"?v:v.replace(/\s*[A-Za-z%/°·₂]+.*$/,""), unit=v.slice(num.length).trim();
    return `<button class="htile v2 tap" data-hm="${k}"><span class="ht-h" style="color:${col}">${esc(m.label)}</span>
      <span class="ht-v">${esc(num)}${unit?`<small>${esc(unit)}</small>`:""}</span>
      <span class="ht-d"><b class="${good>0?"good":good<0?"bad":""}">${dir?(dir>0?"↑ ":"↓ ")+Math.abs(Math.round(ch))+"%":"Steady"}</b><span>· ${esc(hDate(m.latest_day))}</span></span>
      ${vzMini(vals,sum?"bar":"line",col)}</button>`;}
function meSheet(){   // birthday as Month · Day · Year pickers (clean everywhere), sex, height in cm or feet/inches
  api("/api/health/me").then(me=>{
    const [by,bm,bd]=(me.born||"").split("-").map(Number), yNow=new Date().getFullYear();
    const opt=(vals,sel,lab)=>`<option value="">${lab}</option>`+vals.map(([v,t])=>`<option value="${v}" ${+v===sel?"selected":""}>${t}</option>`).join("");
    const months=[...Array(12)].map((_,i)=>[i+1,new Date(2000,i,1).toLocaleDateString("en-US",{month:"long"})]);
    const h=me.height_cm?(Math.round(me.height_cm)+" cm"):"";
    sheet({title:"About You",left:"Cancel",right:"Save",body:`<div class="section" style="margin-top:14px"><div class="list">
        <label class="cal-f"><span>Birthday</span><input id="meB" autocomplete="off" placeholder="March 14, 1990" value="${by&&bm&&bd?esc(`${bdayLabel(String(bm).padStart(2,"0")+"-"+String(bd).padStart(2,"0"))}, ${by}`):""}" style="width:170px"></label>
        <label class="cal-f"><span>Height</span><input id="meH" inputmode="decimal" autocomplete="off" placeholder="170 cm" value="${esc(h)}" style="width:170px"></label></div>
        <small class="me-hint" id="meBh" style="padding:6px 20px 0"></small>
        <div class="list" style="margin-top:12px;padding:6px"><div class="seg" style="margin:0">${["Female","Male","Other"].map(x=>`<button data-sex="${x}" class="${me.sex===x?"on":""}">${x}</button>`).join("")}</div></div>
        <p class="foot">Used for your scores. Stays on your Mac.</p></div>`,
      onOpen:el=>{el.querySelectorAll("[data-sex]").forEach(b=>b.onclick=()=>el.querySelectorAll("[data-sex]").forEach(x=>x.classList.toggle("on",x===b)));
        const bi=el.querySelector("#meB"),bh=el.querySelector("#meBh");const show=()=>{const v=bornParse(bi.value);bh.textContent=v?"":bi.value.trim()?"Try March 14, 1990 (clear it to remove)":"";};bi.oninput=show;},
      onRight:async el=>{const born=bornParse(el.querySelector("#meB").value);   // empty: no birthday
        if(born===null){toast("Try something like March 14, 1990");return false;}
        let hv=el.querySelector("#meH").value.trim(), cm="";const ft=hv.match(/(\d)\s*(?:'|ft|feet)\s*(\d{1,2})?/i);
        if(ft)cm=Math.round((+ft[1]*12+(+ft[2]||0))*2.54);else if(/\d/.test(hv)){const n=parseFloat(hv);cm=/in/.test(hv)?Math.round(n*2.54):n;}
        const ctx=me.context||[];   // still set from your medications and records; no checkboxes to fill in
        try{await post("/api/health/me",{born,sex:el.querySelector("[data-sex].on")?.dataset.sex||"",height_cm:cm,context:ctx,});memDrop("/api/health");loadHealth();}catch(e){toast(e.message);return false;}}});
  }).catch(e=>toast(e.message));}
function healthTiles(M){
  const day=ymd(new Date()), today=k=>M[k]&&M[k].latest_day>=ymd(new Date(Date.now()-864e5))?M[k].latest:0;
  const goal=k=>{const s=(M[k]?.series||[]).map(x=>x.value);return s.length?s.reduce((a,b)=>a+b,0)/s.length:0;};
  const ringsOn=M.energy||M.exercise||M.steps;
  const rings=ringsOn?`<div class="hring">${vzRings([{value:today("energy"),goal:Math.max(200,Math.round(goal("energy")/10)*10),color:"#ff375f"},{value:today("exercise"),goal:30,color:"#a6ff00"},{value:today("steps"),goal:10000,color:"#00d7ff"}])}
    <div class="hring-l"><div class="hring-t">${M.energy?.latest_day===day||M.steps?.latest_day===day?"Today":esc(hDate(M.steps?.latest_day||M.energy?.latest_day))}</div>
      ${M.energy?`<div><small style="color:#ff375f">Move</small><b>${Math.round(today("energy")).toLocaleString()}<span> / ${Math.max(200,Math.round(goal("energy")/10)*10).toLocaleString()} kcal</span></b></div>`:""}
      ${M.exercise?`<div><small style="color:#7fd400">Exercise</small><b>${Math.round(today("exercise"))}<span> / 30 min</span></b></div>`:""}
      ${M.steps?`<div><small style="color:#00b7e0">Steps</small><b>${Math.round(today("steps")).toLocaleString()}<span> / 10,000</span></b></div>`:""}</div></div>`:"";
  const tile=(k,gc,gi)=>{const m=M[k],col=HCOL[k]||gc,ser=m.series||[],sum=["steps","distance","flights","energy","exercise","stand","sleep","mindful"].includes(k);
    const raw=ser.map(x=>x.value), roll=raw.map((_,i)=>{const w=raw.slice(Math.max(0,i-4),i+1);return w.reduce((a,b)=>a+b,0)/w.length;});
    const vals=sum?raw.slice(-14):roll.slice(-30);      // totals: the last two weeks as bars; levels: the 5-day trend
    const base=m.avg30, ch=base?((m.latest-base)/Math.abs(base))*100:0, dir=Math.abs(ch)<3?0:Math.sign(ch), good=HBETTER[k]?dir*HBETTER[k]:0;
    const v=hval(k,m), num=k==="sleep"?v:v.replace(/\s*[A-Za-z%/°·₂]+.*$/,""), unit=v.slice(num.length).trim();
    return `<button class="htile v2 tap" data-hm="${k}"><span class="ht-h" style="color:${col}">${I(gi)}${esc(m.label)}</span>
      <span class="ht-v">${esc(num)}${unit?`<small>${esc(unit)}</small>`:""}</span>
      <span class="ht-d"><b class="${good>0?"good":good<0?"bad":""}">${dir?(dir>0?"↑ ":"↓ ")+Math.abs(Math.round(ch))+"%":"Steady"}</b><span>· ${esc(hDate(m.latest_day))}</span></span>
      ${vzMini(vals,sum?"bar":"line",col)}</button>`;};
  return rings+HGROUPS.map(([g,gc,gi,ks])=>{const have=ks.filter(k=>M[k]);if(!have.length)return "";
    return `<div class="hsec"><i style="background:${gc}">${I(gi)}</i>${g}</div><div class="htiles">${have.map(k=>tile(k,gc,gi)).join("")}</div>`;}).join("")
    +(()=>{const rest=Object.keys(M).filter(k=>!HGROUPS.some(g=>g[3].includes(k)));return rest.length?`<div class="htiles">${rest.map(k=>tile(k,"#8e8e93",HEART_I)).join("")}</div>`:"";})();
}
const HCOL={steps:"#ff9500",distance:"#ff9500",flights:"#ff9500",energy:"#ff9500",exercise:"#ff9500",sleep:"#30b0c7",mindful:"#30b0c7",
  resting:"#ff2d55",heart:"#ff2d55",walkhr:"#ff2d55",hrv:"#ff2d55",oxygen:"#32ade6",respiratory:"#32ade6",vo2:"#ff2d55",
  bp_sys:"#ff375f",bp_dia:"#ff375f",glucose:"#bf5af2",weight:"#bf5af2",bodyfat:"#bf5af2",bmi:"#bf5af2",walkspeed:"#ff9f0a",stand:"#64d2ff"};
function hval(k,m){const v=m.latest;if(k==="steps"||k==="flights")return Math.round(v).toLocaleString();if(k==="oxygen")return Math.round(v)+"%";
  if(["energy","exercise","mindful","resting","heart","walkhr","hrv","bp_sys","bp_dia"].includes(k))return `${Math.round(v).toLocaleString()}${m.unit?" "+m.unit:""}`;if(k==="sleep"){const h=Math.floor(v),mm=Math.round((v-h)*60);return `${h}h ${mm}m`;}
  return `${(+v).toLocaleString("en-US",{maximumFractionDigits:1})}${m.unit?" "+m.unit:""}`;}
const DOC_I='<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>';
const HR={};   // the last records view (records, trends, portals, allowed)
function runHealthShortcut(){location.href="shortcuts://run-shortcut?name="+encodeURIComponent("Yolkee Health")+"&x-success="+encodeURIComponent(location.origin+"/#/health");}
async function loadHealth(){
  const el=$("#v-health");
  if(/[?&]run=1/.test(location.hash)){history.replaceState(null,"","#/health");if(IS_PHONE)setTimeout(runHealthShortcut,300);}   // tapped "Sync" from the Mac
  let d,R,WR; try{[d,R,WR]=await Promise.all([api("/api/health/overview"),api("/api/health/records"),api("/api/health/wearables").catch(()=>({apps:[]}))]);R={records:[],...R};R.records=R.records||[];HR.records=R.records;[HR.meals,HR.mental]=await Promise.all([api("/api/health/meals").catch(()=>null),api("/api/health/mental").catch(()=>null)]);}catch(e){el.innerHTML=`<div class="large">Health</div>${failHTML(e)}`;failBind(el,()=>loadHealth());return;}
  HR.wear=WR;HR.overview=d;
  if(tab()!=="health") return;
  Object.assign(HR,R);
  const M=d.metrics||{}, keys=Object.keys(M), fmtD=hDate;
  const off=r=>r.values.filter(v=>v.flag==="high"||v.flag==="low").length;
  const recRow=r=>`<button class="row tap" data-rec="${r.id}"><span class="icon hr-doc">${I(DOC_I)}</span><span class="txt"><b>${esc(r.title)}</b>
      <small>${esc([fmtD(r.date),r.read?(r.summary||`${r.values.length} results`):"Not read yet"].filter(Boolean).join(" · "))}</small></span>
      ${off(r)?`<span class="hr-flag">${off(r)} out of range</span>`:""}${CHEV}</button>`;
  const stub=r=>r.source!=="upload"&&r.read&&!r.values.length&&!(r.summary||"").trim(), recs=R.records.filter(r=>r.source==="upload"&&r.kind!=="insurance"), sync=R.syncing||{};
  // visits and doctor's notes (from your hospital's site): short, in the Overview; everything else lives in its own section
  const notes=R.records.filter(r=>!stub(r)&&(r.kind==="visit"||r.kind==="note"||(!r.kind&&!r.values.length&&/visit|note|consult|appointment/i.test(r.title)&&!/immuniz|profile|medication|allerg/i.test(r.title))));
  const sum=R.summary||{groups:[],profile:{}}, prof=sum.profile||{}, hasProf=["allergies","conditions"].some(k=>(prof[k]||[]).length);
  const imm=prof.immunizations||[], scr=prof.screenings||[], today=ymd(new Date()), soon=ymd(new Date(Date.now()+60*864e5));
  const due=[...imm,...scr].filter(x=>x.next_due&&x.next_due<=soon).sort((a,b)=>a.next_due.localeCompare(b.next_due));
  const dueTxt=x=>x.next_due<today?`Overdue since ${fmtD(x.next_due)}`:`Due ${fmtD(x.next_due)}`;
  const datedRows=(L,k)=>L.map(x=>`<button class="row tap" data-hask="${k}|${esc(x.name)}"><span class="txt"><b>${esc(x.name)}</b><small>${esc([x.date?fmtD(x.date):"",x.result].filter(Boolean).join(" · "))}</small></span>
      ${x.next_due?`<span class="val hx-due ${x.next_due<today?"over":x.next_due<=soon?"soon":""}">${x.next_due<today?"Overdue":"Next "+esc(fmtD(x.next_due))}</span>`:""}${CHEV}</button>`).join("");
  if(S.hTab==="vaccines")S.hTab="overview";
  if(!S.hTab)S.hTab=(sum.groups.length||hasProf||keys.length)?"overview":"records";
  const num=v=>{const m=String(v).match(/-?\d+(\.\d+)?/);return m?+m[0]:NaN;};
  const arrow=r=>{const p=r.points;if(p.length<2)return "";const a=num(p[0].value),b=num(p[1].value);if(isNaN(a)||isNaN(b)||a===b)return `<i class="hx-ar">→</i>`;return `<i class="hx-ar">${a>b?"↑":"↓"}</i>`;};
  const overview=`${due.length?`<div class="hx-duecard">${I('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>')}<div><b>Coming up</b>${due.slice(0,4).map(x=>`<button data-hask="due|${esc(x.name)}">${esc(x.name)} · ${esc(dueTxt(x))}</button>`).join("")}</div></div>`:""}
    ${sum.groups.length?`<div class="ahs"><h2>Lab Results</h2></div>
      <div class="alist">${(sum.attention||[]).length?(sum.attention||[]).map(a=>{const L=a.latest;
        return `<button class="arow" data-hx="${esc(a.key)}"><span class="ar-t"><b>${esc(a.name)}</b>${a.range?`<small>Normal ${esc(a.range)}</small>`:""}</span>
          <span class="hx-v ${L.flag}">${esc(L.value)}<small>${esc(L.unit||"")}</small></span>${CHEV}</button>`;}).join("")
        :`<div class="arow" style="cursor:default"><span class="ar-i" style="background:#34c759">${I('<path d="M5 12.5l4.5 4.5L19 7"/>')}</span><span class="ar-t"><b>Everything in range</b></span></div>`}
        <button class="arow" id="hxAll"><span class="ar-t"><b style="color:var(--tint)">All Results</b></span>${CHEV}</button>
        ${IS_PHONE?"":`<button class="arow" id="hxXls"><span class="ar-t"><b style="color:var(--tint)">Open in Excel</b><small>Documents › Health Records › Health Results.xlsx</small></span>${CHEV}</button>`}</div>`
      :(keys.length||hasProf||imm.length||scr.length?"":`<div class="hx-empty">${guide({tile:["#fff",'<path d="M3 3v18h18"/><path d="M7 14l4-4 3 3 5-6"/>',"#ff2d55"],title:"Your health at a glance",sub:"Add a lab report or Apple Health data",go:["hxAdd","Add Data"]})}</div>`)}
    ${mentalSection(HR.mental)}
    ${vaccinesTab(imm)}
    ${scr.length?`<div class="section"><h3>Check-ups & screenings</h3><div class="list">${datedRows(scr,"screening")}</div></div>`:""}
    ${notes.length?`<div class="section"><h3>Visits & notes</h3><div class="list">${notes.slice(0,12).map(r=>`<button class="row tap" data-rec="${r.id}"><span class="txt"><b>${esc(r.title.replace(/\s*[–—-]\s*[A-Z][a-z]{2}\w*\.? \d{1,2}[^)]*$/,"").replace(/\s*\([^)]*\d{4}\)\s*$/,"").slice(0,40))}</b></span>
      <span class="val">${esc(fmtD(r.date))}</span>${CHEV}</button>`).join("")}</div></div>`:""}
    ${hasProf?`<div class="section"><h3>Conditions & allergies</h3><div class="list">${[["conditions","Conditions"],["allergies","Allergies"]].filter(([k])=>(prof[k]||[]).length)
      .map(([k,l])=>`<div class="row hx-prof"><span class="txt"><b>${l}</b><span class="hx-chips">${prof[k].map(x=>`<button data-hask="${esc(k)}|${esc(x)}">${esc(x)}</button>`).join("")}</span></span></div>`).join("")}</div></div>`:""}`;
  el.innerHTML=`<div class="large">Health</div>
    <div class="nb-acts"><button class="nb-act" id="hxAdd2"><span class="nb-ai" style="background:#ff2d55">${I('<path d="M12 16V5M7.5 9.5 12 5l4.5 4.5"/><path d="M5 15v3a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-3"/>')}</span><span><b>Add Data</b><small>Health, labs</small></span></button>
      <button class="nb-act" id="hMeA"><span class="nb-ai" style="background:#5e5ce6">${I('<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>')}</span><span><b>About You</b><small>${d.scores?.me?.age?`${d.scores.me.age} years old`:"Age, height"}</small></span></button></div>
    <button class="row tap ah-drop" id="hPast" type="button"><span class="ah-ic">${I('<path d="M12 15V4M7.5 8.5 12 4l4.5 4.5"/><path d="M4 14v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/>')}</span>
      <span class="txt"><b>Apple Health</b><small></small><span class="ah-bar"><i></i></span></span><input type="file" id="ahPick" accept=".zip,.xml,application/zip,text/xml" hidden></button>
    <div id="hxOverview">
    ${d.wear?wearToday(d.wear,d.metrics||{}):""}
    ${keys.length?healthAreas(d):""}
    ${mealsSection(HR.meals)}
    ${procSection(prof.procedures||[])}
    ${medsSection(prof.medications||[])}
    ${overview}</div>
    ${recs.length?`<div class="section"><div class="ed-h"><h3>Reports</h3><button class="ed-btn" data-edit="recs">Edit</button></div><div class="list ed-list" data-edl="recs">${recs.map(r=>edRow(`rec|${r.id}|${esc(r.title)}`,recRow(r))).join("")}
      ${IS_PHONE?"":`<button class="row tap" id="hrFinder"><span class="txt"><b style="color:var(--tint);font-weight:400">Show in Finder</b></span>${CHEV}</button>`}</div></div>`:""}
    <div style="height:24px"></div>`;
  $("#hxAdd2").onclick=()=>healthAddSheet();
  {const wa=$("#wtAsk");if(wa)wa.onclick=()=>wearAsk(d.wear);}
  clearTimeout(S.wtWait);if(d.wear?.waiting)S.wtWait=setTimeout(()=>{if(tab()==="health"&&!document.hidden)loadHealth();},60000);   // last night lands: here by itself
  if(IS_PHONE&&wearScheme(d.wear?.source)){   // on the phone, syncing the ring IS opening its app: go there, and when you
    const go=()=>{wearOpen(d.wear.source);};      // come back Yolkee pulls in what it brought
    const sn=$("#wtSyncNow"),ws=$("#wlSync");if(sn)sn.onclick=go;if(ws){ws.setAttribute("aria-label",`Open ${d.wear.source}`);ws.onclick=go;}}
  else{const sn=$("#wtSyncNow"),ws=$("#wlSync");if(sn&&ws)sn.onclick=()=>ws.click();else if(sn)sn.onclick=async()=>{sn.disabled=true;
    try{await post(`/api/health/wearables/${String(d.wear.source||"").toLowerCase()}/sync`,{});loadHealth();}catch(e){toast(e.message);sn.disabled=false;}};
  {const ws=$("#wlSync");if(ws)ws.onclick=async()=>{ws.classList.add("spin");const pid=String(d.wear.source||"").toLowerCase(),was=d.wear.hr_at;   // bring the ring's latest in now
    try{await post(`/api/health/wearables/${pid}/sync`,{});const o=await api("/api/health/overview");
      if(o.wear?.hr_at===was)toast(`Up to date. Open the ${d.wear.source} app to sync your ring`);else toast("Synced",true);loadHealth();}
    catch(e){toast(e.message);}ws.classList.remove("spin");};}}
  {const on=(WR.apps||[]).filter(a=>a.connected).map(a=>a.id);let seen=[];try{seen=JSON.parse(localStorage.getItem("yolkee.wearSeen")||"null");}catch{}   // just connected: say so
    const fresh=seen?on.filter(x=>!seen.includes(x)):[];try{localStorage.setItem("yolkee.wearSeen",JSON.stringify(on));}catch{}
    if(fresh.length){const nm=(WR.apps.find(a=>a.id===fresh[0])||{}).name||"It";try{confetti();}catch{}toast(`${nm} is connected 🎉`,true);}}
  el.querySelectorAll("[data-hm]").forEach(b=>b.onclick=()=>metricSheet(b.dataset.hm));
  el.querySelectorAll("[data-area]").forEach(b=>b.onclick=()=>areaSheet(b.dataset.area));
  const hag=$("#hAge");if(hag)hag.onclick=healthAgeSheet;
  ["#hMe","#hMe2","#hMeA"].forEach(id=>{const b=$(id);if(b)b.onclick=meSheet;});
  const ma=$("#medAdd");if(ma)ma.onclick=()=>medSheet("");
  el.querySelectorAll("[data-dadd]").forEach(b=>b.onclick=()=>datedSheet(b.dataset.dadd,null));
  el.querySelectorAll("[data-dold]").forEach(b=>b.onclick=()=>{const [k,i]=b.dataset.dold.split("|");datedSheet(k,(k==="procedures"?prof.procedures:imm)[+i]);});
  el.querySelectorAll("[data-mh]").forEach(b=>b.onclick=()=>mentalSheet(b.dataset.mh));
  el.querySelectorAll("[data-vxg]").forEach(b=>b.onclick=()=>vaxGroupSheet(VXG[+b.dataset.vxg]));
  const mpl=$("#mealPlan");if(mpl)mpl.onclick=async()=>{try{const j=await post("/api/health/meals/plan",{});nav("#/chat/"+j.chat);}catch(e){toast(e.message);}};
  el.querySelectorAll("[data-meal]").forEach(b=>b.onclick=()=>askRemove("meal",b.dataset.meal,""));
  clearTimeout(S.mealT);if((HR.meals?.today||[]).some(x=>!x.estimated))S.mealT=setTimeout(()=>{if(tab()==="health")loadHealth();},5000);
  el.querySelectorAll("[data-med]").forEach(b=>b.onclick=()=>medSheet(b.dataset.med));
  const hh=$("#hHow");if(hh)hh.onclick=()=>actionSheet({title:"How scores work",message:"Half is how your last 3 months compare with your own usual (1 to 3 years ago), so being naturally a short sleeper is fine; half is how you are lately against general guidelines for your age. Whole days only, up to the date shown. A guide, not a diagnosis.",actions:[{label:"OK",style:"cancel"}]});
  api("/api/health/apple-export/status").then(j=>{if(j.running){S.ahWaiting=true;ahShow(j.progress||0);clearTimeout(S.ahT);S.ahT=setTimeout(ahPoll,1500);}}).catch(()=>{});
  const hp=$("#hPast"), ahp=$("#ahPick");
  if(hp){hp.onclick=e=>{if(e.target!==ahp)ahp.click();};
    ahp.onchange=()=>{const f=[...ahp.files];ahp.value="";if(f.length)addReports(f.map(x=>/\.(zip|xml)$/i.test(x.name)&&!/export/i.test(x.name)?new File([x],"export."+x.name.split(".").pop(),{type:x.type}):x));};
    ["dragenter","dragover"].forEach(ev=>hp.addEventListener(ev,e=>{e.preventDefault();e.stopPropagation();hp.classList.add("over");}));
    ["dragleave","drop"].forEach(ev=>hp.addEventListener(ev,e=>{e.preventDefault();e.stopPropagation();hp.classList.remove("over");}));
    hp.addEventListener("drop",e=>{const f=[...(e.dataTransfer?.files||[])].filter(x=>/\.(zip|xml)$/i.test(x.name));
      if(!f.length)return toast("Drop the export.zip from the Health app");addReports(f.map(x=>/export/i.test(x.name)?x:new File([x],"export."+x.name.split(".").pop(),{type:x.type})));});}
  const hxAll=$("#hxAll"); if(hxAll) hxAll.onclick=allResultsSheet;
  const hxX=$("#hxXls"); if(hxX) hxX.onclick=()=>post("/api/health/finder",{workbook:true}).then(()=>toast("Opened on your Mac",true)).catch(e=>toast(e.message));
  const hxa=$("#hxAdd"); if(hxa) hxa.onclick=()=>healthAddSheet();
  el.querySelectorAll("[data-hask]").forEach(b=>b.onclick=e=>{e.stopPropagation();const [k,x]=b.dataset.hask.split("|");
    const q={conditions:`Explain "${x}" from my health records simply: what it means for me, what I can do, and what to ask my doctor.`,
      medications:`Tell me about my medicine "${x}": what it's for, how to take it, and side effects to watch for.`,
      allergies:`I'm allergic to ${x}. What should I avoid, and what should I tell doctors?`,
      vaccine:`About my ${x} vaccine: when did I have it, and when should I get the next one?`,
      screening:`About my ${x}: when was the last one, what did it show, and when is the next one due? Help me book it if it's due.`,
      due:`My ${x} is due. Help me get it done: where I can go, and add a reminder.`}[k]||`Tell me about ${x}.`;
    healthAllowed(()=>askChat(q));});
  el.querySelectorAll("[data-hx]").forEach(b=>b.onclick=()=>{const r=sum.groups.flatMap(g=>g.rows).find(x=>x.key===b.dataset.hx);if(r)historySheet(r,fmtD);});
  el.querySelectorAll("[data-rec]").forEach(b=>b.onclick=()=>recordSheet(R.records.find(r=>r.id===b.dataset.rec)));
  el.querySelectorAll("[data-pcheck]").forEach(b=>b.onclick=()=>healthAllowed(async()=>{b.disabled=true;
    try{await post("/api/health/sync",{site:b.dataset.pcheck});loadHealth();}catch(e){toast(e.message);b.disabled=false;}}));
  el.querySelectorAll("[data-pconnect]").forEach(b=>b.onclick=()=>{const p=R.portals.find(x=>x.site===b.dataset.pconnect);
    healthAllowed(()=>loginFlow(p.site,p.name,p.url,async viaChrome=>{try{const s=await post("/api/health/sync",{site:p.site});if(s.chat)return nav("#/chat/"+s.chat);toast(`${name()} is bringing in your ${p.name} records`,true);}catch(e){toast(e.message);}loadHealth();}));});
  el.querySelectorAll("[data-pwatch]").forEach(b=>b.onclick=()=>{setChat(+b.dataset.pwatch);nav("#/chat/"+b.dataset.pwatch);});
  clearTimeout(S.hsPoll); if(Object.values(sync).some(v=>v.status==="running"||v.status==="queued")) S.hsPoll=setTimeout(()=>{if(tab()==="health")loadHealth();},6000);

  el.querySelectorAll("[data-wsync]").forEach(b=>b.onclick=async e=>{e.stopPropagation();b.disabled=true;b.textContent="Syncing…";
    try{const j=await post(`/api/health/wearables/${b.dataset.wsync}/sync`,{});toast(`${j.weeks} week${j.weeks===1?"":"s"} updated`,true);loadHealth();}catch(err){toast(err.message);b.disabled=false;b.textContent="Sync";}});
  el.querySelectorAll("[data-wear]").forEach(r=>r.onclick=()=>wearMenu((WR.apps||[]).find(x=>x.id===r.dataset.wear)));
  const hf=$("#hrFinder"); if(hf) hf.onclick=()=>post("/api/health/finder",{}).catch(e=>toast(e.message));
}
async function healthSyncNow(btn){   // today's numbers from the iPhone's Health app (the Shortcut)
  if(IS_PHONE)return runHealthShortcut();
  if(btn)btn.disabled=true;
  try{const j=await post("/api/health/ask-phone",{});
    if(j.sent)toast("Sent to your iPhone. Tap the notification.",true);
    else actionSheet({title:"Sync from your iPhone",message:"Tap Sync in Health on your iPhone.",actions:[{label:"OK",style:"cancel"}]});}
  catch(err){toast(err.message);} if(btn)btn.disabled=false;}
// Add to Health: one place. A lab report (PDF or photo) or your whole Apple Health history (export.zip): drop it, or
// choose it; Yolkee tells them apart. Three short steps say how to get the export from the iPhone.
function healthAddSheet(){   // your Apple Health history, a lab report, or an Oura ring / WHOOP band
  const d=HR.overview||{};let view="pick";
  const tile=(id,c,ic,t,sub)=>`<button class="ha-opt" id="${id}"><span class="nb-ai" style="background:${c}">${I(ic)}</span><span><b>${t}</b><small>${sub}</small></span>${CHEV}</button>`;
  const wears=((HR.wear||{}).apps||[]).filter(w=>w.id==="oura"||w.id==="whoop");
  const wtile=w=>`<button class="ha-opt" data-wadd="${w.id}">${siteBadge(w.icon,40,w.name)}<span><b>${esc(w.name)}</b><small${w.error?' style="color:var(--red,#ff3b30)"':""}>${
      w.error?esc(w.error):w.connected?`Connected${w.synced?" · synced "+ago(w.synced)+" ago":""}`:"Sleep, readiness, HRV"}</small></span>${CHEV}</button>`;
  const body=()=>view==="pick"?`<div class="ha">
      ${tile("haApple","#ff2d55",HEART_I,"Apple Health","Steps, heart, sleep")}
      ${tile("haLab","#0a84ff",DOC_I,"Lab Report","A PDF or a photo")}
      ${wears.length?`<p class="ha-h">Ring or band</p>${wears.map(wtile).join("")}`:""}
      ${IS_PHONE?"":`<p class="ha-drop">Or drop a file here</p>`}</div>`
    :`<div class="ha"><button class="navbtn ha-back" id="haBack">‹ Back</button>
      <div class="ah-steps"><div><i>1</i><span style="white-space:nowrap">Open <b>Health</b> and tap your picture</span></div>
        <div><i>2</i><span>Tap <b>Export All Health Data</b></span></div>
        <div><i>3</i><span>${IS_PHONE?"<b>Save to Files</b>, then choose it below":"<b>AirDrop</b> it to this Mac, then choose it below"}</span></div></div>
      ${IS_PHONE?`<a class="ha-link" href="x-apple-health://">Open Health</a>`:""}
      <button class="btn-wide" id="haPick" style="background:var(--tint);color:#fff">Choose export.zip</button>
      <div class="ha-sync"><span>${d.last_sync?"Daily sync · last "+esc(hDate(d.last_sync)):"Daily sync from your iPhone"}</span><button class="linkbtn" id="hSync">Sync now</button></div></div>`;
  sheet({title:"Add Data",left:"Done",body:body(),onOpen:(sh,close)=>{
    const choose=accept=>{const inp=document.createElement("input");inp.type="file";inp.accept=accept;inp.multiple=true;inp.hidden=true;document.body.appendChild(inp);
      inp.onchange=()=>{const f=[...inp.files];inp.remove();if(!f.length)return;close();
        addReports(f.map(x=>/\.(zip|xml)$/i.test(x.name)&&!/export|apple_health/i.test(x.name)?new File([x],"export."+x.name.split(".").pop(),{type:x.type}):x));};inp.click();};
    const bind=()=>{const q=id=>sh.querySelector(id);
      if(q("#haApple"))q("#haApple").onclick=()=>{view="apple";draw();};
      if(q("#haLab"))q("#haLab").onclick=()=>choose("application/pdf,image/*,.txt,.csv,.json");
      if(q("#haBack"))q("#haBack").onclick=()=>{view="pick";draw();};
      if(q("#haPick"))q("#haPick").onclick=()=>choose(".zip,.xml,application/zip,text/xml");
      if(q("#hSync"))q("#hSync").onclick=e=>healthSyncNow(e.currentTarget);
      sh.querySelectorAll("[data-wadd]").forEach(b=>b.onclick=()=>{const w=wears.find(x=>x.id===b.dataset.wadd);close();
        if(w.connected)wearMenu(w);else wearSheet(w);});};
    const draw=()=>{sh.querySelector(".sheet-body").innerHTML=body();bind();};bind();
    sh.addEventListener("dragover",e=>e.preventDefault());
    sh.addEventListener("drop",e=>{e.preventDefault();e.stopPropagation();const f=[...(e.dataTransfer?.files||[])];if(f.length){close();addReports(f);}});}});
}
document.addEventListener("dragover",e=>{if(tab()==="health"||tab()==="insurance")e.preventDefault();});
document.addEventListener("drop",e=>{if(tab()!=="health"||e.target.closest?.("#hrDrop"))return;e.preventDefault();const f=[...(e.dataTransfer?.files||[])];if(f.length)addReports(f);});
/* Apple Health history: the row shows how far the Mac has got, then Yolkee breaks it all down */
function ahShow(f,label){const row=$("#hPast");if(!row)return;row.classList.toggle("busy",f!=null);
  const sm=row.querySelector("small"), bar=row.querySelector(".ah-bar i");
  if(f==null){sm.textContent="";return;}
  sm.textContent=label||`Reading your history… ${Math.round(f*100)}%`; if(bar)bar.style.width=Math.max(3,Math.round(f*100))+"%";}
async function ahPoll(){
  clearTimeout(S.ahT);
  let j; try{j=await api("/api/health/apple-export/status");}catch{S.ahT=setTimeout(ahPoll,3000);return;}
  if(j.running){if(tab()==="health")ahShow(j.progress||0);S.ahT=setTimeout(ahPoll,1500);return;}
  ahShow(null);
  if(!S.ahWaiting)return; S.ahWaiting=false;
  if(j.error)return toast(j.error);
  const r=j.result||{}; toast(r.days?`${r.days.toLocaleString()} days added`:"Nothing new in it",true); S.hTab="overview"; await loadHealth();
  if(r.days)healthAllowed(()=>askChat(`I just added my full Apple Health history: ${r.days} days from ${r.from} to ${r.to}`+
    `${r.workouts?`, ${r.workouts} workouts`:""}${r.clinical?`, ${r.clinical} hospital items`:""}. Call health_summary and break it all down for me: `+
    `activity, heart, sleep, body and workouts. For each, how it has changed over the years and lately, what looks good and what to watch. `+
    `Then 3 small things to try. Short headings and bullets, no long paragraphs.`+
    `${r.clinical?` Then read the new "from Apple Health" records and save their values.`:""}`),()=>{});}
async function addReports(files){
  const drop=$("#hrDrop"), done=[];
  const isAH=f=>/^export( ?\(?\d+\)?)?\.(zip|xml)$|apple_health_export/i.test(f.name||"");
  const ah=files.filter(isAH); files=files.filter(f=>!isAH(f));
  for(const f of ah.slice(0,1)){   // Health's "Export All Health Data": read on the Mac in the background
    ahShow(0,"Sending to your Mac…");S.ahWaiting=true;
    try{const r=await fetch("/api/health/apple-export",{method:"POST",credentials:"same-origin",headers:{"X-Yolkee":"1","Content-Type":"application/octet-stream"},body:f});
      const j=await r.json().catch(()=>({}));if(!r.ok)throw new Error(j.error||"Couldn't read it");ahPoll();}
    catch(e){ahShow(null);toast(e.message);}}
  if(!files.length)return;
  if(drop)drop.classList.add("busy");
  for(const f of files.slice(0,10)){
    try{const r=await fetch("/api/health/records",{method:"POST",credentials:"same-origin",headers:{"X-Yolkee":"1","X-Filename":encodeURIComponent(f.name||"report.jpg"),"Content-Type":f.type||"application/octet-stream"},body:f});
      const j=await r.json().catch(()=>({}));if(!r.ok)throw new Error(j.error||"Couldn't add it");done.push(j.record);}
    catch(e){toast(`${f.name}: ${e.message}`);}}
  if(drop)drop.classList.remove("busy");
  if(!done.length)return;
  await loadHealth();
  const t=done.map(r=>`"${r.title}"`).join(", ");
  healthAllowed(()=>askChat(`I added ${done.length>1?done.length+" health reports":"a health report"}: ${t}. Read ${done.length>1?"them":"it"}, save the results, and tell me simply what matters.`),
    ()=>toast(done.length>1?`${done.length} reports added`:"Report added",true));
}
/* ---------- Today, from your ring or band (Oura, WHOOP): today as it happens first (heart through the day, steps
   so far, last night, readiness, what to do with it); the past two weeks one tap away. Kept up to date every
   20 minutes on the Mac (wearables.py), and when you open Health ---------- */
const WA_I={bolt:'<path d="M13 3 5 13.5h6L10 21l8-10.5h-6z"/>',moon:'<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>',heart:'<path d="M19 14c1.5-1.5 3-3.2 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.8 0-3 .5-4.5 2-1.5-1.5-2.7-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4 3 5.5l7 7z"/>'};
const wtHM=h=>`${Math.floor(h)}h ${String(Math.round((h%1)*60)).padStart(2,"0")}m`;
const wtAgo=t=>{if(!t)return "";const m=Math.round((Date.now()/1000-t)/60);return m<1?"just now":m<60?`${m} min ago`:m<1440?`${Math.round(m/60)} h ago`:`${Math.round(m/1440)} d ago`;};
const wtTag=d=>{if(!d)return "";const t=new Date(d+"T12:00"),n=new Date();if(t.toDateString()===n.toDateString())return "";const y=new Date(n-864e5);return t.toDateString()===y.toDateString()?"yesterday":t.toLocaleDateString("en-US",{weekday:"short"});};
function wearToday(w,M){M=M||{};const v=w.values||{},u=w.usual||{},D=w.days||{},whoop=w.source==="WHOOP";
  const tile=(label,val,sub,tone,k)=>val==null?"":`<div class="wt-t ${tone||""}"><small>${esc(label)}${k&&wtTag(D[k])?` <i class="wt-old">${esc(wtTag(D[k]))}</i>`:""}</small><b>${val}</b>${sub?`<em>${esc(sub)}</em>`:""}</div>`;
  const vs=(k,unit)=>u[k]!=null&&v[k]!=null?`usual ${Math.round(u[k])}${unit}`:"";
  const r=v.readiness, tone=r==null?"":r>=85?"good":r>=70?"ok":"low";
  const hrAt=w.hr_at?new Date(w.hr_at):null;
  return `<div class="wt">
    <div class="wt-h"><span><b>Today</b><small>${esc(w.source)} · updated ${esc(wtAgo(w.synced))}</small></span><button class="wt-ask" id="wtAsk">Ask About Today</button></div>
    ${w.waiting?`<div class="wt-wait"><span class="tk-spin" aria-hidden="true"></span><span><b>Waiting for last night</b><small>Open the ${esc(w.source)} app and it arrives here by itself</small></span>
      <button class="pill-btn" id="wtSyncNow">${IS_PHONE&&wearScheme(w.source)?`Open ${esc(w.source)}`:"Sync"}</button></div>`:""}
    <div class="wt-top">${r!=null?`<div class="wt-ring ${tone}" style="--p:${Math.min(100,r)}"><b>${Math.round(r)}</b><small>${whoop?"Recovery":"Readiness"}</small></div>`:""}
      <div class="wt-grid">${tile("Last night",v.sleep!=null?wtHM(v.sleep):null,v.sleepscore!=null?`score ${Math.round(v.sleepscore)}`:"","","sleep")}
        ${tile("HRV",v.hrv!=null?`${Math.round(v.hrv)}<i>ms</i>`:null,vs("hrv"," ms"),u.hrv&&v.hrv<u.hrv*.8?"low":"","hrv")}
        ${tile("Resting",v.resting!=null?`${Math.round(v.resting)}<i>bpm</i>`:null,vs("resting",""),u.resting&&v.resting>u.resting+5?"low":"","resting")}
        ${whoop?tile("Strain",v.strain!=null?v.strain.toFixed(1):null,"","","strain"):tile("Oxygen",v.oxygen!=null?`${v.oxygen}<i>%</i>`:null,"","","oxygen")}</div></div>
    ${wtLive(w,M)}
    ${(w.advice||[]).length?`<div class="wt-adv">${w.advice.map(a=>typeof a==="string"?`<p>${esc(a)}</p>`:`<div class="wa ${esc(a.tone||"")}"><span class="wa-i">${I(WA_I[a.icon]||WA_I.bolt)}</span><span><b>${esc(a.title)}</b><small>${esc(a.text)}</small></span></div>`).join("")}</div>`:""}
    ${wearCharts(M,whoop)}</div>`;}
/* today so far: the heart through the day (a line from midnight to now) and steps against your usual day */
function wtLive(w,M){const S=w.hr_series||[],st=M.steps;
  const today=ymd(new Date()),stepsToday=st?.series?.find(p=>p.day===today)?.value;
  const usual=st?.series?.length?st.series.filter(p=>p.day!==today).slice(-14).reduce((a,p,_,A)=>a+p.value/A.length,0):0;
  let hr="";
  if(S.length>=3){const W=320,H=84,mid=new Date();mid.setHours(0,0,0,0);const t0=mid.getTime(),span=864e5;
    const pts=S.map(([t,b])=>[(new Date(t).getTime()-t0)/span*W,b]).filter(p=>p[0]>=0&&p[0]<=W);
    const bs=pts.map(p=>p[1]),lo=Math.min(...bs)-4,hi=Math.max(...bs)+4,y=b=>H-4-(b-lo)/(hi-lo)*(H-8);
    const d=pts.map((p,i)=>`${i&&p[0]-pts[i-1][0]<W/48?"L":"M"}${p[0].toFixed(1)},${y(p[1]).toFixed(1)}`).join("");
    const nowX=((Date.now()-t0)/span*W).toFixed(1),last=pts[pts.length-1];
    hr=`<div class="wl-hr"><div class="wl-h"><small>Heart rate today<button class="wl-sync" id="wlSync" aria-label="Sync now">${I('<path d="M20 12a8 8 0 1 1-2.3-5.7M20 4v5h-5"/>')}</button></small><b>${w.hr?Math.round(w.hr):"–"}<i>bpm</i></b><em>${esc(w.hr_at?new Date(w.hr_at).toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"}):"")} · range ${Math.round(Math.min(...bs))}–${Math.round(Math.max(...bs))}</em></div>
      <svg class="wl-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none"><line x1="${nowX}" x2="${nowX}" y1="0" y2="${H}" stroke="currentColor" opacity=".18" stroke-dasharray="2 3"/>
        <path d="${d}" fill="none" stroke="#ff375f" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"/>${last?`<circle cx="${last[0].toFixed(1)}" cy="${y(last[1]).toFixed(1)}" r="3.2" fill="#ff375f"/>`:""}</svg>
      <div class="wc-x"><span>12 AM</span><span>6 AM</span><span>12 PM</span><span>6 PM</span><span>12 AM</span></div></div>`;}
  const steps=stepsToday!=null?`<div class="wl-st"><small>Steps today</small><b>${Math.round(stepsToday).toLocaleString("en-US")}</b>${usual?`<span class="wl-bar"><i style="width:${Math.min(100,100*stepsToday/usual)}%"></i></span><em>usual day ${Math.round(usual).toLocaleString("en-US")}</em>`:""}</div>`:"";
  return hr||steps?`<div class="wl">${hr}${steps}</div>`:"";}
/* the past two weeks, one tap away: every chart on the same 14 days, ending today */
function wearCharts(M,whoop){
  const n0=new Date(),days=[...Array(14)].map((_,i)=>ymd(new Date(n0.getFullYear(),n0.getMonth(),n0.getDate()-(13-i))));
  const C=[["sleep","Sleep","bars","#5e5ce6",x=>wtHM(x)],["readiness",whoop?"Recovery":"Readiness","bars","#34c759",x=>Math.round(x)],
    ["hrv","HRV","line","#0a84ff",x=>`${Math.round(x)} ms`],["resting","Resting heart rate","line","#ff375f",x=>`${Math.round(x)} bpm`],
    ["steps","Steps","bars","#ff9f0a",x=>Math.round(x).toLocaleString("en-US")],["sleepscore","Sleep score","line","#7d7aff",x=>Math.round(x)],
    ["strain","Strain","bars","#30b0c7",x=>x.toFixed(1)]];
  const cards=C.map(([k,label,kind,col,fmt])=>{const m=M[k];if(!m||!m.series?.length)return "";
    const by=Object.fromEntries(m.series.map(p=>[p.day,+p.value])),vals=days.map(d=>by[d]??null),got=vals.filter(x=>x!=null);
    if(got.length<2)return "";const avg=got.reduce((a,b)=>a+b,0)/got.length;
    return `<div class="wc"><div class="wc-h"><small>${esc(label)}</small><b>avg ${esc(String(fmt(avg)))}</b></div>${wcSVG(vals,kind,col,avg)}
      <div class="wc-x"><span>${esc(new Date(days[0]+"T12:00").toLocaleDateString("en-US",{month:"short",day:"numeric"}))}</span><span>Today</span></div></div>`;}).join("");
  return cards?`<details class="wc-fold"><summary>Past 2 Weeks</summary><div class="wc-grid">${cards}</div></details>`:"";}
function wcSVG(vals,kind,col,avg){const W=160,H=54,P=3,got=vals.filter(x=>x!=null);
  let lo=Math.min(...got,avg),hi=Math.max(...got,avg);if(kind==="bars")lo=0;if(hi===lo){hi+=1;lo-=kind==="bars"?0:1;}
  const y=v=>H-P-(v-lo)/(hi-lo)*(H-2*P),n=vals.length,step=W/n,ay=y(avg).toFixed(1);let body="";
  if(kind==="bars"){const bw=Math.max(3,step*.62);body=vals.map((v,i)=>v==null?"":`<rect x="${(i*step+(step-bw)/2).toFixed(1)}" y="${y(v).toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(1.5,H-P-y(v)).toFixed(1)}" rx="${Math.min(3,bw/2).toFixed(1)}" fill="${col}" opacity="${i===n-1?1:.45}"/>`).join("");}
  else{let d="",pen=false,lastI=-1;vals.forEach((v,i)=>{if(v==null){pen=false;return;}d+=`${pen?"L":"M"}${(i*step+step/2).toFixed(1)},${y(v).toFixed(1)}`;pen=true;lastI=i;});
    body=`<path d="${d}" fill="none" stroke="${col}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>${lastI>=0?`<circle cx="${(lastI*step+step/2).toFixed(1)}" cy="${y(vals[lastI]).toFixed(1)}" r="3.2" fill="${col}"/>`:""}`;}
  return `<svg class="wc-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none"><line x1="0" x2="${W}" y1="${ay}" y2="${ay}" stroke="currentColor" stroke-dasharray="3 3" opacity=".25"/>${body}</svg>`;}
function wearAsk(w){const v=w.values||{};const facts=Object.entries(v).map(([k,x])=>`${k} ${x}`).join(", ")+(w.hr?`, heart rate now ${w.hr}`:"");
  askChat(`My ${w.source} numbers for today: ${facts} (my usual: ${Object.entries(w.usual||{}).map(([k,x])=>`${k} ${x}`).join(", ")}). In a few short lines: how should I take today (training, work, sleep tonight), and one thing to watch. Keep it practical, not medical advice.`,"About my day");}
/* the ring's own app: on the phone, opening it is how the ring syncs; back in Yolkee, the new numbers are fetched */
const WEAR_APP={oura:"oura://",whoop:"whoop://"};
function wearScheme(src){return WEAR_APP[String(src||"").toLowerCase()]||"";}
function wearOpen(src){const u=wearScheme(src);if(!u)return;
  document.addEventListener("visibilitychange",async function back(){if(document.hidden)return;document.removeEventListener("visibilitychange",back);
    try{await post(`/api/health/wearables/${String(src).toLowerCase()}/sync`,{});}catch{}loadHealth();});
  location.href=u;}
