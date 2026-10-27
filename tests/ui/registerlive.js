// A meeting you have to register for says Register; when mail arrives (Zoom's confirmation with your own link), the
// calendar on screen looks again by itself and the button turns into Join, with no refresh by hand.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const d0=new Date(Date.now()+86400000);const day=`${d0.getFullYear()}-${String(d0.getMonth()+1).padStart(2,"0")}-${String(d0.getDate()).padStart(2,"0")}`;
let registered=false,es=null;
const ev=()=>({id:"e1",title:"Lab training",start:`${day}T23:00:00`,end:`${day}T23:30:00`,calendar:"Work",color:"#ff2d55",
  join:registered?{kind:"join",url:"https://example.zoom.us/w/930?tk=x",app:"Zoom",label:"Join Zoom"}:{kind:"join",url:"https://example.zoom.us/meeting/register/abc",app:"Zoom",label:"Register on Zoom",register:true}});
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/calendar",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u)=>{const p=String(u).split("?")[0];let body={};
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[]};else if(p==="/api/calendar")body={allowed:true,events:[ev()]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{constructor(){es=this;}close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2800);const d=dom.window.document;
  dom.window.eval(`CAL.sel="${day}";CAL.month=new Date(${d0.getFullYear()},${d0.getMonth()},1);renderCal()`);await new Promise(r=>setTimeout(r,600));const pill=()=>d.querySelector("#v-calendar [data-join]");
  ok(pill()&&/Register/.test(pill().textContent)&&pill().hasAttribute("data-reg"),"a registration link says Register");
  registered=true;es.onmessage({data:JSON.stringify({type:"mail",new:1})});await W(600);
  ok(pill()&&/Join/.test(pill().textContent)&&/\/w\/930/.test(pill().dataset.join),"the confirmation arrives: Join, with your own link, by itself");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
