// Home: while Yolkee barely knows you, Right Now offers to get to know you (tap → a chat, × → gone until tomorrow).
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e&&e.stack||"").split("\n")[1]);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const run=async(pct,pre)=>{const calls=[];
  const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
  const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
   "/api/home":{greeting:"Good morning",line:"",items:[],people:[]},"/api/identity/knowledge":{percent:pct,topics:[],facts:0},
   "/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}},"/api/chats":{chats:[]},"/api/tabs":{order:[]},"/api/approvals":{approvals:[]}};
  const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
   beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
    if(pre)w.localStorage.setItem("yolkee.knowLater",pre);
    w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
    w.fetch=async(u,o)=>{const p=String(u).split("?")[0];calls.push(p+(o&&o.body?" "+o.body:""));
      return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
    w.EventSource=class{close(){}addEventListener(){}};}});
  await new Promise(r=>setTimeout(r,2500));return {d:dom.window.document,w:dom.window,calls};};
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{
 let {d,w,calls}=await run(10);
 ok(/Get to Know You/.test(d.querySelector("#forYou")?.textContent||""),"barely knows you: Right Now offers to get to know you");
 d.querySelector('[data-fy="know"]').click();await W(600);
 ok(calls.some(c=>/Get to know me, like a new friend/.test(c)),"Sure → a chat where it asks one question at a time");
 ok(w.localStorage.getItem("yolkee.knowLater")===w.eval("ymd(new Date())"),"…and it doesn't ask again today");
 ({d,w}=await run(10));d.querySelector('[data-fyx="know"]').click();await W(100);
 ok(!d.querySelector('[data-fy="know"]')&&w.localStorage.getItem("yolkee.knowLater"),"× → gone until tomorrow");
 ({d}=await run(10,(()=>{const x=new Date();return `${x.getFullYear()}-${String(x.getMonth()+1).padStart(2,"0")}-${String(x.getDate()).padStart(2,"0")}`;})()));
 ok(!d.querySelector('[data-fy="know"]'),"said not now today: Home stays quiet");
 ({d}=await run(70));ok(!d.querySelector('[data-fy="know"]'),"knows you well: no invitation");
 console.log(errs.length?"FAILED "+JSON.stringify(errs):"all good");process.exit(0);})();
