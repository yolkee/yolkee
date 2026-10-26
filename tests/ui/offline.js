// Mac off: every page you opened still opens from this phone's copy, a soft banner says how old it is,
// a goal check-in waits on the phone and syncs when the Mac is back; private things are never kept.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e&&e.stack||"").split("\n").slice(1,3).join(" | "));});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
 "/api/chats":{chats:[]},"/api/tabs":{order:[]},"/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}},
 "/api/goals":{goals:[{id:"g1",title:"Sleep by 11",remind:"23:00",times:["23:00"],days:[0,1,2,3,4,5,6],score:80,streak:3,today:"",planned_today:true}],score:80,done:[]},
 "/api/goals/g1/check":{goal:"Sleep by 11",score:85,streak:4,today:"done"}};
let macOn=true;const posts=[];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/goals",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  require("fake-indexeddb/auto");w.indexedDB=globalThis.indexedDB;w.IDBKeyRange=globalThis.IDBKeyRange;
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{if(!macOn)throw new TypeError("Load failed");if(o&&o.method==="POST")posts.push([String(u),o.body]);const p=String(u).split("?")[0];
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 ok(/Sleep by 11/.test(d.querySelector("#v-goals").textContent),"online: Goals loads");
 ok(!w.eval('DEV.ok("/api/wallet")||DEV.ok("/api/logins")||DEV.ok("/api/money")||DEV.ok("/api/vault")||DEV.ok("/api/approvals")||DEV.ok("/api/health/records")'),"passwords, wallet, money, vault, approvals, health documents: never kept on the phone");
 ok(w.eval('DEV.ok("/api/goals")&&DEV.ok("/api/chats/5")&&DEV.ok("/api/food")'),"pages and chats are kept");
 await W(300);
 macOn=false;await w.eval("ping()");w.eval('MEM_CLEAR=Object.keys(MEM).forEach(k=>delete MEM[k])');
 w.location.hash="#/inbox";await W(300);w.location.hash="#/goals";await W(1200);
 const v=d.querySelector("#v-goals");
 ok(/Sleep by 11/.test(v.textContent)&&!v.querySelector(".fail"),"Mac off: Goals still opens from the phone's copy");
 const ob=d.querySelector("#offline");ok(ob.hidden&&/^Saved /.test(d.querySelector("#navSub em").textContent),"no Mac-offline banner: the top just says how old the saved copy is");
 v.querySelector("[data-gchk]").click();await W(600);
 ok(/Syncs when your Mac is back/.test(d.querySelector(".toast")?.textContent||""),"check in offline: saved on this phone");
 ok(JSON.parse(w.localStorage.getItem("yolkee.wq")||"[]").length===1,"the check-in waits in the queue");
 await W(1500);ok(v.querySelector("[data-gchk].on"),"…and still shows as done after the page redraws");
 w.eval('OFF.queue("What should I eat tonight?")');await W(100);
 ok(!d.querySelector(".toast .toast-act")&&JSON.parse(w.localStorage.getItem("yolkee.queue")||"[]")[0]?.prompt==="What should I eat tonight?","a message sent with the Mac off: kept, no pop-up");
 const ctx=await w.eval("OFF.context()");ok(/Sleep by 11/.test(ctx),"the iPhone's AI gets what this phone knows (goals, plans, likes)");
 const qid=JSON.parse(w.localStorage.getItem("yolkee.queue"))[0].id;
 w.eval(`OFF.asking={q:"What should I eat tonight?",qid:${qid},ts:Date.now()}`);Object.defineProperty(w.navigator,"clipboard",{value:{readText:async()=>"Salmon bowl, light on rice."},configurable:true});
 w.eval("OFF.answerSheet()");await W(300);[...d.querySelectorAll(".sheet")].pop().querySelector("#oaPaste").click();await W(200);
 ok(/Salmon bowl/.test([...d.querySelectorAll(".sheet")].pop().textContent)&&JSON.parse(w.localStorage.getItem("yolkee.offans"))[0].a.startsWith("Salmon"),"back from Shortcuts: paste the answer, it's shown and kept");
 ok(JSON.parse(w.localStorage.getItem("yolkee.queue"))[0]?.ans?.startsWith("Salmon"),"answered on iPhone: kept with its answer, so the Mac isn't asked again");
 [...d.querySelectorAll(".scrim")].forEach(x=>x.click());await W(300);
 // the iPhone app: Apple's on-device AI answers right in the page, no Shortcut
 w.YOLKEE_NATIVE={ai:true,ask:async p=>/My question: Any plans/.test(p)?"Dinner with Sam at 7.":"?"};
 w.eval('OFF.askPhone("Any plans tonight?")');await W(400);
 ok(/Dinner with Sam/.test([...d.querySelectorAll(".sheet")].pop()?.textContent||"")&&JSON.parse(w.localStorage.getItem("yolkee.offans"))[0].a.startsWith("Dinner"),"iPhone app: on-device AI answers in place, and it's kept");
 [...d.querySelectorAll(".scrim")].forEach(x=>x.click());await W(300);delete w.YOLKEE_NATIVE;
 macOn=true;await w.eval("ping()");await W(800);
 ok(posts.some(p=>p[0]==="/api/goals/g1/check"&&/done/.test(p[1])),"Mac back: the check-in goes through");
 ok(JSON.parse(w.localStorage.getItem("yolkee.wq")||"[]").length===0&&d.querySelector("#offline").hidden,"queue empty, banner gone");
 ok(/Synced 1 change/.test(d.querySelector(".toast")?.textContent||""),"and it says so");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
