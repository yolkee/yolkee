// After an update: confetti and a What's New page on each device (once), with a switch to stop automatic updates.
// Answers in the chat have no little face beside them (who you talk to is already at the top).
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000;
const R={"/api/ping":{ok:true,authed:true,build:"dev-abc1234-2"},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
 "/api/chats":{chats:[{id:5,title:"Dinner",updated_at:now-60,last_prompt:"Hi",pending:0,active:0}]},"/api/tabs":{order:[]},
 "/api/chats/5":{chat:{id:5,title:"Dinner"},messages:[{id:9,prompt:"Hi",status:"done",result:"Hello there!",steps:[],approvals:[],files:[],attachments:[],created_at:now-60}]},
 "/api/whatsnew":{build:"dev-abc1234-2",at:now-120,items:["No face beside answers","A cleaner keyboard","What's New after every update"],dev:true,auto:true,here:false}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/5",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.localStorage.setItem("yolkee.seen","dev-old0000-1");
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{if(o&&o.body)(w.__p=w.__p||[]).push([String(u),o.body]);const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{const d=dom.window.document,w=dom.window;let conf=false;for(let i=0;i<35;i++){await W(100);conf=conf||!!d.querySelector(".confetti");}
 const sh=[...d.querySelectorAll(".sheet")].find(s=>/What's New/.test(s.textContent));
 ok(sh&&/You're up to date/.test(sh.textContent)&&/A cleaner keyboard/.test(sh.textContent),"a new version: What's New with this version's changes");
 ok(conf,"…and confetti");
 ok(w.localStorage.getItem("yolkee.seen")==="dev-abc1234-2","remembered on this device: only once");
 const a=sh&&sh.querySelector("#wnAuto");ok(a&&a.checked&&!a.disabled,"Update Automatically is on, and can be turned off from the phone");
 a.checked=false;a.dispatchEvent(new w.Event("change"));await W(300);
 ok((w.__p||[]).some(p=>p[0]==="/api/dev"&&/"auto":false/.test(p[1])),"turning it off saves it");
 ok(d.querySelector(".they")&&!d.querySelector(".they .av"),"answers have no face beside them");
 console.log(errs.length?"errors: "+JSON.stringify(errs):"all good");process.exit(0);})();
