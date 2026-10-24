// Chat lists: a chat still working says "Working"; a finished one doesn't (its new answer gets the +1).
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e&&e.stack||"").split("\n").slice(1,3).join(" | "));});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000;
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
 "/api/chats":{chats:[{id:5,title:"Dinner plans",updated_at:now-60,last_prompt:"Book a table",pending:0,active:1,unread:0},
  {id:6,title:"Trip ideas",updated_at:now-120,last_prompt:"Find a beach",pending:0,active:0,unread:1}]},
 "/api/tabs":{order:[]},"/api/approvals":{approvals:[]},"/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/inbox",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){
  w.matchMedia=q=>({matches:/min-width/.test(q),addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async u=>{const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 await w.eval("loadSideChats()");await W(200);
 const row=id=>d.querySelector(`#sideChats .chatrow[data-id="${id}"]`);
 ok(row(5)?.querySelector(".cr-work")?.textContent==="Working","sidebar: the chat still working says Working");
 ok(row(6)&&!row(6).querySelector(".cr-work")&&row(6).querySelector(".cr-n"),"sidebar: the finished chat has no Working, just its +1");
 const page=w.eval(`chatRowHTML(${JSON.stringify(R["/api/chats"].chats[0])})+"|"+chatRowHTML(${JSON.stringify(R["/api/chats"].chats[1])})`).split("|");
 ok(/cr-work">Working</.test(page[0])&&!/cr-work/.test(page[1]),"Chats page: Working only on the one still going");
 console.log(errs.length?"FAILED "+JSON.stringify(errs):"all good");process.exit(0);})();
