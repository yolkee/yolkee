// A phone that kept an older page (the iPhone app shows its saved copy first) reloads to the Mac's new page: on the iPhone it waits for the app to fetch it, and tries 3 times at most.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
let html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
const boot=(have,want)=>new JSDOM(html.replace('<meta charset="utf-8">',`<meta charset="utf-8"><meta name="yolkee-page" content="${have}">`),
 {url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[],version:"1",page:want},"/api/chats":{chats:[]}};
  w.fetch=async(u)=>{const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
(async()=>{
 let d=boot("new","new");await W(2500);
 ok(d.window.sessionStorage.getItem("yolkee.pageTry")===null,"the current page: no reload");
 d=boot("old","new");await W(2500);
 ok(JSON.parse(d.window.sessionStorage.getItem("yolkee.pageTry")).tag==="new","an older page: it reloads for the new one");
 ok(d.window.pageIsCurrent("new")===false&&d.window.pageIsCurrent("new")===false&&d.window.pageIsCurrent("new")===true,"…3 tries at most, so a phone that can't fetch it never loops");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
