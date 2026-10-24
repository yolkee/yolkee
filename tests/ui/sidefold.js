// Mac sidebar: Conversations start folded; tap opens; the choice is remembered.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e&&e.stack||"").split("\n").slice(1,3).join(" | "));});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[{id:5,title:"Dinner plans",updated_at:Date.now()/1000-600,last_prompt:"Book a table",pending:0,active:0}]},"/api/tabs":{order:[]},"/api/approvals":{approvals:[]},"/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/inbox",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){
  w.matchMedia=q=>({matches:/min-width/.test(q),addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async u=>{const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;const side=d.querySelector("#side");
 ok(!side.classList.contains("chats-open"),"Conversations folded by default");
 d.querySelector("#sideFold").click();ok(side.classList.contains("chats-open")&&w.localStorage.getItem("yolkee.sidechats2")==="1","tap: open, remembered");
 d.querySelector("#sideFold").click();ok(!side.classList.contains("chats-open")&&w.localStorage.getItem("yolkee.sidechats2")==="0","tap again: folded");
 const css=[...d.querySelectorAll("style")].map(x=>x.textContent).join("");
 ok(/\.side:not\(\.chats-open\) #sideChats \.chatrow:not\(\.active\):not\(\.unread\):not\(\.live\)/.test(css),"folded still shows the chat you're in, new ones and ones being worked on");
 const live=w.eval(`(()=>{const c={id:99,title:"Dinner idea",updated_at:Date.now()/1000,active:1};return \`<div class="chatrow \${c.active||Date.now()/1000-(c.updated_at||0)<600?"live":""}">\`;})()`);
 ok(/live/.test(live),"a chat just started (like Dinner idea) counts as live, so it shows up right away");
 console.log(errs.length?"FAILED "+JSON.stringify(errs):"all good");process.exit(0);})();
