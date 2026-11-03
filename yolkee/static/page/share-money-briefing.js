/* ---------- share a health view as an image or PDF (for family or a doctor) ----------
   Always drawn in the light theme on white, data first, then the assistant's take in plain words. Made on this
   device: nothing is uploaded anywhere. */
const SHARE_I='<path d="M12 3v12M8 7l4-4 4 4"/><path d="M6 11H5a1 1 0 0 0-1 1v8a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-8a1 1 0 0 0-1-1h-1"/>';
function lightVars(){if(lightVars.v)return lightVars.v;const v=[];
  for(const ss of document.styleSheets){let R;try{R=ss.cssRules;}catch{continue;}for(const r of R)if(r.selectorText===":root")for(const k of r.style)if(k.startsWith("--"))v.push(`${k}:${r.style.getPropertyValue(k)}`);}
  return lightVars.v=v.join(";");}
function svgImage(svg){   // the live chart → a standalone light-theme SVG image
  if(!svg)return Promise.resolve(null);
  const css=[];for(const ss of document.styleSheets){let R;try{R=ss.cssRules;}catch{continue;}
    for(const r of R){if(!r.selectorText)continue;try{if(svg.matches(r.selectorText)||svg.querySelector(r.selectorText))css.push(r.cssText);}catch{}}}
  const vb=(svg.getAttribute("viewBox")||"0 0 340 200").split(/\s+/).map(Number), c=svg.cloneNode(true);
  c.setAttribute("xmlns","http://www.w3.org/2000/svg");c.setAttribute("width",vb[2]*3);c.setAttribute("height",vb[3]*3);
  c.querySelectorAll(".hx-pt.on").forEach(x=>x.classList.remove("on"));c.querySelectorAll("[visibility=visible]").forEach(x=>x.setAttribute("visibility","hidden"));
  const st=document.createElementNS("http://www.w3.org/2000/svg","style");
  st.textContent=`svg{${lightVars()};--tint:#ff7a45;--cell:#fff;font-family:-apple-system,BlinkMacSystemFont,"Helvetica Neue",sans-serif;overflow:visible}`+css.join("\n");c.prepend(st);
  const url=URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(c)],{type:"image/svg+xml"}));
  return new Promise(ok=>{const im=new Image();im.onload=()=>ok({im,w:vb[2],h:vb[3]});im.onerror=()=>ok(null);im.src=url;});
}
function wrapText(cx,t,w){const out=[];for(const para of String(t).split("\n")){let line="";for(const word of para.split(" ")){const tr=line?line+" "+word:word;if(cx.measureText(tr).width>w&&line){out.push(line);line=word;}else line=tr;}out.push(line);}return out;}
async function shareReport({eyebrow,headline=[],hero,stats=[],svg,advice,color="#ff7a45",title}){
  // Editorial, Apple-keynote style: a two-tone headline that says what happened, one hero number, a quiet chart, a few
  // facts, then a note from YOUR personal agent. Yolkee (the app) only signs it small at the bottom. 4:5, ready to post.
  const ag=S.st?.agent||{}, agName=ag.name&&ag.name!=="Yolkee"?ag.name:"", 
    [pic,me,egg]=await Promise.all([svgImage(svg),mascotImg(ag.color||"yellow").catch(()=>null),mascotImg("yellow").catch(()=>null)]);
  const K=2, W=540, P=40, SF='-apple-system,BlinkMacSystemFont,"SF Pro Display","Helvetica Neue",Arial,sans-serif', RD='ui-rounded,"SF Pro Rounded",'+SF;
  const INK="#111114", GREY="#86868b", BODY="#3a3a3c", LINE="rgba(0,0,0,.08)";
  const tr=(x,v)=>{try{x.letterSpacing=v;}catch{}};
  const m=document.createElement("canvas").getContext("2d");
  m.font=`700 36px ${SF}`;tr(m,"-0.8px");const h1=headline[0]?wrapText(m,headline[0],W-2*P):[], h2=headline[1]?wrapText(m,headline[1],W-2*P):[];
  m.font=`400 16.5px ${SF}`;tr(m,"0px");const lines=advice?wrapText(m,advice,W-2*P):[];
  const chartW=W-2*P+14, chartH=pic?chartW*pic.h/pic.w:0;
  let H=P+16+30+(h1.length+h2.length)*42+(hero?94+(hero.caption?24:0)+(hero.pill?34:0):0)+(pic?chartH+10:0)+(stats.length?72:0)+(lines.length?26+22+56+lines.length*25:0)+40+70;
  H=Math.max(H,W*1.25);
  const cv=document.createElement("canvas");cv.width=W*K;cv.height=Math.ceil(H*K);const x=cv.getContext("2d");x.scale(K,K);
  // paper with a soft glow in the accent colour
  x.fillStyle="#fbfaf8";x.fillRect(0,0,W,H);
  const glow=(cx,cy,r,c,a)=>{const g=x.createRadialGradient(cx,cy,0,cx,cy,r);g.addColorStop(0,c+Math.round(a*255).toString(16).padStart(2,"0"));g.addColorStop(1,c+"00");x.fillStyle=g;x.fillRect(0,0,W,H);};
  const hex=/^#[0-9a-f]{6}$/i.test(color)?color:"#ff7a45";
  glow(W*.92,-30,360,hex,.30);glow(-40,H*.62,300,"#ffb38a",.14);glow(W*.6,H+60,320,hex,.10);
  let y=P+16;
  // eyebrow + date
  x.textBaseline="alphabetic";x.font=`700 12.5px ${SF}`;tr(x,"1.6px");x.fillStyle=hex;x.fillText(String(eyebrow||title||"").toUpperCase(),P,y);
  tr(x,"0px");x.textAlign="right";x.fillStyle=GREY;x.font=`500 12.5px ${SF}`;x.fillText(new Date().toLocaleDateString("en-US",{month:"short",day:"numeric",year:"numeric"}),W-P,y);x.textAlign="left";
  // two-tone headline
  y+=30;x.font=`700 36px ${SF}`;tr(x,"-0.8px");
  h1.forEach(l=>{y+=42;x.fillStyle=INK;x.fillText(l,P,y-8);});h2.forEach(l=>{y+=42;x.fillStyle=GREY;x.fillText(l,P,y-8);});tr(x,"0px");
  // hero number
  if(hero){y+=86;x.fillStyle=hero.bad?"#e5372b":INK;x.font=`700 78px ${RD}`;tr(x,"-2px");const v=String(hero.value);x.fillText(v,P-2,y);const vw=x.measureText(v).width;tr(x,"0px");
    let hx=P+vw+8;if(hero.unit){x.fillStyle=GREY;x.font=`600 20px ${RD}`;x.fillText(hero.unit,hx,y-4);hx+=x.measureText(hero.unit).width+14;}
    if(hero.pill){x.font=`600 13px ${SF}`;const pw=x.measureText(hero.pill).width+24, px=hx+pw>W-P?P:hx, py=hx+pw>W-P?y+12:y-30;
      x.fillStyle=hero.bad?"rgba(229,55,43,.12)":"rgba(36,138,61,.12)";rrect(x,px,py,pw,26,13);x.fill();x.fillStyle=hero.bad?"#c4291f":"#1f7a37";x.fillText(hero.pill,px+12,py+17.5);
      if(py>y)y+=34;}
    if(hero.caption){y+=24;x.fillStyle=GREY;x.font=`500 13.5px ${SF}`;x.fillText(hero.caption,P,y);}
    y+=8;}
  // chart
  if(pic){y+=10;x.drawImage(pic.im,P-6,y,chartW,chartH);y+=chartH;}
  // facts, separated by hairlines
  if(stats.length){y+=22;const cw=(W-2*P)/stats.length;
    stats.forEach(([l,v,c],i)=>{const sx=P+i*cw;if(i){x.fillStyle=LINE;x.fillRect(sx-1,y,1,44);}
      const ox=i?14:0;x.fillStyle=GREY;x.font=`500 12px ${SF}`;x.fillText(l,sx+ox,y+14);
      x.fillStyle=c||INK;let f=21;do{x.font=`600 ${f}px ${RD}`;f--;}while(x.measureText(v).width>cw-ox-8&&f>12);x.fillText(v,sx+ox,y+40);});
    y+=50;}
  // a note from your personal agent
  if(lines.length){y+=26;x.fillStyle=LINE;x.fillRect(P,y,W-2*P,1);y+=22;
    if(me)x.drawImage(me,P-5,y-5,50,50);
    x.fillStyle=INK;x.font=`600 15px ${SF}`;x.fillText(agName||"Your agent",P+52,y+18);
    x.fillStyle=GREY;x.font=`400 13px ${SF}`;x.fillText("Your personal agent",P+52,y+36);
    y+=44+12;x.fillStyle=BODY;x.font=`400 16.5px ${SF}`;lines.forEach((l,i)=>x.fillText(l,P,y+16+i*25));y+=lines.length*25;}
  // signature: the app, small
  const fy=H-P+4;x.fillStyle=LINE;x.fillRect(P,fy-34,W-2*P,1);
  if(egg)x.drawImage(egg,P-3,fy-22,26,26);x.fillStyle=INK;x.font=`700 14px ${RD}`;x.fillText("Yolkee",P+26,fy-4);
  x.textAlign="right";x.fillStyle=GREY;x.font=`400 11.5px ${SF}`;x.fillText("For information, not a diagnosis. Review with your doctor.",W-P,fy-4);x.textAlign="left";
  title=title||eyebrow||"Health";
  const png=await new Promise(ok=>cv.toBlob(ok,"image/png")), jpg=await new Promise(ok=>cv.toBlob(ok,"image/jpeg",.92));
  const pdf=pdfFromJpeg(new Uint8Array(await jpg.arrayBuffer()),cv.width,cv.height), base=title.replace(/[^\w ]+/g,"").trim().replace(/\s+/g,"-")||"Health";
  const send=async(blob,fn)=>{const f=new File([blob],fn,{type:blob.type});
    try{if(navigator.canShare?.({files:[f]})){await navigator.share({files:[f],title});return;}}catch(e){if(e.name==="AbortError")return;}
    const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download=fn;document.body.append(a);a.click();a.remove();};
  const src=URL.createObjectURL(png);
  sheet({title:"Share",left:"Done",body:`<div class="shr"><img src="${src}" alt=""><div class="shr-b"><button class="hs-go" id="shImg">Share Image</button><button class="hs-go alt" id="shPdf">Share PDF</button></div></div>`,
    onOpen:el=>{el.querySelector("#shImg").onclick=()=>send(png,base+".png");el.querySelector("#shPdf").onclick=()=>send(pdf,base+".pdf");}});
}
function pdfFromJpeg(jpg,w,h){   // one page, the report as an image, sized to US Letter width
  const pw=612, ph=Math.round(h*pw/w), enc=new TextEncoder(), parts=[], off=[];let len=0;
  const push=b=>{b=typeof b==="string"?enc.encode(b):b;parts.push(b);len+=b.length;};
  const obj=(n,f)=>{off[n]=len;push(`${n} 0 obj\n`);f();push("\nendobj\n");};
  push("%PDF-1.4\n");
  obj(1,()=>push("<< /Type /Catalog /Pages 2 0 R >>"));
  obj(2,()=>push("<< /Type /Pages /Kids [3 0 R] /Count 1 >>"));
  obj(3,()=>push(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${pw} ${ph}] /Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>`));
  obj(4,()=>{push(`<< /Type /XObject /Subtype /Image /Width ${w} /Height ${h} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${jpg.length} >>\nstream\n`);push(jpg);push("\nendstream");});
  const cs=`q ${pw} 0 0 ${ph} 0 0 cm /Im0 Do Q`;
  obj(5,()=>push(`<< /Length ${cs.length} >>\nstream\n${cs}\nendstream`));
  const xr=len;push(`xref\n0 6\n0000000000 65535 f \n${[1,2,3,4,5].map(n=>String(off[n]).padStart(10,"0")+" 00000 n \n").join("")}trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n${xr}\n%%EOF\n`);
  return new Blob(parts,{type:"application/pdf"});
}
// The assistant's take, in its own voice. Worked out from the numbers on this device (instant, free); careful wording,
// never a diagnosis.
const byDate=L=>(L||[]).slice().sort((a,b)=>String(a.date).localeCompare(String(b.date)));   // oldest → newest
function labHeadline(r){const P=byDate(r.points).filter(p=>!isNaN(parseFloat(p.value))), n=P.length; if(!n)return [r.name];
  const a=P[0], z=P[n-1], yr=d=>String(d).slice(0,4), pc=n>1?Math.round((parseFloat(z.value)-parseFloat(a.value))/Math.abs(parseFloat(a.value)||1)*100):0;
  const l1=n<2?`${r.name}: ${z.value}${z.unit||r.unit?" "+(z.unit||r.unit):""}.`:Math.abs(pc)<3?`Steady since ${yr(a.date)}.`:`${pc<0?"Down":"Up"} ${Math.abs(pc)}% since ${yr(a.date)}.`;
  const bad=BADF(z.flag), was=P.some(p=>BADF(p.flag)), toward=n>1&&(z.flag==="high"?pc<0:z.flag==="low"?pc>0:false);
  const l2=!r.range?"Watching the trend.":!bad&&was?"Back in the healthy range.":!bad?"Right in the healthy range.":toward?"Heading the right way.":`${z.flag==="low"?"Below":"Above"} the healthy range.`;
  return [l1,l2];}
const BADF=f=>["high","low","abnormal"].includes(f);
function labAdvice(r){
  const P=byDate(r.points).filter(p=>p.value!=null&&p.value!==""), n=P.length; if(!n)return "";
  const a=P[0], z=P[n-1], u=r.unit||z.unit||"", num=v=>parseFloat(String(v)), rg=r.range?` (${r.range}${u&&/\d$/.test(r.range)?" "+u:""})`:"";
  const yr=d=>String(d).slice(0,4);
  let t=n>1?`Your ${r.name} went from ${a.value} to ${z.value} ${u} between ${yr(a.date)} and ${yr(z.date)}.`
          :`Your ${r.name} was ${z.value} ${u} on ${hDate(z.date)}.`;
  const toward=n>1&&!isNaN(num(a.value))&&(z.flag==="high"?num(z.value)<num(a.value):num(z.value)>num(a.value));
  if(!r.range) t+=" There's no single standard range for this one, so the direction over time matters more than any one number.";
  else if(!BADF(z.flag)&&P.some(p=>BADF(p.flag))) t+=` It's back in the normal range${rg} now, so whatever you changed is working. Keep it up, and let’s recheck at your next physical.`;
  else if(!BADF(z.flag)) t+=` It has stayed in the normal range${rg}. Nothing to change; checking about once a year is plenty.`;
  else if(toward) t+=` It's still ${z.flag==="low"?"below":"above"} the normal range${rg}, but moving the right way. Keep going, and ask your doctor when to recheck.`;
  else t+=` It's ${z.flag==="low"?"below":z.flag==="high"?"above":"outside"} the normal range${rg}. Worth bringing up with your doctor, who can say whether lifestyle changes or treatment make sense for you.`;
  return t;
}
const HTIP={steps:"a 10-minute walk after meals adds up fast",distance:"a short daily walk helps",exercise:"aim for about 150 active minutes a week",sleep:"a regular bedtime and less screen time late at night",
  resting:"regular cardio and steady sleep usually bring it down",hrv:"good sleep, less late alcohol and easy cardio help",vo2:"two or three brisk cardio sessions a week raise it",walkspeed:"brisk walks help",
  flights:"taking the stairs when you can",stand:"getting up for a minute every hour",mindful:"a few minutes of quiet breathing a day",oxygen:"if it stays low, mention it to your doctor"};
function metricAdvice(k,D){
  const P=(D.points||[]).filter(p=>p.value!=null); if(P.length<7)return "";
  const day=p=>new Date(p.day+"T12:00").getTime(), end=Date.now(), DAY=864e5, avg=L=>L.length?L.reduce((s,p)=>s+ +p.value,0)/L.length:null;
  const rec=P.filter(p=>day(p)>=end-90*DAY), usual=P.filter(p=>day(p)>=end-1095*DAY&&day(p)<end-365*DAY), prev=P.filter(p=>day(p)>=end-180*DAY&&day(p)<end-90*DAY);
  const f=v=>hmFmt(k,v,D.unit).replace(/<[^>]+>/g," ").replace(/\s+/g," ").trim();
  if(rec.length<3)return `I don't have enough of your recent ${D.label.toLowerCase()} yet. Keep it syncing and I'll compare it with your usual.`;
  const now=avg(rec), base=usual.length>=30?avg(usual):prev.length>=10?avg(prev):null, what=usual.length>=30?"your usual":"the 3 months before";
  let t=`Over the last 3 months your ${D.label.toLowerCase()} averaged ${f(now)}`;
  if(base==null)return t+". Once there's more history I'll compare it with your usual.";
  const ch=(now-base)/Math.abs(base||1)*100, dir=Math.abs(ch)<3?0:Math.sign(ch), good=(HBETTER[k]||0)*dir;
  t+=dir?`, ${dir>0?"up":"down"} ${Math.abs(Math.round(ch))}% from ${what} (${f(base)}).`:`, about the same as ${what} (${f(base)}).`;
  t+=good>0?" That's moving the right way. Keep it up.":good<0?` That's the wrong way. One small thing to try: ${HTIP[k]||"talk it over with your doctor if it keeps going"}.`:dir?"":" Nice and steady.";
  return t;
}
function areaAdvice(x){const a=x.a;if(!a)return "";
  const M=(a.metrics||[]).filter(m=>m.usual!=null&&m.change!=null), worst=M.slice().sort((p,q)=>p.change-q.change)[0], best=M.slice().sort((p,q)=>q.change-p.change)[0];
  const say=m=>m.note&&/lately/.test(m.note)?m.note.replace(/^(\S)/,c=>c):"";
  const st={"Great":"is in great shape","Good":"is in good shape","Fair":"is fair","Needs attention":"needs some attention"}[a.status]||"is "+String(a.status).toLowerCase();
  let t=`Comparing your last 3 months with your usual, your ${x.label.toLowerCase()} ${st} (${a.score}/100).`;
  if(worst&&worst.change<-3){t+=` ${worst.label}: ${say(worst)}.`;
    t+=HTIP[worst.key]?` One small thing to try: ${HTIP[worst.key]}.`:" Worth keeping an eye on.";
    if(best&&best!==worst&&best.change>3)t+=` On the bright side, ${best.label.toLowerCase()} is better than usual (${say(best)}).`;}
  else if(best&&best.change>3)t+=` ${best.label} is better than usual: ${say(best)}. Whatever you've been doing is working.`;
  else t+=" Everything is close to your usual, which is good.";
  return t;
}
function historySheet(r,fmtD){   // one trend per test; tap a point to see when and where it was measured
  const pts=r.points, chart=hxChart(pts,r.range), S=hxSeries(pts), L=r.latest;
  const tell=p=>`<b class="hx-v ${p.flag}">${esc(p.value)} <small>${esc(p.unit||"")}</small></b><span>${esc(hDate(p.date))}${(p.sources||[]).length?" · "+esc(p.sources.join(", ")):""}</span>`;
  sheet({title:"",left:"Done",share:el=>{const P=byDate(r.points), yr=d=>String(d).slice(0,4);
      shareReport({eyebrow:r.name,headline:labHeadline(r),svg:el.querySelector("svg.hx-chart"),color:"#ff7a45",
        hero:{value:L.value,unit:L.unit||r.unit||"",pill:r.range?`Normal ${r.range}`:"",bad:BADF(L.flag),caption:`Latest · ${hDate(L.date)}`},
        stats:P.length>1?[["First",`${P[0].value}`],["Tests",String(P.length)],["Period",yr(P[0].date)===yr(P[P.length-1].date)?yr(P[0].date):`${yr(P[0].date)}–${yr(P[P.length-1].date)}`]]:[],
        advice:labAdvice(r)});},
    onOpen:el=>{el.classList.add("pg-sheet");
      const tip=el.querySelector("#hxTip");
      el.querySelectorAll("[data-pt]").forEach(c=>c.onclick=()=>{const p=S[+c.dataset.pt];if(!p)return;tip.innerHTML=tell(p);tip.classList.add("on");
        el.querySelectorAll(".hx-pt").forEach(x=>x.classList.toggle("on",x===c));});
      el.querySelector("#hxAsk").onclick=()=>{el.querySelector(".navbtn.l")?.click();
        healthAllowed(()=>askChat(`Explain my ${r.name} results over time (${pts.map(p=>p.date+": "+p.value+" "+(p.unit||"")).join("; ")}) simply, and what I could ask my doctor.`));};},
    body:`<div class="pg"><div class="pg-top"><h1 class="pg-title" style="margin:0">${esc(r.name)}</h1>
        <p class="hx-big"><span class="hx-v ${L.flag}">${esc(L.value)}<small>${esc(L.unit||r.unit||"")}</small></span>${r.range?`<em>Normal ${esc(r.range)}</em>`:""}</p></div>
      ${chart||""}
      <div class="hx-tip ${chart?"":"on"}" id="hxTip">${chart?`<span>Tap a point for date and source</span>`:tell(L)}</div>
      <button class="hs-go" id="hxAsk" style="margin-top:22px">Ask ${esc(name())}</button></div>`});
}
function secH(title,edit,extra){   // the one section header: bold title, optional Edit (or another action) on the right
  return `<div class="ed-h"><h3>${esc(title)}</h3>${edit?`<button class="ed-btn" data-edit="${edit}">Edit</button>`:extra||""}</div>`;}
// What each ⊖ removes, what the confirm says, and what to reload. One flow for the whole app.
const REMOVERS={
  rec:{verb:"Delete",msg:n=>`Delete “${n}”? It's removed from Yolkee, your Health Records folder and the Excel file.`,go:id=>del("/api/health/records/"+id)},
  portal:{verb:"Remove",msg:n=>`Remove ${n}? Nothing changes at ${n}; Yolkee just stops reading it. What's already saved stays.`,go:id=>del("/api/health/portals/"+encodeURIComponent(id))},
  app:{verb:"Disconnect",msg:n=>`Disconnect ${n}? Numbers already saved stay.`,go:id=>post(`/api/health/wearables/${id}/disconnect`,{})},
  claim:{verb:"Delete",msg:n=>`Delete the claim from ${n}? This only removes it from Yolkee.`,go:id=>del("/api/insurance/claim/"+id)},
  plan:{verb:"Remove",msg:n=>`Remove your ${n} card from Yolkee? Nothing changes with your insurer.`,go:id=>del("/api/insurance/plan/"+id)},
  vaccine:{verb:"Delete",msg:n=>`Delete this ${n} dose?`,go:id=>{const [nm,dt]=id.split("~");return post("/api/health/dated",{kind:"immunizations",remove:{name:nm,date:dt}});}},
  treatment:{verb:"Delete",msg:n=>`Delete ${n}?`,go:id=>{const [nm,dt]=id.split("~");return post("/api/health/dated",{kind:"procedures",remove:{name:nm,date:dt}});}},
  med:{verb:"Delete",msg:n=>`Delete ${n} from your medications?`,go:id=>post("/api/health/medications",{remove:id})},
  note:{verb:"Delete",msg:n=>`Delete “${n}”? Its recording and notes are removed from your Mac.`,go:id=>del("/api/notebook/"+encodeURIComponent(id))},
  rss:{verb:"Remove",msg:n=>`Remove ${n} from your sources?`,go:id=>post("/api/news/sources",{remove:decodeURIComponent(id)})},
  trip:{verb:"Delete",msg:n=>`Delete the trip “${n}”? Nothing changes with your bookings.`,go:id=>del("/api/travel/"+id)},
  post:{verb:"Remove",msg:n=>`Remove “${n}”? If it's yours, friends see it as done.`,go:async id=>{const p=(FRD?.board||[]).find(x=>x.pid===id);
    if(p&&p.mine&&p.open)await post(`/api/friends/post/${id}/close`,{}).catch(()=>{});return post(`/api/friends/post/${id}/remove`,{});}},
  goal:{verb:"Delete",msg:n=>`Delete the goal “${n}” and its steps?`,go:id=>del("/api/goals/"+id)},
  order:{verb:"Remove",msg:n=>`Remove “${n}” from your orders? This doesn't cancel anything with the store.`,go:id=>del("/api/shopping/order/"+id)},
  meal:{verb:"Delete",msg:n=>`Delete this meal?`,go:id=>del("/api/health/meals/"+id)},
};
function reloadTab(){const t=tab();memDrop("/api/health");memDrop("/api/notebook");memDrop("/api/goals");if(t==="notes")return loadNotes();if(t==="goals")return loadGoals();if(t==="friends")return loadFriends();if(t==="travel")return loadTravel();if(t==="news")return loadNews(true);(t==="health"?loadHealth:t==="shopping"&&typeof loadShopping==="function"?loadShopping:()=>{})();}
function askRemove(k,id,nm,after){const R=REMOVERS[k];if(!R)return;
  actionSheet({message:R.msg(nm),actions:[{label:R.verb,style:"destructive",fn:async()=>{try{await R.go(id);(after||reloadTab)();}catch(err){toast(err.message);}}},{label:"Cancel",style:"cancel"}]});}
document.addEventListener("click",e=>{
  const ed=e.target.closest("[data-edit]");
  if(ed){e.preventDefault();const on=!ed.classList.contains("on");ed.classList.toggle("on",on);ed.textContent=on?"Done":"Edit";
    const root=ed.closest(".view,#layer,body");root.querySelectorAll(`[data-edl="${ed.dataset.edit}"]`).forEach(l=>l.classList.toggle("editing",on));return;}
  const rm=e.target.closest("[data-rm]");
  if(rm&&REMOVERS[(rm.dataset.rm||"").split("|")[0]]&&rm.dataset.rm.includes("|")){e.preventDefault();e.stopPropagation();const [k,id,nm]=rm.dataset.rm.split("|");askRemove(k,id,nm);}
},true);
const ED_I='<svg viewBox="0 0 22 22"><circle cx="11" cy="11" r="10" fill="#ff3b30"/><path d="M6.5 11h9" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/></svg>';
function edRow(rm,html){const [k]=rm.split("|");   // wrap a row so it swipes left to remove, and Edit can show a red ⊖ in front of it
  return `<div class="swipe ed-sw" data-swrm="${rm}"><div class="front ed-wrap ed-row"><button class="ed-rm" data-rm="${rm}" aria-label="Delete">${ED_I}</button>${html}</div><button class="del">${REMOVERS[k]?.verb||"Delete"}</button></div>`;}
// these rows are drawn in many places, so each one learns to swipe the first time a finger (or right-click) lands on it
["touchstart","contextmenu"].forEach(ev=>document.addEventListener(ev,e=>{const w=e.target.closest?.(".swipe[data-swrm]:not([data-swon])");if(!w)return;
  w.dataset.swon="1";const [k,id,nm]=w.dataset.swrm.split("|"),R=REMOVERS[k];if(!R)return;
  swipeable(w,async()=>{try{await R.go(id);toast(R.verb==="Delete"?"Deleted":"Removed",true);reloadTab();}catch(err){toast(err.message);}},R.msg(nm));},{capture:true,passive:true}));
function recordSheet(r){
  if(!r)return;
  const fl=f=>f==="high"?`<i class="hv-f high">High</i>`:f==="low"?`<i class="hv-f low">Low</i>`:"";
  sheet({title:"",left:"Done",onOpen:(el,close)=>{el.classList.add("pg-sheet");
      el.querySelector("#rcAsk").onclick=()=>{close();healthAllowed(()=>askChat(r.read?`About my health report "${r.title}": explain it simply and tell me what to ask my doctor.`:`Read my health report "${r.title}", save the results, and tell me simply what matters.`));};
      const o=el.querySelector("#rcOpen"); if(o)o.onclick=()=>window.open(`/api/health/records/${r.id}/file`,"_blank","noopener");
      const fd=el.querySelector("#rcFinder"); if(fd)fd.onclick=()=>post("/api/health/finder",{id:r.id}).catch(e=>toast(e.message));
      el.querySelector("#rcDel").onclick=()=>askRemove("rec",r.id,r.title,()=>{close();reloadTab();});},
    body:`<div class="pg"><div class="pg-top"><div class="pg-eye">${I(DOC_I)}${esc(r.source==="upload"?"Report":r.source)}<b>${esc(hDate(r.date))}</b></div><h1 class="pg-title">${esc(r.title)}</h1>
        ${r.summary?`<p class="pg-lede" style="font-size:18px">${esc(r.summary)}</p>`:`<p class="pg-lede" style="font-size:18px;color:var(--label2)">Not read yet.</p>`}</div>
      ${r.values.length?`<div class="hv">${r.values.map(v=>`<div class="hv-row"><span class="hv-n">${esc(v.name)}${v.range?`<small>${esc(v.range)}</small>`:""}</span>
        <span class="hv-v ${v.flag}">${esc(v.value)} <small>${esc(v.unit)}</small>${fl(v.flag)}</span></div>`).join("")}</div>`:""}
      <button class="hs-go" id="rcAsk" style="margin-top:22px">Ask ${esc(name())}</button>
      ${r.file||(r.exported&&!IS_PHONE)?`<div class="hs-more">${r.file?`<button id="rcOpen">Open File</button>`:""}${r.file&&r.exported&&!IS_PHONE?`<span>·</span>`:""}${r.exported&&!IS_PHONE?`<button id="rcFinder">Show in Finder</button>`:""}</div>`:""}<button class="rm-go" id="rcDel">Delete Report</button></div>`});
}
function wearSheet(w){   // Oura / WHOOP / Withings: your own free developer app (copy three boxes in), paste its two keys back
  if(!w)return;
  const W=HR.wear||{}, redirect=W.redirect||"", site=redirect.replace(/\/connect\/callback$/,"");
  const box=(k,v)=>`<span class="hs-link"><span class="hs-k">${k}</span><code>${esc(v)}</code><button class="hs-copy" data-copy="${esc(v)}">Copy</button></span>`;
  sheet({title:"",left:"Cancel",onOpen:(el,close)=>{el.classList.add("pg-sheet");
      const dv=el.querySelector("#wDev");if(dv)dv.onclick=()=>window.open(w.dev,"_blank","noopener");
      el.querySelectorAll("[data-copy]").forEach(b=>b.onclick=async()=>{const v=b.dataset.copy;
        try{await navigator.clipboard.writeText(v);b.textContent="Copied";setTimeout(()=>b.textContent="Copy",1500);}catch{copySheet(v);}});
      const au=el.querySelector("#wAuto");
      const autoGo=async()=>{au.disabled=true;au.textContent="Opening…";   // straight to the chat: it connects to Chrome there, and you watch it work
        try{const j=await post(`/api/health/wearables/${w.id}/auto`,{});close();setChat(j.chat_id);nav("#/chat/"+j.chat_id);}
        catch(e){au.disabled=false;au.textContent="Set It Up for Me";const n=el.querySelector("#wAutoMsg");if(n)n.textContent=e.message;}};
      if(au)au.onclick=autoGo;
      const id=el.querySelector("#wId"), sec=el.querySelector("#wSec"), go=el.querySelector("#wGo"), msg=el.querySelector("#wMsg");
      if(!id)return;
      id.addEventListener("paste",e=>{   // both keys copied at once (or the whole page): put each in its box
        const t=(e.clipboardData||window.clipboardData)?.getData("text")||"";
        const k=t.match(/[A-Za-z0-9._~-]{16,}/g)||[];
        if(k.length>=2){e.preventDefault();id.value=k[0];sec.value=k[1];}});
      go.onclick=async()=>{msg.textContent="";go.disabled=true;
        try{if(id.value.trim()||sec.value.trim()||!w.has_app)await post(`/api/health/wearables/${w.id}/app`,{client_id:id.value.trim(),client_secret:sec.value.trim()});
          const j=await post(`/api/health/wearables/${w.id}/start`,{});close();
          const t=window.open(j.url,"_blank","noopener");if(!t)location.href=j.url;}
        catch(e){msg.textContent=e.message;go.disabled=false;}};},
    body:`<div class="hs"><div class="hs-hero">${siteBadge(w.icon,76,w.name)}<h1>Connect ${esc(w.name)}</h1><p>Read-only · about 2 minutes</p></div>
      ${redirect&&w.auto&&!w.has_app?`<div class="hs-card"><button class="hs-go" id="wAuto">Set It Up for Me</button>
        <p class="hs-note" id="wAutoMsg" style="margin:10px 0 0">In your Chrome. You can watch in Chat.</p></div>
      <details class="hs-fold"><summary>Set up by hand</summary>`:""}
      ${redirect?`<div class="hs-card"><ol class="hs-steps">
        <li><b>Open ${esc(w.name)} for developers</b><small>${esc(w.create)}. <button class="linkbtn" id="wDev">Open</button></small></li>
        <li><b>Fill in the form</b><small>Copy each box in
          ${box("Name","My Yolkee")}${box("About",`Reads my own ${w.name} data into my personal assistant`)}${box("Redirect",redirect)}${box("Web pages",site)}
          <span style="display:block;margin-top:8px">Put Web pages in all three address boxes (website, privacy policy, terms of service). ${esc(w.scopes)}, then Save.</span></small></li>
        <li><b>Paste the two keys</b><small>
          <input class="inp w-inp" id="wId" placeholder="${w.has_app?"Client ID (saved)":"Client ID"}" autocomplete="off" autocapitalize="off" spellcheck="false">
          <input class="inp w-inp" id="wSec" type="password" placeholder="${w.has_app?"Client Secret (saved)":"Client Secret"}" autocomplete="off"></small></li></ol>
        <button class="hs-go" id="wGo">Connect ${esc(w.name)}</button><p class="hs-note" id="wMsg" style="margin:10px 0 0;color:var(--red,#ff3b30)"></p></div>
      ${w.auto&&!w.has_app?"</details>":""}
      <div class="hs-more"><span>Keys stay on your Mac</span></div>`
      :`<div class="hs-card"><p style="margin:0 0 14px">${esc(w.name)} sends you back to Yolkee through your private link, so turn that on first.</p>
        <button class="hs-go" onclick="(fixFor('private link is off')||{fn(){}}).fn()">Set Up Private Link</button></div>`}</div>`});
}
function wearMenu(w){   // a connected ring or band: sync, sign in again, or disconnect
  actionSheet({title:w.name,message:w.error||(w.synced?`Synced ${ago(w.synced)} ago`:""),actions:[
    {label:"Sync Now",fn:async()=>{try{const j=await post(`/api/health/wearables/${w.id}/sync`,{});toast(`${j.weeks} week${j.weeks===1?"":"s"} updated`,true);loadHealth();}catch(e){toast(e.message);}}},
    {label:"Sign In Again",fn:()=>wearSheet(w)},
    {label:"Disconnect",style:"destructive",fn:async()=>{try{await post(`/api/health/wearables/${w.id}/disconnect`,{});}catch(e){toast(e.message);}loadHealth();}},
    {label:"Cancel",style:"cancel"}]});
}
function portalSheet(){
  const known=HR.known||[];
  sheet({title:"Hospitals & Labs",left:"Cancel",body:`<div class="section" style="margin-top:14px"><div class="list">
      ${known.map((k,i)=>`<button class="row tap" data-kp="${i}"><span class="hr-site">${k.url||k.icon?siteBadge(k.icon||brandOf(k.url),30,k.name):`<span class="icon hr-doc">${I(DOC_I)}</span>`}</span><span class="txt"><b>${esc(k.name)}</b>${k.note?`<small>${esc(k.note)}</small>`:""}</span>${CHEV}</button>`).join("")}
      <button class="row tap" data-kp="other"><span class="txt"><b>Other…</b></span>${CHEV}</button></div></div>
      <p class="foot" style="text-align:center">Read only.</p>`,
    onOpen:(el,close)=>el.querySelectorAll("[data-kp]").forEach(b=>b.onclick=()=>{const k=b.dataset.kp==="other"?{name:"",url:""}:known[+b.dataset.kp];close();
      if(k.url)return connectPortal(k.name,k.url,"clinic",k.icon);
      setTimeout(()=>sheet({title:k.name||"Other",right:"Next",body:`<div class="section" style="margin-top:14px"><div class="list" style="padding:0 16px">
          ${k.name?"":`<input class="inp" id="ptName" placeholder="Name, e.g. Boston Children's"><div style="border-top:.5px solid var(--sep)"></div>`}
          <input class="inp" id="ptUrl" inputmode="url" autocapitalize="off" spellcheck="false" placeholder="${k.name==="MyChart"?"mychart.yourhospital.org":"website address"}"></div></div>`,
        onOpen:sh=>setTimeout(()=>sh.querySelector(k.name?"#ptUrl":"#ptName").focus(),100),
        onRight:sh=>{let u=sh.querySelector("#ptUrl").value.trim();if(!u)return false;if(!/^https?:\/\//.test(u))u="https://"+u;u=u.replace(/^http:/,"https:");
          const n=k.name||sh.querySelector("#ptName").value.trim()||u.split("/")[2];setTimeout(()=>connectPortal(n,u),300);}}),320);})});
}
function connectPortal(nm,url,kind,icon){   // sign in first; the account appears (and syncs) only once that worked
  healthAllowed(()=>{const host=(url.split("/")[2]||"").replace(/^www\./,"");
    loginFlow(host,nm,url,async viaChrome=>{try{const j=await post("/api/health/portals",{name:nm,url,kind:kind||"clinic",icon:icon||"",signed_in:!viaChrome});
      const s=await post("/api/health/sync",{site:j.portal.site});if(s.chat)return nav("#/chat/"+s.chat);
      toast(`${name()} is bringing in your ${nm} records`,true);}catch(e){toast(e.message);}loadHealth();});});
}
function appleHealthSheet(){
  let url="";
  api("/api/health/setup").then(j=>{url=j.url||"";}).catch(()=>{});
  const handSheet=()=>sheet({title:"Build by Hand",left:"Done",body:guide({steps:[["New Shortcut","Shortcuts → + → name it Yolkee Health"],["Find Health Samples ×4","Steps · Resting Heart Rate · Sleep (today) · Weight (latest, limit 1)"],["Get Contents of URL","The link below · POST · JSON with steps, resting, sleep, weight"],["Run it every night","Automation · Time of Day · 9 PM · Run Immediately"]],
      extra:hsLink(url,"health","hCopy")}),
    onOpen:sh=>{(sh.querySelector("#hCopy")||{}).onclick=async()=>{if(!url)return;try{await navigator.clipboard.writeText(url);toast("Copied",true);}catch{copySheet(url);}};}});
  // Mac: ① add the Shortcut here (iCloud brings it to the iPhone), ② scan, tap Allow. iPhone: the two-tap page.
  sheet({title:"",left:"Done",onOpen:async el=>{el.classList.add("pg-sheet");
      el.querySelector("#hHand").onclick=handSheet;
      el.querySelector("#hNew").onclick=()=>actionSheet({message:"The old link stops working. Paste the new one into your Shortcut.",actions:[{label:"Make a New Link",style:"destructive",fn:async()=>{try{const j=await withFace(f=>post("/api/health/new-link",f));url=j.url;toast("New link ready.",true);}catch(er){toast(er.message);}}},{label:"Cancel",style:"cancel"}]});
      const box=el.querySelector("#hQR"), go=el.querySelector("#hAdd"), add=el.querySelector("#hMacAdd"), alt=el.querySelector("#hAlt");
      let j=null, full=false;
      const qr=()=>{if(box&&j&&!IS_PHONE)box.innerHTML=`<div class="qr-box">${full?j.qr:(j.qr_run||j.qr)}</div>`;};
      const load=async()=>{if(box)box.innerHTML=`<div class="qr-box qr-wait">${yolkee(40,"typing")}</div>`;
        try{j=await post("/api/health/shortcut",{});qr();}
        catch(err){if(box){box.innerHTML=`<div class="hq-fail"><p class="hq-err">${esc(err.message)}</p><button class="pill-btn" id="hRetry">Try Again</button></div>`;
          box.querySelector("#hRetry").onclick=load;}else toast(err.message);}};
      if(add)add.onclick=async()=>{add.disabled=true;add.textContent="Opening Shortcuts…";
        try{await post("/api/health/shortcut/mac",{});add.textContent="Click Add Shortcut on your Mac";add.classList.add("done");}
        catch(e){toast(e.message);add.disabled=false;add.textContent="Add to Shortcuts";}};
      if(alt)alt.onclick=()=>{full=!full;alt.textContent=full?"Added it on the Mac":"Add it on the iPhone instead";
        el.querySelector("#hStep2").textContent=full?"Scan, then tap 1 and 2 on the iPhone":"Scan with your iPhone, tap Allow";qr();};
      await load();
      if(go)go.onclick=()=>{if(j)location.href=j.full||j.url;};
      const sn=el.querySelector("#hSyncNow"); if(sn)sn.onclick=runHealthShortcut;},
    body:`<div class="hs"><div class="hs-hero"><span class="hs-app fillheart" style="background:var(--app-white);color:#ff2d55">${I(HEART_I)}</span>
        <h1>Apple Health</h1><p>${IS_PHONE?"Two taps on this iPhone.":"Two steps, about a minute."}</p></div>
      ${IS_PHONE?`<div style="padding:0 4px"><button class="hs-go" id="hSyncNow">Sync Now</button><div class="hs-more"><button id="hAdd">Not added yet? Set up</button></div></div>`:`
      <div class="hs-card hq-card"><div class="hq-row"><i>1</i><div><b>Add the Shortcut on this Mac</b><small>iCloud puts it on your iPhone</small></div></div>
        <button class="hs-go" id="hMacAdd">Add to Shortcuts</button>
        <div class="hq-row" style="margin-top:22px"><i>2</i><div><b id="hStep2">Scan with your iPhone, tap Allow</b><small>Sends today's numbers to Yolkee</small></div></div>
        <div class="hq" id="hQR"><div class="qr-box qr-wait">${yolkee(40,"typing")}</div></div></div>`}
      <div class="hs-more">${IS_PHONE?"":`<button id="hAlt">Add it on the iPhone instead</button><span>·</span>`}<button id="hHand">Build by hand</button><span>·</span><button id="hNew">New link</button></div></div>`});
}
/* ---------- Money: balances, bills, spending and investments through Plaid (read-only) ---------- */
const usd=(n,sign)=>{if(n==null||isNaN(n))return "—";const v=Math.abs(+n).toLocaleString("en-US",{style:"currency",currency:"USD"});return sign&&n<0?"+"+v:v;};
async function loadMoney(sync){
  const el=$("#v-money");
  if(!el.innerHTML) el.innerHTML=`<div class="large">Finance</div><div class="empty" style="padding:60px 0">${yolkee(50,"typing")}</div>`;
  if(!sync){TX.month="";}
  const sp=spendingLoad(S.spendMonth).catch(()=>null), subs=apiFast("/api/money/subscriptions").catch(()=>null);
  let d; try{d=await (sync?post("/api/money/sync",{}):apiFast("/api/money",()=>{if(tab()==="money")loadMoney();}));}catch(e){el.innerHTML=`${failHTML(e)}`;failBind(el,()=>loadMoney());return;}
  d={...d,upcoming:d.upcoming||[],holdings:d.holdings||[],banks:d.banks||[],totals:d.totals||{}};   // a part missing: an empty part, never a blank page
  if(sync){memDrop("/api/money/");TX.month="";}
  const sr=d.ready?await (sync?spendingLoad(S.spendMonth).catch(()=>null):sp):null;
  const subsD=d.ready?await subs:null;
  if(tab()!=="money") return;
  if(!d.ready){el.innerHTML=`<div class="large">Finance</div><div class="mac-off">${yolkee(90,"happy")}<h2>Connect your banks</h2>
      <p class="mac-sub">Read-only. Never moves money.</p>
      <button class="btn-wide" id="plKeys">Get Started</button></div>`;$("#plKeys").onclick=()=>plaidKeysSheet();return;}
  const today=new Date(new Date().toDateString());
  const days=s=>Math.round((new Date(s+"T00:00")-today)/864e5);
  const secret=v=>`<span class="secret" role="button" aria-label="Show amount"><i>••••••</i><em>${usd(v)}</em></span>`;
  const group=(t,label)=>{const a=d.accounts.filter(x=>x.type===t);return a.length?`<div class="section"><h3>${label}</h3><div class="list">${a.map(x=>`<div class="row"><span class="txt"><b>${esc(x.name)}</b><small>${esc(x.subtype||x.type)}${x.mask?" ••"+esc(x.mask):""}</small></span><span class="val" style="color:var(--label)">${secret(x.current)}</span></div>`).join("")}</div></div>`:"";};
  el.classList.remove("show");
  const ms=(d.month_spend||[]).slice().sort((x,y)=>y.total-x.total), soon=(d.upcoming||[]).filter(b=>{const n=days(b.due);return n>=0&&n<=3;});
  const top=ms[0]&&(ms[0].name||ms[0].category);
  const mline=soon.length?`${esc(soon[0].account)} bill due ${days(soon[0].due)===0?"today":days(soon[0].due)===1?"tomorrow":`in ${days(soon[0].due)} days`}`
    :d.month_total?`${usd(d.month_total)} this month${top?` · mostly ${esc(top)}`:""}`:"";
  el.innerHTML=`<div class="large">Finance${pageNote(mline,top&&!soon.length?{label:"Why?",fn:()=>askChat(`Why did I spend ${usd(ms[0].total)} on ${top} this month? Compare with last month and tell me what changed, in a few lines.`,"Why?")}:null)}</div>
    ${(d.flags||[]).length?`<div class="section"><h3>Was this you?</h3><div class="list">${d.flags.map(f=>`<div class="row mflag" data-flag="${esc(f.tx)}"><span class="txt"><b>${esc(f.merchant)} · ${usd(f.amount)}</b><small>${new Date(f.date+"T12:00").toLocaleDateString("en-US",{month:"short",day:"numeric"})} · ${esc(f.account)}${f.mask?" ••"+esc(f.mask):""}</small><small style="color:var(--orange)">${esc(f.reason)}</small>
        <span class="mflag-a"><button class="pill-btn" data-ans="not_me" style="color:var(--red)">Not Me</button><button class="pill-btn fill" data-ans="ok">It Was Me</button></span></span></div>`).join("")}</div></div>`:""}
    <div id="spendBox"></div>
    <div id="txBox"></div>
    <div id="spendMore"></div>
    <div id="subsBox"></div>
    ${d.upcoming.length?`<div class="section"><h3>Bills</h3><div class="list">${d.upcoming.map(b=>{const n=days(b.due);return `<div class="row"><span class="txt"><b>${esc(b.account)}${b.mask?" ••"+esc(b.mask):""}</b><small style="${n<=3&&n>=0?"color:var(--red)":""}">Due ${new Date(b.due+"T12:00").toLocaleDateString("en-US",{month:"short",day:"numeric"})}${n>=0&&n<=14?` · in ${n} day${n===1?"":"s"}`:""}</small></span><span class="val" style="text-align:right;color:var(--label)">${usd(b.minimum)}<small style="display:block;color:var(--label2)">of ${usd(b.statement)}</small></span></div>`;}).join("")}</div></div>`:""}
    <div class="section"><h3 class="bal-h">Balances <button class="bal-eye" id="balEye">Show</button></h3><div class="list">
      <div class="row"><span class="txt"><b>Cash</b></span><span class="val" style="color:var(--label)">${secret(d.totals.cash)}</span></div>
      <div class="row"><span class="txt"><b>Cards & loans</b></span><span class="val" style="color:var(--label)">${secret(d.totals.owed)}</span></div>
      ${d.totals.invest?`<div class="row"><span class="txt"><b>Investments</b></span><span class="val" style="color:var(--label)">${secret(d.totals.invest)}</span></div>`:""}
    </div></div>
    ${group("depository","Cash")}${group("credit","Credit cards")}${group("loan","Loans")}${group("investment","Investments")}
    ${d.holdings.length?`<details class="section mfold" open><summary><h3 style="display:inline">Holdings</h3></summary><div class="list">${d.holdings.map(h=>`<div class="row"><span class="txt"><b>${esc(h.ticker||h.name)}</b><small>${esc(h.name)}</small></span><span class="val" style="color:var(--label)">${secret(h.value)}</span></div>`).join("")}</div></details>`:""}
    <div class="section"><h3>Banks</h3><div class="list">
      ${d.banks.map(b=>`<button class="row tap" data-bank="${esc(b.item)}"><span class="txt"><b>${esc(b.institution)}</b><small style="${b.status!=="ok"?"color:var(--red)":""}">${b.status==="relink"?"Sign in again":b.status==="error"?esc(b.error||"Couldn't update"):b.synced?"Updated "+when(b.synced):"Updating…"}</small></span>${CHEV}</button>`).join("")}
      <button class="row tap" id="plAdd"><span class="txt"><b style="color:var(--tint)">Connect a Bank or Card</b></span></button>
      <button class="row tap" id="plKeys"><span class="txt"><b>Plaid Keys</b></span><span class="val">Saved ✓</span>${CHEV}</button>
    </div></div>`;
  $("#plAdd").onclick=()=>plaidLink();
  const showMoney=on=>{el.classList.toggle("show",on);const b=$("#balEye");if(b)b.textContent=on?"Hide":"Show";};
  $("#balEye").onclick=()=>showMoney(!el.classList.contains("show"));
  el.querySelectorAll(".secret").forEach(x=>x.onclick=()=>showMoney(!el.classList.contains("show")));
  el.querySelectorAll("[data-flag]").forEach(r=>r.querySelectorAll("[data-ans]").forEach(b=>b.onclick=async()=>{
    try{const j=await post("/api/money/flags/"+encodeURIComponent(r.dataset.flag),{answer:b.dataset.ans});
      if(b.dataset.ans==="ok"){toast(j.message||"Thanks",true);r.remove();}else actionSheet({title:"Not you?",message:j.message,actions:[{label:"OK",style:"cancel"}]});loadState();}
    catch(e){toast(e.message);}}));
  if(sr) paintSpending(sr,S.spendMonth); else spending(S.spendMonth);
  loadSubs(subsD);
  $("#plKeys").onclick=()=>plaidKeysSheet(true);
  el.querySelectorAll("[data-bank]").forEach(b=>b.onclick=()=>{const bk=d.banks.find(x=>x.item===b.dataset.bank);
    actionSheet({title:bk.institution,
      actions:[...(bk.status!=="ok"?[{label:"Try Again",fn:()=>loadMoney(true)},{label:"Sign In Again",fn:()=>plaidLink()}]:[]),
      {label:"Disconnect",style:"destructive",fn:async()=>{try{await del("/api/money/banks/"+encodeURIComponent(bk.item));}catch(e){toast(e.message);}loadMoney();}},{label:"Cancel",style:"cancel"}]});});
}
const PAL=["#ff9f0a","#30b0c7","#5e5ce6","#ff375f","#34c759","#ffd60a","#64d2ff","#bf5af2","#ac8e68","#8e8e93"];
function donut(cats,total){
  const R=54,C=2*Math.PI*R;let off=0;
  const segs=cats.slice(0,9).map((c,i)=>{const len=c.total/total*C;const s=`<circle r="${R}" cx="70" cy="70" fill="none" stroke="${PAL[i]}" stroke-width="22" stroke-dasharray="${len} ${C-len}" stroke-dashoffset="${-off}" transform="rotate(-90 70 70)"/>`;off+=len;return s;}).join("");
  const rest=cats.slice(9).reduce((a,c)=>a+c.total,0);
  const restSeg=rest?`<circle r="${R}" cx="70" cy="70" fill="none" stroke="${PAL[9]}" stroke-width="22" stroke-dasharray="${rest/total*C} ${C-rest/total*C}" stroke-dashoffset="${-off}" transform="rotate(-90 70 70)"/>`:"";
  return `<svg viewBox="0 0 140 140" width="150" height="150" role="img" aria-label="Spending by category"><circle r="${R}" cx="70" cy="70" fill="none" stroke="var(--fill2)" stroke-width="22"/>${segs}${restSeg}
    <text x="70" y="66" text-anchor="middle" font-size="11" fill="var(--label2)">Spent</text><text x="70" y="84" text-anchor="middle" font-size="16" font-weight="700" fill="var(--label)">${usd(total).replace(/\.\d\d$/,"")}</text></svg>`;
}
async function spendingLoad(month){   // the month and its transactions together, so the page is drawn once, not in jumps
  const r=await apiFast("/api/money/month"+(month?"?m="+month:""),()=>{if(tab()==="money")spending(month);});
  S.spendMonth=r.month;
  if(TX.month!==r.month){TX.month=r.month;TX.q="";TX.cat="";TX.flagged=false;await fetchTx(true);}
  else if(!TX.items.length) await fetchTx(true);
  return r;
}
async function spending(month){
  if(!$("#spendBox")) return;
  let r; try{r=await spendingLoad(month);}catch{return;}
  paintSpending(r,month);
}
function spNote(r){   // what isn't in the total, and why, so the number can be trusted
  const lo=r.left_out||{},bits=[];
  if(lo.card_payments>=1)bits.push(`${usd(lo.card_payments).replace(/\.\d\d$/,"")} in card payments isn't counted, because each purchase on the card already is`);
  if(lo.transfers>=1)bits.push(`${usd(lo.transfers).replace(/\.\d\d$/,"")} moved between your accounts isn't spending`);
  if(r.refunds>=1)bits.push(`${usd(r.refunds).replace(/\.\d\d$/,"")} in refunds is taken off`);
  return bits.length?`<div class="sp-note">${bits.join(". ")}.</div>`:"";
}
function paintSpending(r,month){
  const box=$("#spendBox"); if(!box) return;
  r={history:[],categories:[],merchants:[],daily:{},...(r||{})};r.month=r.month||month||ymd(new Date()).slice(0,7);   // a month with nothing yet still draws
  const mlabel=m=>new Date(m+"-15T12:00").toLocaleDateString("en-US",{month:"short"});
  const hmax=Math.max(1,...r.history.map(h=>h.total));
  const bars=r.history.map(h=>`<button class="hbar ${h.month===r.month?"on":""}" data-m="${h.month}"><span class="hb-v">${h.total?usd(h.total).replace(/\.\d\d$/,""):""}</span><i style="height:${Math.max(2,h.total/hmax*90)}px"></i><span class="hb-l">${mlabel(h.month)}</span></button>`).join("");
  const [y,m]=r.month.split("-").map(Number), ndays=new Date(y,m,0).getDate(), dmax=Math.max(1,...Object.values(r.daily));
  const daily=[...Array(ndays)].map((_,i)=>{const k=`${r.month}-${String(i+1).padStart(2,"0")}`,v=r.daily[k]||0;return `<i title="${k}: ${usd(v)}" style="height:${v?Math.max(3,v/dmax*48):1}px;${v?"":"opacity:.35"}"></i>`;}).join("");
  const delta=(a,b)=>{if(b==null)return "";if(!b)return a?`<span class="dl up">new</span>`:"";const p=Math.round((a-b)/b*100);return Math.abs(p)<5?"":`<span class="dl ${p>0?"up":"down"}">${p>0?"↑":"↓"}${Math.abs(p)}%</span>`;};
  drawTx();
  box.innerHTML=`<div class="section"><h3>Spending</h3>
    <div class="spend card-ish">
      <div class="sp-head"><button id="spPrev" aria-label="Previous month">‹</button><b>${new Date(r.month+"-15T12:00").toLocaleDateString("en-US",{month:"long",year:"numeric"})}</b><button id="spNext" aria-label="Next month">›</button></div>
      <div class="sp-sum"><b>${usd(r.total)}</b>${delta(r.total,r.prev_total)}${r.prev_total==null?"":`<small>vs ${usd(r.prev_total)} last month</small>`}</div>${spNote(r)}
      ${r.budget?`<div class="bud"><div class="bud-bar"><i style="width:${Math.min(100,r.total/r.budget*100)}%;background:${r.total>r.budget?"var(--red)":r.total>r.budget*.85?"var(--orange)":"var(--green)"}"></i></div>
        <button class="bud-l" id="spBudget">${r.total>r.budget?`${usd(r.total-r.budget)} over your ${usd(r.budget).replace(/\.00$/,"")} budget`:`${usd(r.budget-r.total)} left of ${usd(r.budget).replace(/\.00$/,"")}`}</button></div>`
        :`<button class="bud-l" id="spBudget" style="color:var(--tint)">Set a monthly budget</button>`}
    </div></div>`;
  const more=$("#spendMore"); if(more) more.innerHTML=`<div class="section"><h3>Summary</h3><div class="spend card-ish">${r.categories.length?`<div class="sp-donut">${donut(r.categories,r.total)}<div class="sp-legend">${r.categories.slice(0,9).map((c,i)=>`<div><i style="background:${PAL[i]}"></i><span>${esc(c.category)}</span><em>${Math.round(c.total/r.total*100)}%</em></div>`).join("")}</div></div>`:`<div class="empty">No spending this month yet.</div>`}
      ${r.history.length>1?`<div class="sp-sub">By month</div>`:""}${r.history.length>1?`<div class="hbars">${bars}</div>`:""}
      <div class="sp-sub">Each day</div><div class="dbars">${daily}</div></div></div>
    ${r.categories.length?`<div class="section"><h3>By category</h3><div class="list">${r.categories.map((c,i)=>`<div class="row mbar tap" data-cat="${esc(c.category)}"><span class="txt"><b style="font-weight:400">${esc(c.category)} ${delta(c.total,c.prev)}</b><i style="width:${Math.max(3,c.total/r.categories[0].total*100)}%;background:${PAL[Math.min(i,9)]}"></i>${c.avg3?`<small>Usually ${usd(c.avg3)}</small>`:""}</span><span class="val" style="color:var(--label)">${usd(c.total)}</span></div>`).join("")}</div></div>`:""}
    ${r.merchants.length?`<div class="section"><h3>Top places</h3><div class="list">${r.merchants.map(x=>`<div class="row tap" data-place="${esc(x.name)}"><span class="txt"><b style="font-weight:400">${esc(x.name)}</b><small>${x.count} time${x.count>1?"s":""}</small></span><span class="val" style="color:var(--label)">${usd(x.total)}</span></div>`).join("")}</div></div>`:""}`;
  const shift=n=>{const d0=new Date(y,m-1+n,1);return `${d0.getFullYear()}-${String(d0.getMonth()+1).padStart(2,"0")}`;};
  const pv=box.querySelector("#spPrev");if(r.first&&shift(-1)<r.first)pv.style.visibility="hidden";pv.onclick=()=>{if(!r.first||shift(-1)>=r.first)spending(shift(-1));};
  box.querySelector("#spNext").onclick=()=>{const nx=shift(1);if(nx<=ymd(new Date()).slice(0,7))spending(nx);};
  const both=[box,$("#spendMore")].filter(Boolean);
  both.forEach(x=>x.querySelectorAll("[data-m]").forEach(b=>b.onclick=()=>spending(b.dataset.m)));
  both.forEach(x=>x.querySelectorAll("[data-cat]").forEach(b=>b.onclick=()=>{TX.cat=b.dataset.cat;TX.q="";TX.flagged=false;loadTx(true,true);}));
  both.forEach(x=>x.querySelectorAll("[data-place]").forEach(b=>b.onclick=()=>{TX.q=b.dataset.place;TX.cat="";TX.flagged=false;loadTx(true,true);}));
  const bb=box.querySelector("#spBudget"); if(bb) bb.onclick=()=>budgetSheet(r.budget);
}
/* every transaction, newest first: search, filter, flag, note, recategorize, ask */
const TX={q:"",cat:"",flagged:false,offset:0,items:[],total:0,cats:[],month:""};
const dayLabel=ds=>{const d=new Date(ds+"T12:00"),t=new Date(),y=new Date(Date.now()-864e5);
  return d.toDateString()===t.toDateString()?"Today":d.toDateString()===y.toDateString()?"Yesterday":d.toLocaleDateString("en-US",{weekday:"short",month:"short",day:"numeric"});};
async function fetchTx(reset){
  const offset=reset?0:TX.offset;
  const qs=new URLSearchParams({m:TX.month||S.spendMonth||"",q:TX.q,cat:TX.cat,flagged:TX.flagged?"1":"",offset});
  const r=await (offset?api:apiFast)("/api/money/tx?"+qs);
  if(reset){TX.items=[];}
  TX.items=TX.items.concat(r.items);TX.total=r.total;TX.cats=r.categories;TX.offset=TX.items.length;
}
async function loadTx(reset,scroll){
  if(!$("#txBox")) return;
  try{await fetchTx(reset);}catch(e){return;}
  drawTx(); if(scroll) $("#txBox")?.scrollIntoView({behavior:"smooth",block:"start"});
}
function drawTx(){
  const box=$("#txBox"); if(!box) return;
  const mname=TX.month?new Date(TX.month+"-15T12:00").toLocaleDateString("en-US",{month:"long"}):"";
  let last="", rows="";
  for(const t of TX.items){
    if(t.date!==last){last=t.date;rows+=`<div class="tx-day">${dayLabel(t.date)}</div>`;}
    rows+=`<button class="row tap tx-row" data-tx="${esc(t.id)}"><span class="txt"><b style="font-weight:400">${t.flagged?'<i class="flagdot"></i>':""}${esc(t.name)}</b>
      <small>${esc(t.category||"")}${t.account?` · ${esc(t.account)}${t.mask?" ••"+esc(t.mask):""}`:""}${t.pending?" · pending":""}</small>${t.note?`<small class="tx-note">${esc(t.note)}</small>`:""}</span>
      <span class="val" style="color:${t.amount<0?"var(--green)":"var(--label)"}">${t.amount<0?usd(t.amount,true):usd(t.amount)}</span></button>`;
  }
  const searching=TX.q||TX.cat||TX.flagged;
  const tools=`<div class="tx-tools"><div class="chips tx-chips"><button class="chip ${!searching?"fill":""}" data-f="all">All</button><button class="chip ${TX.flagged?"fill":""}" data-f="flag">Marked</button>
        ${TX.cat?`<button class="chip fill" data-f="cat">${esc(TX.cat)} ✕</button>`:""}${TX.q?`<button class="chip fill" data-f="all">${esc(TX.q)} ✕</button>`:""}</div></div>`;
  // newest first, straight under the total (Today, Yesterday, …); search and filters follow the list
  box.innerHTML=`<div class="section tx-sec">${searching?`<h3>Results</h3>${tools}`:""}
    <div class="list">${rows||`<div class="empty">${searching?"Nothing found.":"No spending this month yet."}</div>`}
      ${TX.items.length<TX.total?`<button class="row tap" id="txMore"><span class="txt" style="text-align:center"><b style="color:var(--tint);font-weight:500">Show more (${TX.total-TX.items.length})</b></span></button>`:""}</div>
    ${searching?"":tools}</div>`;
  box.querySelectorAll("[data-f]").forEach(b=>b.onclick=()=>{const f=b.dataset.f;
    if(f==="all"){TX.q="";TX.cat="";TX.flagged=false;}else if(f==="flag"){TX.flagged=!TX.flagged;}else TX.cat="";loadTx(true);});
  box.querySelectorAll("[data-tx]").forEach(b=>b.onclick=()=>txSheet(TX.items.find(x=>x.id===b.dataset.tx)));
  const mo=$("#txMore"); if(mo) mo.onclick=()=>loadTx(false);
}
function txSheet(t){
  if(!t) return;
  const save=async body=>{try{const r=await post("/api/money/tx/"+encodeURIComponent(t.id),body);Object.assign(t,{flagged:r.flagged,note:r.note,...(r.category?{category:r.category}:{})});drawTx();}catch(e){toast(e.message);}};
  const longDate=new Date(t.date+"T12:00").toLocaleDateString("en-US",{weekday:"long",month:"long",day:"numeric",year:"numeric"});
  sheet({title:"Transaction",left:"Done",body:`<div style="padding:18px 20px 6px;text-align:center">
      <div style="font-size:34px;font-weight:700;color:${t.amount<0?"var(--green)":"var(--label)"}">${t.amount<0?usd(t.amount,true):usd(t.amount)}</div>
      <div style="font-size:19px;font-weight:600;margin-top:4px">${esc(t.name)}</div>
      <div style="color:var(--label2);margin-top:4px;font-size:15px">${longDate}${t.pending?" · pending":""}</div>
      <button class="pill-btn fill tx-look" id="txAsk">✨ Look Into It</button></div>
    <div class="section"><div class="list">
      <div class="row"><span class="txt"><b>Account</b></span><span class="val">${esc(t.account||"")}${t.mask?" ••"+esc(t.mask):""}</span></div>
      <button class="row tap" id="txCat"><span class="txt"><b>Category</b></span><span class="val" id="txCatV">${esc(t.category||"")}</span>${CHEV}</button>
      ${t.raw&&t.raw!==t.name?`<div class="row"><span class="txt"><b>On statement</b><small>${esc(t.raw)}</small></span></div>`:""}
      <div class="row"><span class="txt"><b>Mark to check</b></span><label class="switch"><input type="checkbox" id="txFlag" ${t.flagged?"checked":""}><span></span></label></div>
    </div></div>
    <div class="section"><h3>Note</h3><div class="list" style="padding:0 16px"><textarea class="inp" id="txNote" rows="2" placeholder="What was this for?" style="width:100%;border:0;background:transparent;resize:none;padding:12px 0;font:inherit">${esc(t.note||"")}</textarea></div></div>
    <div class="section"><div class="list">
      <button class="row tap" id="txSame"><span class="txt"><b style="color:var(--tint)">Everything From ${esc(t.name)}</b></span></button>
    </div></div>`,
    onOpen:(el,close)=>{
      el.querySelector("#txFlag").onchange=e=>save({flagged:e.target.checked});
      const n=el.querySelector("#txNote"); n.onblur=()=>{if(n.value.trim()!==(t.note||""))save({note:n.value});};
      el.querySelector("#txAsk").onclick=()=>{close();askChat(`Look into this charge for me: ${t.name}${t.raw&&t.raw!==t.name?` (on the statement: "${t.raw}")`:""}, ${usd(t.amount)} on ${t.date}, ${t.account||"card"}${t.mask?" ••"+t.mask:""}. `
        +`Find out what it really is: look in my email for a receipt, order or subscription mail around that date; check my calendar and trips that day; compare with earlier charges from the same merchant (a subscription? did the amount change?). `
        +`Then tell me in a few lines what it was and whether it looks like mine, with the evidence. If you can't find anything that explains it, say so plainly, mark it to check, and tell me the steps to lock the card or dispute it in my bank's app (don't do those yourself).`,`Look into ${t.name}`);};
      el.querySelector("#txSame").onclick=()=>{close();TX.q=t.name;TX.cat="";TX.flagged=false;loadTx(true,true);};
      el.querySelector("#txCat").onclick=()=>{const cats=[...new Set([t.category,...TX.cats].filter(Boolean))];
        sheet({title:"Category",left:"Cancel",body:`<div class="section" style="margin-top:12px"><div class="list" style="padding:0 16px"><input class="inp" id="ncat" placeholder="New category"></div></div>
          <div class="section"><div class="list">${cats.map(c=>`<button class="row tap" data-c="${esc(c)}"><span class="txt"><b style="font-weight:400">${esc(c)}</b></span>${c===t.category?'<span class="val" style="color:var(--tint)">✓</span>':""}</button>`).join("")}</div></div>`,
          right:"Save",onRight:async sh=>{const v=sh.querySelector("#ncat").value.trim();if(!v){toast("Type a category name");return false;}await save({category:v});const cv=el.querySelector("#txCatV");if(cv)cv.textContent=v;spending(S.spendMonth);},
          onOpen:(sh,c2)=>sh.querySelectorAll("[data-c]").forEach(b=>b.onclick=async()=>{await save({category:b.dataset.c});const cv=el.querySelector("#txCatV");if(cv)cv.textContent=b.dataset.c;c2();spending(S.spendMonth);})});};
    }});
}
function budgetSheet(cur){
  sheet({title:"Monthly Budget",right:"Save",body:`<div class="section" style="margin-top:12px"><div class="list" style="padding:0 16px">
      <input class="inp" id="budV" type="number" inputmode="decimal" min="0" step="50" placeholder="e.g. 2500" value="${cur||""}" style="font-size:22px;text-align:center"></div></div>`,
    onOpen:sh=>setTimeout(()=>sh.querySelector("#budV").focus(),150),
    onRight:async sh=>{try{await post("/api/money/budget",{amount:+sh.querySelector("#budV").value||0});spending(S.spendMonth);}catch(e){toast(e.message);return false;}}});
}
async function loadSubs(have){
  const box=$("#subsBox"); if(!box) return;
  let r=have; if(!r){try{r=await apiFast("/api/money/subscriptions");}catch{return;}}
  const act=r.items.filter(x=>x.active); if(!act.length){box.innerHTML="";return;}
  const per=act.reduce((a,x)=>a+x.amount,0);
  box.innerHTML=`<div class="section"><h3>Subscriptions · about ${usd(per)}/month</h3><div class="list">${act.map(x=>`<button class="row tap" data-place="${esc(x.name)}"><span class="txt"><b style="font-weight:400">${esc(x.name)}</b>
      <small>Monthly · next around ${new Date(x.next+"T12:00").toLocaleDateString("en-US",{month:"short",day:"numeric"})}</small></span><span class="val" style="color:var(--label)">${usd(x.amount)}</span></button>`).join("")}</div></div>`;
  box.querySelectorAll("[data-place]").forEach(b=>b.onclick=()=>{TX.q=b.dataset.place;TX.cat="";TX.flagged=false;loadTx(true,true);});
}
function plaidKeysSheet(saved){   // once saved, the keys stay hidden and locked; tap Edit to replace them
  const dots="••••••••••••••••";
  sheet({title:"Plaid Keys",right:saved?"Edit":"Save",body:`<div class="section" style="margin-top:12px"><div class="list" style="padding:0 16px">
      <input class="inp" id="plId" placeholder="client_id" autocapitalize="off" autocorrect="off" spellcheck="false" ${saved?`value="${dots}" disabled`:""}><div style="border-top:.5px solid var(--sep)"></div>
      <input class="inp" id="plSecret" type="password" placeholder="secret" autocapitalize="off" autocorrect="off" spellcheck="false" ${saved?`value="${dots}" disabled`:""}></div>
      <p class="foot">${saved?"Saved in your Mac's Keychain ✓":`Free at <a href="https://dashboard.plaid.com/developers/keys" target="_blank" rel="noopener">dashboard.plaid.com</a> → Developers → Keys. Kept in your Mac's Keychain.`}</p></div>`,
    onRight:async sh=>{const r=sh.querySelector(".navbtn.r"),id=sh.querySelector("#plId"),sec=sh.querySelector("#plSecret");
      if(id.disabled){[id,sec].forEach(x=>{x.disabled=false;x.value="";});id.focus();r.textContent="Save";return false;}
      try{await withFace(f=>post("/api/money/keys",{client_id:id.value,secret:sec.value,env:"production",...f}));
        toast("Keys saved",true);loadMoney();if(!saved)setTimeout(()=>plaidLink(),400);}catch(e){toast(e.message);return false;}}});
}
function plaidScript(){return window.Plaid?Promise.resolve():new Promise((ok,no)=>{const s=document.createElement("script");s.src="https://cdn.plaid.com/link/v2/stable/link-initialize.js";s.onload=ok;s.onerror=()=>no(new Error("Couldn't load Plaid."));document.head.appendChild(s);});}
async function plaidLink(resume){
  try{
    await plaidScript();
    let token=resume?store.get("yolkee.plaidtok"):null;
    if(!token){token=(await post("/api/money/link",{redirect_uri:location.origin+"/"})).link_token;store.set("yolkee.plaidtok",token);}
    const h=window.Plaid.create({token,...(resume?{receivedRedirectUri:location.href}:{}),
      onSuccess:async(pub,meta)=>{store.set("yolkee.plaidtok",null);toast("Connecting…");
        try{await post("/api/money/connect",{public_token:pub,institution:meta?.institution?.name||""});toast(`${meta?.institution?.name||"Bank"} connected`,true);}catch(e){toast(e.message);}
        if(resume)history.replaceState(null,"","/#/money");loadMoney();},
      onExit:()=>{store.set("yolkee.plaidtok",null);if(resume)history.replaceState(null,"","/#/money");}});
    h.open();
  }catch(e){toast(e.message);}
}
if(/[?&]oauth_state_id=/.test(location.search)) setTimeout(()=>{nav("#/money");plaidLink(true);},800);   // back from the bank's own sign-in
/* ---------- Feed: news that learns what you like (from how long you read) ---------- */
const FEED={items:[],q:[],open:null,obs:null};
function feedSend(ev){FEED.q.push(ev);clearTimeout(FEED.t);FEED.t=setTimeout(()=>{const evs=FEED.q.splice(0);if(evs.length)post("/api/feed/event",{events:evs}).catch(()=>{});},1500);}
document.addEventListener("visibilitychange",()=>{   // back from reading a story: how long were you away?
  if(document.visibilityState==="visible"&&FEED.open){const s=(Date.now()-FEED.open.t)/1000;feedSend({id:FEED.open.id,kind:"read",seconds:s});FEED.open=null;}});
const STORY={};   // stories fetched ahead, photo too, so they open ready
function storyAhead(id,url){if(STORY[id])return STORY[id];
  const p=STORY[id]=api("/api/feed/read?id="+encodeURIComponent(id)+"&url="+encodeURIComponent(url)).then(a=>{if(a.image)new Image().src=a.image;return a;});
  p.catch(()=>{delete STORY[id];});return p;}
const TR_LANGS={zh:"中文","zh-Hant":"繁體中文",en:"English",ja:"日本語",ko:"한국어",es:"Español",fr:"Français",de:"Deutsch"};
function trLang(){let l="";try{l=localStorage.trLang||""}catch(_){}return TR_LANGS[l]?l:"zh";}
function trName(l){return TR_LANGS[l]||"中文";}
function readStory(it){
  feedSend({id:it.id,kind:"open"});
  const t0=Date.now();
  const sh=sheet({title:it.source||"News",left:"Done",body:`<div class="reader"><div class="rd-meta">${esc(it.source||"")} · ${ago(it.ts)}${it.byline?" · "+esc(it.byline):""}</div><h1>${esc(it.title)}</h1>
    <div class="rd-ai"><button data-explain>${I('<path d="M12 3.5l1.9 5.1 5.1 1.9-5.1 1.9-1.9 5.1-1.9-5.1-5.1-1.9 5.1-1.9z"/>')}Explain</button><button data-askit>${I('<path d="M20 12a8 8 0 0 1-11.6 7.1L4 20l1-4.2A8 8 0 1 1 20 12z"/>')}Ask</button><span class="rd-tr"><button data-tr>${I('<path d="M4 5h9M8.5 3v2c0 4-2 7-5 8.5M6 9c1 2 3 3.5 5.5 4.5M13 21l4-9 4 9M14.5 18h5"/>')}<span>${esc(trName(trLang()))}</span></button><button data-trl aria-label="Choose language">${I('<path d="M7 10l5 5 5-5"/>')}</button></span></div><div id="rdBody"><div class="empty" style="padding:30px 0">${yolkee(40,"typing")}</div></div></div>`});
  const done=()=>{const s=(Date.now()-t0)/1000;feedSend({id:it.id,kind:"read",seconds:s});};
  const short=String(it.title||"").slice(0,40);
  sh.el.querySelector("[data-explain]").onclick=()=>{sh.close?.();[...document.querySelectorAll("#layer .navbtn.l")].pop()?.click();
    askChat(`Explain this news story for me: "${it.title}" (${it.link}). Read it first. Then, in short plain lines: what happened (3 lines), why it matters, and why it matters to me given what you know about me (my work, interests, plans), plus one thing to watch next. Cite only this story.`,`Explain: ${short}`);};
  sh.el.querySelector("[data-askit]").onclick=()=>{[...document.querySelectorAll("#layer .navbtn.l")].pop()?.click();
    askChat(`I'm reading this story: "${it.title}" (${it.link}). Read it, then ask me what I'd like to know about it, with 3 tap-to-pick questions.`,`About: ${short}`);};
  const trB=sh.el.querySelector("[data-tr]"),orig={};
  const showTr=async lang=>{const b=sh.el.querySelector("#rdBody"),h=sh.el.querySelector(".reader h1");
    if(orig.on){b.querySelectorAll("p:not(.rd-none)").forEach((p,i)=>p.textContent=orig.p[i]??p.textContent);h.textContent=orig.t;orig.on=false;trB.lastChild.textContent=trName(trLang());return;}
    trB.disabled=true;trB.lastChild.textContent="Translating…";
    try{const r=await post("/api/feed/translate",{id:it.id,url:it.link,title:it.title,lang});const ps=[...b.querySelectorAll("p:not(.rd-none)")];
      orig.p=ps.map(p=>p.textContent);orig.t=h.textContent;ps.forEach((p,i)=>{if(r.paragraphs[i]!=null)p.textContent=r.paragraphs[i];});
      if(r.paragraphs.length>ps.length)ps[ps.length-1]?.insertAdjacentHTML("afterend",r.paragraphs.slice(ps.length).map(x=>`<p>${esc(x)}</p>`).join(""));
      h.textContent=r.title;orig.on=true;trB.lastChild.textContent="Original";}
    catch(e){toast(e.message);trB.lastChild.textContent=trName(trLang());}finally{trB.disabled=false;}};
  trB.onclick=()=>showTr(trLang());
  sh.el.querySelector("[data-trl]").onclick=()=>actionSheet({title:"Translate To",actions:[...Object.entries(TR_LANGS).map(([k,v])=>({label:(k===trLang()?"✓ ":"")+v,fn:async()=>{try{localStorage.trLang=k}catch(_){}if(orig.on)await showTr();showTr(k);}})),{label:"Cancel",style:"cancel"}]});
  const obs=new MutationObserver(()=>{if(!sh.el.isConnected){obs.disconnect();done();}});obs.observe($("#layer"),{childList:true});
  storyAhead(it.id,it.link).then(a=>{const b=sh.el.querySelector("#rdBody");if(!b)return;
    b.innerHTML=(a.image?`<img class="rd-img" src="${esc(a.image)}" alt="" onerror="this.remove()">`:"")+(a.paragraphs?.length?a.paragraphs.map(p=>`<p>${esc(p)}</p>`).join(""):`<p class="rd-none">This site doesn't share its story text.</p>`)
      +`<a class="rd-orig" href="${esc(safeUrl(a.url||it.link))}" target="_blank" rel="noopener">Open original</a>`;})
  .catch(e=>{const b=sh.el.querySelector("#rdBody");if(b){b.innerHTML=`<p class="rd-none">${e.message==="off"?"The web browser is off.":"Couldn't load this story."}</p>${e.message==="off"?`<button class="pill-btn fill" id="rdOn" style="margin:0 0 12px">Turn On and Read</button>`:`<button class="pill-btn" id="rdAgain" style="margin:0 0 12px">Try Again</button>`}`+`<a class="rd-orig" href="${esc(safeUrl(it.link))}" target="_blank" rel="noopener">Open original</a>`;
    const on=b.querySelector("#rdOn"),ag=b.querySelector("#rdAgain");
    if(on)on.onclick=async()=>{on.disabled=true;on.textContent="Turning on…";await flip("browser",true);sh.close?.();[...document.querySelectorAll(".scrim")].pop()?.click();setTimeout(()=>readStory(it),400);};
    if(ag)ag.onclick=()=>{[...document.querySelectorAll(".scrim")].pop()?.click();setTimeout(()=>readStory(it),350);};}});
}
function ago(ts){const m=Math.max(1,Math.round((Date.now()/1000-ts)/60));return m<60?m+"m":m<1440?Math.round(m/60)+"h":Math.round(m/1440)+"d";}
async function loadFeed(force){
  const el=$("#v-feed");
  if(!FEED.items.length||force) el.innerHTML=`<div class="large">Feed</div><div class="empty" style="padding:60px 0">${force?"Refreshing…":"Getting your news…"}</div>`;
  let d; try{d=await api("/api/feed"+(force?"?refresh=1":""));}catch(e){el.innerHTML=`${failHTML(e)}`;failBind(el,()=>loadFeed());return;}
  if(tab()!=="feed") return;
  FEED.items=d.items||[];
  el.innerHTML=`<div class="large">Feed</div><div id="brBox"></div><div class="section" style="margin-bottom:0"><h3>News</h3></div><div class="feed">${FEED.items.map((it,i)=>`<div class="fd" data-fi="${i}">
      <a class="fd-main" href="${esc(safeUrl(it.link))}" data-fopen="${i}">
        <div class="fd-meta">${esc(it.source||it.topic)} · ${ago(it.ts)}</div><div class="fd-t">${esc(it.title)}</div>${it.summary?`<div class="fd-s">${esc(it.summary)}</div>`:""}</a>
      ${it.image?`<img class="fd-img" src="${esc(it.image)}" alt="" loading="lazy" onerror="this.remove()">`:""}
      <button class="fd-more" data-fmore="${i}" aria-label="More">•••</button></div>`).join("")||'<div class="empty">No news right now. Try again in a moment.</div>'}</div>
    <div class="section"><div class="list"><button class="row tap" id="feedKey"><span class="txt"><b>News from The Guardian</b></span><span class="val">${d.own_key?"Your key ✓":"Add Your Key"}</span>${CHEV}</button></div></div>`;
  $("#feedKey").onclick=()=>sheet({title:"The Guardian",right:"Save",body:`<div class="section" style="margin-top:12px"><div class="list" style="padding:0 16px"><input class="inp" id="gk" placeholder="API key" autocapitalize="off" autocorrect="off" spellcheck="false"></div>
      <p class="foot">Get a free key at <a href="https://open-platform.theguardian.com/access/" target="_blank" rel="noopener">open-platform.theguardian.com</a>. Leave empty to use the shared one.</p></div>`,
    onRight:async sh=>{try{await post("/api/feed/key",{key:sh.querySelector("#gk").value});loadFeed(true);}catch(e){toast(e.message);return false;}}});
  el.querySelectorAll("[data-fopen]").forEach(a=>a.onclick=e=>{e.preventDefault();readStory(FEED.items[+a.dataset.fopen]);});
  el.querySelectorAll("[data-fmore]").forEach(b=>b.onclick=()=>{const it=FEED.items[+b.dataset.fmore];
    actionSheet({title:it.title,actions:[{label:"More Like This",fn:()=>{feedSend({id:it.id,kind:"more"});toast("Got it, more like this",true);}},
      {label:"Not Interested",style:"destructive",fn:()=>{feedSend({id:it.id,kind:"hide"});b.closest(".fd").remove();}},{label:"Cancel",style:"cancel"}]});});
  loadBriefing();
  FEED.obs?.disconnect();
  if("IntersectionObserver" in window){const seen=new Set();FEED.obs=new IntersectionObserver(es=>es.forEach(e=>{
      if(e.isIntersecting){const i=+e.target.dataset.fi;e.target._t=setTimeout(()=>{const it=FEED.items[i];if(it&&!seen.has(it.id)){seen.add(it.id);feedSend({id:it.id,kind:"seen"});}},1500);}
      else clearTimeout(e.target._t);}),{threshold:.8});
    el.querySelectorAll(".fd").forEach(x=>FEED.obs.observe(x));}
}
/* ---------- Briefing: your AI researches your topics every morning ---------- */
var BR={d:null,poll:null};   // var: Home's News rows read it before this line runs
async function loadBriefing(){
  const box=$("#brBox"); if(!box) return;
  loadPodcast();
  let d; try{d=await apiFast("/api/briefing",()=>{if(["feed","news"].includes(tab()))loadBriefing();});}catch{return;} BR.d=d;
  if(!d.topics.length){box.innerHTML=`<div class="br2-empty">${yolkee(52,"idle")}<span>Pick topics for a daily briefing</span><button class="pill-btn fill" id="brPick">Choose Topics</button></div>`;const bp=box.querySelector("#brPick");if(bp)bp.onclick=()=>topicsSheet();return;}
  const day=d.date?dayWord(new Date(d.date+"T12:00")):"";
  const TC=["#ff9f0a","#0a84ff","#bf5af2","#34c759","#ff375f","#30b0c7","#5856d6"], tcol=t=>TC[[...String(t)].reduce((a,c)=>a+c.charCodeAt(0),0)%TC.length];
  box.innerHTML=`<div class="br2-h"><div><small>${esc(day||"Today")}</small><b>Your Briefing</b></div><span><button class="br2-btn" id="brTopics" aria-label="Topics">${I('<path d="M4 6h16M4 12h10M4 18h7"/>')}</button><button class="br2-btn br2-times" id="brTimes" aria-label="When your news comes">${I('<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>')}<em>${esc(newsTimesLabel(d.times))}</em></button><button class="br2-btn ${d.running?"spin":""}" id="brRe" aria-label="Refresh">${I('<path d="M20 12a8 8 0 1 1-2.3-5.7M20 4v5h-5"/>')}</button></span></div>
    ${d.running?`<div class="br2-prog"><div class="br2-bar" id="brBar"><i></i></div><small>Finding new stories…</small></div>`:""}
    <div class="br2">${d.items.map((it,i)=>`<button class="br2-card ${i===0?"lead":""}" data-bopen="${i}" style="--tc:${tcol(it.topic)}">
      <span class="br2-top"><i>${esc(it.topic)}</i><em>${esc([it.source,it.date&&dayWord(new Date(it.date+"T12:00"))].filter(Boolean).join(" · "))}</em></span>
      <b>${esc(it.title)}</b><span class="br2-s">${esc(it.summary)}</span>${it.why?`<span class="br2-why">${I('<path d="M12 3.5l1.9 5.1 5.1 1.9-5.1 1.9-1.9 5.1-1.9-5.1-5.1-1.9 5.1-1.9z"/>')}${esc(it.why)}</span>`:""}
      <span class="br2-go"></span><span class="br2-rate"><span role="button" data-blike="${i}" class="${NEWS_LIKED.has(it.id)?"on":""}" aria-label="I like this">${I('<path d="M7 10v11H4V10zM7 10l4-7a2.5 2.5 0 0 1 2.5 2.5V9h5.2a2 2 0 0 1 2 2.3l-1.4 8A2 2 0 0 1 17.3 21H7"/>')}</span><span role="button" data-bnope="${i}" class="${NEWS_LIKED.has(it.id)?"off":""}" aria-label="Not for me">${I('<path d="M17 14V3h3v11zM17 14l-4 7a2.5 2.5 0 0 1-2.5-2.5V15H5.3a2 2 0 0 1-2-2.3l1.4-8A2 2 0 0 1 6.7 3H17"/>')}</span></span><span class="fd-more" data-bmore="${i}" role="button" aria-label="More">•••</span></button>`).join("")}</div>`;
  if(tab()==="news"){const s=lsSet(NEWS_SEEN);d.items.forEach(it=>s.add(it.id));lsSave(NEWS_SEEN,s);}   // you've seen them: Home stops saying New
  $("#brTopics").onclick=()=>topicsSheet();
  $("#brTimes").onclick=()=>newsTimesSheet(d.times);
  if((d.archive||[]).length)box.insertAdjacentHTML("beforeend",`<div class="section">${secH("Earlier")}<div class="list">${d.archive.slice(0,14).map(a=>`<button class="row tap" data-bday="${esc(a.date)}"><span class="txt"><b>${esc(dayWord(new Date(a.date+"T12:00")))}</b></span><span class="val">${a.count} ${a.count===1?"story":"stories"}</span>${CHEV}</button>`).join("")}</div></div>`);
  box.querySelectorAll("[data-bday]").forEach(b=>b.onclick=()=>newsDaySheet(b.dataset.bday));
  $("#brRe").onclick=()=>newsRefresh().catch(e=>toast(e.message));
  box.querySelectorAll("[data-blike]").forEach(b=>b.onclick=e=>{e.stopPropagation();const it=d.items[+b.dataset.blike];feedSend({id:it.id,kind:"more"});NEWS_LIKED.add(it.id);try{localStorage.newsLiked=JSON.stringify([...NEWS_LIKED].slice(-300))}catch(_){}b.classList.add("on");b.nextElementSibling?.classList.add("off");});
  box.querySelectorAll("[data-bnope]").forEach(b=>b.onclick=e=>{e.stopPropagation();const it=d.items[+b.dataset.bnope],card=b.closest(".br2-card");   // not for me: gone, and less like it
    feedSend({id:it.id,kind:"hide"});card.classList.add("gone");setTimeout(()=>card.remove(),260);});
  setTimeout(()=>d.items.slice(0,4).forEach(it=>storyAhead(it.id,it.url)),800);   // the top stories, ready before you tap
  box.querySelectorAll("[data-bopen]").forEach(a=>a.onclick=e=>{e.preventDefault();if(e.target.closest("[data-bmore],[data-blike],[data-bnope]"))return;const it=d.items[+a.dataset.bopen];readStory({id:it.id,title:it.title,link:it.url,source:it.source,ts:Date.now()/1000});});
  box.querySelectorAll("[data-bmore]").forEach(b=>b.onclick=()=>{const it=d.items[+b.dataset.bmore];
    actionSheet({title:it.title,actions:[{label:"More Like This",fn:()=>feedSend({id:it.id,kind:"more"})},
      {label:"Ask About This",fn:()=>askChat(`Tell me more about this, and what it means for me: "${it.title}" (${it.url})`,`About: ${String(it.title||"").slice(0,40)}`)},
      {label:"Less Like This",style:"destructive",fn:()=>{feedSend({id:it.id,kind:"hide"});b.closest(".br2-card").remove();}},{label:"Cancel",style:"cancel"}]});});
  if(d.running){BR.t0=Date.now()-(d.elapsed||0)*1000;brTick();watchBriefing();}
}
// Fresh news: the pull-down and the ↻ button. Stories already found show at once; only when none are left does it
// research (a minute or two), with a bar showing how far along it is.
async function newsRefresh(){
  if(BR.d?.running)return;
  await post("/api/briefing/refresh",{});memDrop("/api/briefing");await loadBriefing();
}
function brTick(){const b=$("#brBar");if(!b||!BR.d)return;const s=(Date.now()-BR.t0)/1000,T=BR.d.took||90,left=T-s;
  b.firstChild.style.width=Math.min(95,4+s/T*91)+"%";
  b.nextElementSibling.textContent=left>=45?`Finding new stories… about ${Math.max(1,Math.round(left/60))} min left`:left>5?"Finding new stories… under a minute":"Almost there…";}
// When your news comes: picked once in the quiz, changed here any time. "" = only when you open News.
const NEWS_WHEN=[["Morning","07:00"],["Morning & evening","07:00,18:00"],["Three times a day","08:00,12:00,18:00"],["Only when I open it",""]];
function newsTimesLabel(t){t=t||[];if(!t.length)return "When you ask";const f=x=>{const [h,m]=x.split(":").map(Number);return `${h%12||12}${m?":"+String(m).padStart(2,"0"):""}${h<12?"a":"p"}`;};return t.map(f).join(" · ");}
function newsTimesSheet(cur){
  const now=(cur||[]).join(",");
  sheet({title:"When Your News Comes",left:"Cancel",body:`<div class="section" style="margin-top:12px"><div class="list">${NEWS_WHEN.map(([l,v])=>`<button class="row tap" data-nt="${v}"><span class="txt"><b>${esc(l)}</b>${v?`<small>${esc(newsTimesLabel(v.split(",")))}</small>`:""}</span>${v===now?'<span class="ok">✓</span>':""}</button>`).join("")}</div></div>
    <div class="section">${secH("Your Own Time")}<div class="list"><div class="row"><span class="txt"><b>Every day at</b></span><input type="time" id="ntOwn" class="inp" style="max-width:130px" value="${esc((cur||[])[0]||"07:00")}"><button class="pill-btn fill" id="ntOwnGo">Set</button></div></div></div>`,
    onOpen:(el,close)=>{const set=async t=>{try{await post("/api/briefing/times",{times:t});close();toast(t.length?"News at "+newsTimesLabel(t):"News when you open it",true);memDrop("/api/briefing");loadBriefing();}catch(e){toast(e.message);}};
      el.querySelectorAll("[data-nt]").forEach(b=>b.onclick=()=>set(b.dataset.nt?b.dataset.nt.split(","):[]));
      el.querySelector("#ntOwnGo").onclick=()=>{const v=el.querySelector("#ntOwn").value;if(v)set([v]);};}});
}
async function newsDaySheet(day){   // earlier news: that day's stories, ready to read
  let j;try{j=await api("/api/briefing/archive?date="+encodeURIComponent(day));}catch(e){toast(e.message);return;}
  sheet({title:dayWord(new Date(day+"T12:00")),left:"Done",body:`<div class="br2" style="padding:12px 0">${(j.items||[]).map((it,i)=>`<button class="br2-card" data-aopen="${i}">
      <span class="br2-top"><i>${esc(it.topic||"")}</i><em>${esc(it.source||"")}</em></span><b>${esc(it.title)}</b><span class="br2-s">${esc(it.summary||"")}</span></button>`).join("")||'<div class="empty">Nothing kept for that day.</div>'}</div>`,
    onOpen:(el)=>el.querySelectorAll("[data-aopen]").forEach(b=>b.onclick=()=>{const it=j.items[+b.dataset.aopen];readStory({id:it.id,title:it.title,link:it.url,source:it.source,ts:Date.now()/1000});})});
}
function watchBriefing(){clearInterval(BR.poll);let n=0;BR.poll=setInterval(async()=>{if(!["feed","news"].includes(tab())){clearInterval(BR.poll);return;}
  brTick();if(++n%4)return;
  try{const d=await api("/api/briefing");if(!d.running){clearInterval(BR.poll);memDrop("/api/briefing");loadBriefing();}}catch{}},1000);}
function topicsSheet(){
  const d=BR.d||{topics:[],suggested:[]};let mine=d.topics.map(t=>t.name);
  const draw=el=>{el.querySelector("#tpMine").innerHTML=mine.map((t,i)=>{const w=(d.topics.find(x=>x.name===t)||{}).weight||1;
      return `<div class="row"><span class="txt"><b style="font-weight:400">${esc(t)}</b>${w>1.3?`<small>You read a lot of this</small>`:w<0.7?`<small>Showing less</small>`:""}</span><button class="pill-btn" data-rm="${i}" style="color:var(--red)">Remove</button></div>`;}).join("")||`<div class="empty">No topics yet</div>`;
    el.querySelector("#tpSug").innerHTML=(d.suggested||[]).filter(t=>!mine.includes(t)).map(t=>`<button class="chip" data-add="${esc(t)}">+ ${esc(t)}</button>`).join("");
    el.querySelectorAll("[data-rm]").forEach(b=>b.onclick=()=>{mine.splice(+b.dataset.rm,1);draw(el);});
    el.querySelectorAll("[data-add]").forEach(b=>b.onclick=()=>{mine.push(b.dataset.add);draw(el);});};
  sheet({title:"Briefing Topics",left:"Cancel",right:"Save",body:`<div class="section" style="margin-top:12px"><div class="list" id="tpMine"></div></div>
    <div class="section"><div class="list" style="padding:0 16px"><input class="inp" id="tpNew" placeholder="Add a topic"></div></div>
    <div class="section"><h3>Suggested for you</h3><div class="br-chips" id="tpSug" style="padding:0 16px"></div></div>`,
    onOpen:el=>{draw(el);const i=el.querySelector("#tpNew");i.onkeydown=e=>{if(e.key==="Enter"&&i.value.trim()){e.preventDefault();mine.push(i.value.trim());i.value="";draw(el);}};},
    onRight:async el=>{const v=el.querySelector("#tpNew").value.trim();if(v)mine.push(v);try{await post("/api/briefing/topics",{topics:mine});loadBriefing();}catch(e){toast(e.message);return false;}}});
}
/* ---------- Morning Show: today's news as two hosts talking, made on the Mac before you wake (podcast.py) ---------- */
const POD={d:null,audio:null};
const PLAY_I='<path d="M8 5.5v13l11-6.5z" fill="currentColor" stroke="none"/>',PAUSE_I='<rect x="7" y="5" width="3.6" height="14" rx="1" fill="currentColor" stroke="none"/><rect x="13.4" y="5" width="3.6" height="14" rx="1" fill="currentColor" stroke="none"/>';
const mmss=s=>`${Math.floor(s/60)}:${String(Math.floor(s%60)).padStart(2,"0")}`;
async function loadPodcast(){
  const box=$("#podBox");if(!box)return;
  let d;try{d=await api("/api/podcast");}catch{return;}POD.d=d;
  const ep=d.episode,s=d.settings,a=POD.audio;
  const playing=a&&!a.paused&&ep&&a.dataset.date===ep.date;
  const made=ep?new Date(ep.made*1000):null, today=ep&&ep.date===ymd(new Date());
  box.innerHTML=`<div class="pod ${ep?"":"empty"}">
    <button class="pod-play${POD.wait?" pod-wait":""}" id="podPlay" ${ep?"":"disabled"} aria-label="${playing?"Pause":"Play"}">${I(playing?PAUSE_I:PLAY_I)}</button>
    <div class="pod-t"><small>Morning Show${ep?` · ${today?"Today":dayWord(new Date(ep.date+"T12:00"))}`:""}</small>
      <b>${esc(ep?ep.title:d.making?"Making today's show…":"Today's news, as a conversation")}</b>
      <em>${ep?`${esc(ep.hosts?.A||name())} & ${esc(ep.hosts?.B||"Pip")} · ${Math.max(1,Math.round(ep.secs/60))} min`:d.making?"A few minutes":`Ready by ${esc(new Date("2000-01-01T"+s.at).toLocaleTimeString("en-US",{hour:"numeric",minute:"2-digit"}))} each morning`}</em>
      ${ep?`<div class="pod-bar"><i id="podBar" style="width:${a&&a.dataset.date===ep.date&&a.duration?100*a.currentTime/a.duration:0}%"></i></div>`:""}</div>
    <button class="pod-set" id="podSet" aria-label="Morning Show settings">${I('<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>')}</button></div>`;
  box.querySelector("#podSet").onclick=()=>podSettings();
  const pb=box.querySelector("#podPlay");if(pb&&ep)pb.onclick=()=>podToggle(ep);
  const bar=box.querySelector(".pod-bar");if(bar&&ep)bar.onclick=e=>{const a=POD.audio;if(!a||a.dataset.date!==ep.date||!a.duration)return;const r=bar.getBoundingClientRect();a.currentTime=a.duration*(e.clientX-r.left)/r.width;};
  clearTimeout(POD.t);if(d.making)POD.t=setTimeout(()=>{if(["news","feed"].includes(tab()))loadPodcast();},15000);
  if(ep&&/[?&]play=1/.test(location.hash)&&!POD.auto){POD.auto=1;podToggle(ep,true);}
}
function podWait(on){POD.wait=on;document.querySelectorAll("#podPlay,#ltShow,#lsShow").forEach(b=>b.classList.toggle("pod-wait",on));}   // tapped: loading, so a second tap doesn't look like nothing
function podFail(why,auto){podWait(false);clientLog("morning show: "+why);
  if(auto&&/NotAllowed/.test(why)){const b=$("#podPlay");if(b){b.classList.add("pod-nudge");setTimeout(()=>b.classList.remove("pod-nudge"),2400);}toast("Tap ▶ to listen",true);return;}   // the iPhone won't start sound without a tap
  toast("Couldn't play the show. Try again in a moment.");}
function podToggle(ep,auto){let a=POD.audio;
  if(!a){a=POD.audio=new Audio();a.preload="auto";a.addEventListener("timeupdate",()=>{const b=$("#podBar");if(b&&a.duration)b.style.width=100*a.currentTime/a.duration+"%";});
    for(const ev of ["ended","pause","play"])a.addEventListener(ev,()=>{loadPodcast();try{podIcons();}catch{}});
    a.addEventListener("playing",()=>podWait(false));
    a.addEventListener("error",()=>{const e=a.error;if(a.dataset.date)podFail(`audio error ${e?.code||"?"} ${e?.message||""} (network ${a.networkState}, ready ${a.readyState})`);});}
  if(a.dataset.date!==ep.date){a.src=ep.url;a.dataset.date=ep.date;
    try{if("mediaSession" in navigator)navigator.mediaSession.metadata=new MediaMetadata({title:ep.title,artist:"Morning Show",album:name()});}catch{}}
  if(!auto)clientLog(`morning show: tap (${a.paused?"play":"pause"}, ready ${a.readyState}, network ${a.networkState}, muted ${a.muted}, volume ${a.volume})`);   // which step a tap gets to
  if(a.paused){try{stopVoice();}catch{}podWait(true);a.play().catch(e=>podFail(`play ${e.name}: ${e.message}`,auto));}else{podWait(false);a.pause();}}   // the show stops a reply being read
function podSettings(){const d=POD.d||{settings:{minutes:10,on:true,at:"05:30"},lengths:[5,10,15,20]};let m=d.settings.minutes;
  sheet({title:"Morning Show",left:"Done",body:`<div class="section" style="margin-top:12px"><h3>Length</h3><div class="seg" style="margin:0 16px" id="podLen">${d.lengths.map(n=>`<button data-len="${n}" class="${n===m?"on":""}">${n} min</button>`).join("")}</div></div>
    <div class="section"><div class="list"><div class="row"><span class="txt"><b>Every Morning</b><small>Made on your Mac before you wake</small></span><label class="switch"><input type="checkbox" id="podOn" ${d.settings.on?"checked":""}><span></span></label></div>
      <div class="row"><span class="txt"><b>Ready By</b></span><input class="inp" id="podAt" type="time" value="${esc(d.settings.at)}" style="width:auto;text-align:right"></div></div></div>
    ${d.episode?.lines?.length?`<details class="pod-tx"><summary>Read Along</summary>${d.episode.lines.map(l=>`<p><b>${esc((d.episode.hosts||{})[l.host]||l.host)}</b> ${esc(l.text)}</p>`).join("")}</details>`:""}
    <div style="padding:6px 16px 8px"><button class="btn-wide" id="podMake">${d.making?"Making…":"Make Today's Show Now"}</button></div>
    <div style="padding:0 16px 20px;text-align:center"><button class="linkbtn" id="podVoices">Voices sound robotic?</button></div>`,
    onOpen:(el,close)=>{const save=b=>post("/api/podcast",b).then(j=>{POD.d={...POD.d,settings:j.settings,making:j.making};return j;}).catch(e=>toast(e.message));
      el.querySelectorAll("[data-len]").forEach(b=>b.onclick=()=>{m=+b.dataset.len;el.querySelectorAll("[data-len]").forEach(x=>x.classList.toggle("on",x===b));save({minutes:m});});
      el.querySelector("#podOn").onchange=e=>save({on:e.target.checked});
      el.querySelector("#podAt").onchange=e=>save({at:e.target.value});
      el.querySelector("#podMake").onclick=async e=>{e.target.disabled=true;e.target.textContent="Making…";await save({minutes:m,make:true});toast("Making your show: a few minutes",true);close();loadPodcast();};
      el.querySelector("#podVoices").onclick=()=>{close();setTimeout(betterVoices,300);};}});}
