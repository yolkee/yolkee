// Picking a color: the avatar above changes as you tap, Cancel puts it back, Done keeps it, and the Color row says the new one.
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee",color:"yellow"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},"/api/memory":{memory:[]},
 "/api/identity/knowledge":{percent:40,topics:[{key:"work",label:"Work or school",known:false,count:0}]},"/api/approvals":{approvals:[]},"/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/yolkee",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];
   if(p==="/api/identity"&&o&&o.body){const c=JSON.parse(o.body).color;if(c){R[p].fields.color=c;R["/api/state"].agent.color=c;}}
   return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;const top=()=>[...d.querySelectorAll(".sheet")].pop();
 const C=k=>w.eval(`COLORS.${k}.c[2]`), face=()=>d.querySelector(".kn-face")?.innerHTML||"";
 w.eval('api("/api/identity/knowledge").then(k=>knowSheet(k))');await W(500);
 ok(face().includes(C("yellow")),"the avatar above starts in your color");
 const pickColor=async k=>{d.querySelector("#editColor").click();await W(300);top().querySelector(`[data-cid="${k}"]`).click();await W(100);};
 await pickColor("blue");ok(face().includes(C("blue"))&&!face().includes(C("yellow")),"tap Blue: the avatar above turns blue right away");
 top().querySelector(".navbtn.l").click();await W(300);ok(face().includes(C("yellow")),"Cancel: it goes back");
 await pickColor("blue");top().querySelector(".navbtn.r").click();await W(900);
 ok(R["/api/state"].agent.color==="blue","Done saves it");
 ok(face().includes(C("blue")),"Done: the avatar above stays blue");
 ok(/Blue/.test(top().querySelector("#editColor")?.textContent||""),"the Color row in the open sheet says Blue");
 ok(d.querySelectorAll("#pf-assistant").length===1,"one set of assistant rows, not a stale copy");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
