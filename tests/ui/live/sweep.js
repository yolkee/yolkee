// Live sweep: the real page against a real Yolkee server (temp home). Every tab, every button, every sheet's buttons.
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const BASE=process.argv[3]||"http://127.0.0.1:8801", CODE=process.argv[4]||"sweep1", ONLY=(process.argv[5]||"").split(",").filter(Boolean);
const html=fs.readFileSync(process.argv[2],"utf8");
const out=[];const log=(...a)=>{const s=a.join(" ");out.push(s);console.log(s);};
let where="boot";
(async()=>{
 const lr=await fetch(BASE+"/api/login",{method:"POST",headers:{"Content-Type":"application/json","X-Yolkee":"1"},body:JSON.stringify({code:CODE,device:"Sweep iPhone"})});
 const cookie=(lr.headers.get("set-cookie")||"").split(";")[0];if(!cookie){log("Error: login failed",lr.status);process.exit(1);}
 const H={"X-Yolkee":"1",cookie,"Content-Type":"application/json"};
 const seed=async(p,b)=>{const r=await fetch(BASE+p,{method:"POST",headers:H,body:JSON.stringify(b)});return r.status;};
 log("seed",await seed("/api/goals",{title:"Run a 10k",area:"health",horizon:"short",due:"2026-12-01",steps:["Run 3x a week"]}),
   await seed("/api/travel",{trips:[{place:"Tokyo",start:"2026-11-20",end:"2026-11-27",items:[{kind:"flight",title:"UA 837 SFO → NRT",when:"2026-11-20T11:00"}]}]}));
 const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message||String(e);if(/Not implemented|navigation|Could not parse CSS/.test(m))return;log("Error["+where+"]:",m.slice(0,220));});
 const bad5=[];
 const dom=new JSDOM(html,{url:BASE+"/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,beforeParse(w){
   w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){},removeEventListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
   const ctx2d=new Proxy({},{get:(t,k)=>k==="measureText"?(()=>({width:10})):k==="createLinearGradient"||k==="createRadialGradient"||k==="createPattern"?(()=>({addColorStop(){}})):k==="getImageData"?(()=>({data:new Uint8ClampedArray(4)})):k==="canvas"?{width:100,height:100}:(typeof k==="string"&&/^[a-z]/.test(k)&&!/Style|font|line|global|text|shadow|filter|image/.test(k))?(()=>{}):t[k],set:(t,k,v)=>{t[k]=v;return true;}});
   w.HTMLCanvasElement.prototype.getContext=()=>ctx2d;w.HTMLCanvasElement.prototype.toBlob=function(cb){cb(new w.Blob(["x"],{type:"image/png"}));};w.HTMLCanvasElement.prototype.toDataURL=()=>"data:image/png;base64,";w.URL.createObjectURL=()=>"blob:x";w.URL.revokeObjectURL=()=>{};
   const ic=w.HTMLInputElement.prototype.click;w.HTMLInputElement.prototype.click=function(){if(this.type==="file"){w.__opened=(w.__opened||0)+1;return;}return ic.call(this);};w.open=()=>{w.__opened=(w.__opened||0)+1;return null;};
   w.navigator.clipboard={writeText:async()=>{}};w.Notification=undefined;
   w.__f=0;w.fetch=async(u,o={})=>{w.__f++;const url=new URL(String(u),BASE);if(/\/api\/(browser\/frame|events)/.test(url.pathname)){return new Promise(()=>{});}
     const h={...H,...(o.headers||{})};const r=await fetch(url,{method:o.method||"GET",headers:h,body:o.body});
     if(r.status>=500)bad5.push(`${r.status} ${o.method||"GET"} ${url.pathname} [${where}]`);return r;};
   w.EventSource=class{constructor(){}close(){}addEventListener(){}};
   w.addEventListener("error",e=>log("Error["+where+"]:",(e.message||"").slice(0,200)));
   w.addEventListener("unhandledrejection",e=>{const m=e.reason&&(e.reason.message||String(e.reason));if(/Please sign in|401|aborted/.test(m||""))return;log("REJ["+where+"]:",(m||"").slice(0,200));});
 }});
 const w=dom.window,d=w.document;const W=ms=>new Promise(r=>setTimeout(r,ms));
 let muts=0;new w.MutationObserver(m=>{muts+=m.length;}).observe(d.body,{subtree:true,childList:true,attributes:true,characterData:true});
 await W(3000);
 const SKIP=/sign out|log out|remove this|disconnect|forget|unpair|reset|delete all|erase|uninstall|quit|restart|update now|install|this device/i;
 const vis=e=>!e.closest("[hidden]")&&!e.disabled&&e.getAttribute("aria-hidden")!=="true";
 const label=e=>(e.getAttribute("aria-label")||e.textContent||e.id||e.className).replace(/\s+/g," ").trim().slice(0,40);
 const closeSheets=async()=>{for(let i=0;i<4;i++){const s=[...d.querySelectorAll(".scrim")].pop();if(!s)break;s.click();await W(120);}d.querySelectorAll(".sheet,.scrim").forEach(x=>x.remove());};
 const tap=async(b,ctx,back)=>{const m0=muts,f0=w.__f,h0=w.location.hash,o0=w.__opened||0,t0=d.querySelectorAll(".toast").length;where=ctx+" › "+label(b);
   try{b.click();}catch(e){log("Error["+where+"]:",e.message);}await W(380);
   const moved=w.location.hash!==h0;const did=muts!==m0||w.__f!==f0||moved||(w.__opened||0)!==o0;
   if(!did)log("DEAD ["+where+"]");if(moved&&back){w.location.hash=back;await W(900);}return did;};
 const tabs=ONLY.length?ONLY:["chat","inbox","calendar","drive","health","money","shopping","yolkee","goals","travel","news","insurance","mac","accounts","chats","settings"];
 for(const t of tabs){where=t;w.location.hash="#/"+t;await W(2200);const v=d.querySelector("#v-"+t);if(!v){log("Error: no view",t);continue;}
   const btns=[...v.querySelectorAll("button,[data-edit],[role=button],.tap")].filter(vis).filter((e,i,a)=>a.indexOf(e)===i);
   log(`== ${t}: ${btns.length} buttons`);if(!btns.length)log("   view text:",v.textContent.replace(/\s+/g," ").trim().slice(0,200));
   for(const b of btns.slice(0,70)){if(!b.isConnected||!vis(b)||SKIP.test(label(b)))continue;
     const s0=d.querySelectorAll(".sheet").length;await tap(b,t,"#/"+t);
     const sh=[...d.querySelectorAll(".sheet")];if(sh.length>s0){const top=sh.pop();const inner=[...top.querySelectorAll("button,.tap")].filter(vis).filter(e=>!e.classList.contains("navbtn"));
       for(const ib of inner.slice(0,14)){if(!ib.isConnected||!vis(ib)||SKIP.test(label(ib))||/^(save|done|add|remove|delete|send|buy|pay|confirm)$/i.test(label(ib)))continue;await tap(ib,t+" › "+label(b),"#/"+t);
         const s2=[...d.querySelectorAll(".sheet")];if(s2.length>sh.length+1){[...d.querySelectorAll(".scrim")].pop()?.click();await W(150);}}
       await closeSheets();}
     if(w.location.hash!=="#/"+t){w.location.hash="#/"+t;await W(900);}}
 }
 log("500s:",bad5.length?bad5.join(" | "):"none");
 process.exit(0);
})().catch(e=>{console.log("Error: sweep crashed",e.message);process.exit(1);});
