// A routine offered in a chat that read private info: the same card, with one line asking to check What; you
// unlock it right there by tapping Create (no new chat needed).
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];let body={};if(o?.method==="POST")posts.push([p,JSON.parse(o.body||"{}")]);
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[]};else if(p==="/api/jobs"&&o?.method==="POST")body={job:{id:"j1",title:"GitHub trending"}};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const w=dom.window,d=w.document;
  const box=d.createElement("div");d.body.appendChild(box);
  box.innerHTML=w.eval(`rtCardHTML({type:"routine",title:"GitHub trending",prompt:"Every morning, GitHub's hottest repos, explained.",every:"daily",at:"07:30",check:true,uses:["GitHub's trending page"]},"t9")`);
  ok(/This chat read your private info\. Check What before you create it\./.test(box.textContent)&&/GitHub's hottest repos/.test(box.textContent)&&/GitHub's trending page/.test(box.textContent),"the card, with its What and Uses, and one line asking to check");
  box.querySelector("[data-rtgo]").click();await W(300);
  ok(posts.some(p=>p[0]==="/api/jobs"&&p[1].title==="GitHub trending"&&p[1].every==="daily")&&/Created/.test(box.textContent)&&!box.querySelector(".rt-check"),"Create right here: made, no new chat");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
