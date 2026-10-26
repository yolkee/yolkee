// A new chat opens like a friend who knows you: a question from memory (not "What's on your mind?"), and your
// answer goes with that question, so the reply knows what you're answering.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[],posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
 "/api/chats":{chats:[],main:null},"/api/tabs":{order:[]},"/api/home":{items:[],people:[],opener:"How did the climbing session go on Saturday?"},
 "/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}},"/api/voice/settings":{voices:[]},
 "/api/tasks":{id:5,chat_id:3,position:0},"/api/chats/3":{chat:{id:3,title:"New chat"},messages:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method==="POST")posts.push([p,o.body]);
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{ok:true}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 w.location.hash="#/chat/3";await W(1200);
 const ce=d.querySelector("#msgs .ce");
 ok(ce&&/climbing session/.test(ce.textContent)&&!/on your mind/.test(ce.textContent),"a new chat opens with a question from memory");
 const f=d.querySelector("#input");f.value="Pretty good, sent my first V4!";f.dispatchEvent(new w.Event("input",{bubbles:true}));
 d.querySelector("#send").click();await W(600);
 const t=posts.find(p=>p[0]==="/api/tasks");
 ok(t&&JSON.parse(t[1]).opener==="How did the climbing session go on Saturday?","the answer is sent with the question it answers");
 R["/api/home"]={items:[],people:[]};
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
