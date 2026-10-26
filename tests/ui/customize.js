// Yours to build: Ask shortcuts (up to 6, library + your own) and the iPhone tab bar (long-press to move tabs).
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},"/api/shortcuts":{home:null,custom:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/main",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method==="POST"){posts.push([p,o.body]);const b=JSON.parse(o.body||"{}");return J(p==="/api/shortcuts"?b:p==="/api/tabs"?{order:b.order}:{ok:true});}return J(R[p]||{});};
  const J=x=>({ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(x))});
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
const sheetBtn=(d,re)=>[...d.querySelectorAll(".asheet button, .sheet button")].find(b=>re.test(b.textContent));
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 // the shortcuts live in one place: a row above Chat's field (Home has none)
 const chips=[...d.querySelectorAll("#askRow .ask-c[data-p]")];ok(chips.length===6&&!d.querySelector("#askRow").hidden&&d.querySelector("#askAll"),"Chat: your 6 shortcuts in a row above the field, then All");
 const all=async()=>{d.querySelector("#askAll").click();await W(250);return [...d.querySelectorAll(".sheet")].pop();};
 let sh=await all();ok(sh.querySelectorAll("#askGrid .ask-t[data-p]").length>=18&&sh.querySelector("#askNew"),"All: every shortcut, plus Your Own");
 sh.querySelector("#askNew").click();await W(300);let s2=[...d.querySelectorAll(".sheet")].pop();s2.querySelector("#anL").value="Morning Run";s2.querySelector("#anP").value="Plan a 5k route near home";s2.querySelector(".navbtn.r").click();await W(900);
 ok(/Morning Run/.test(d.querySelector("#askGrid")?.textContent||"")||/Morning Run/.test(d.querySelector("#askRow").textContent),"your own shortcut shows up");
 let sp=posts.filter(p=>p[0]==="/api/shortcuts").pop();ok(sp&&JSON.parse(sp[1]).custom[0].label==="Morning Run","saved for every device");
 [...d.querySelectorAll(".scrim")].forEach(x=>x.click());await W(300);
 // the ones you use most move to the front
 for(let i=0;i<3;i++){w.eval('setChat(null);S.msgs=[];history.replaceState(null,"","#/chat/main");route()');await W(400);sh=await all();sh.querySelector('#askGrid [data-id="translate"]').click();await W(400);}
 w.eval('setChat(null);S.msgs=[];history.replaceState(null,"","#/chat/main");route()');await W(500);w.eval("askPaint()");await W(100);
 const first=d.querySelector("#askRow .ask-c")?.dataset.id;ok(first==="translate"&&d.querySelectorAll("#askRow .ask-c[data-p]").length===6,"most-tapped comes first, 6 in the row ("+first+")");
 await W(600);sp=posts.filter(p=>p[0]==="/api/shortcuts").pop();ok(sp&&JSON.parse(sp[1]).uses.translate>=3,"tap counts saved");
 const tk=posts.filter(p=>p[0]==="/api/tasks").pop();ok(tk&&/Ask me what you need first/.test(JSON.parse(tk[1]).prompt)&&JSON.parse(tk[1]).label==="Translate"&&!d.querySelector("#input").value,"an ask that needs details: Yolkee asks you in the chat (no keyboard to fill in)");
 // the iPhone's four tabs are the same for everyone: a long-press moves nothing and pops nothing up
 const LP=async el=>{const e=new w.Event("touchstart",{bubbles:true});e.touches=[{clientX:10,clientY:10}];e.changedTouches=e.touches;el.dispatchEvent(e);await W(600);const e2=new w.Event("touchend",{bubbles:true});e2.touches=[];e2.changedTouches=[{clientX:10,clientY:10}];el.dispatchEvent(e2);};
 await LP(d.querySelector('.tabs .tab[data-tab="home"]'));ok(!d.querySelector(".asheet")&&!d.querySelector('.tabs .tab[data-tab="home"]').classList.contains("pt-off"),"long-press a tab: it stays, nothing pops up");
 await LP(d.querySelector('.tabs .tab[data-tab="yolkee"]'));ok(!d.querySelector(".asheet")&&!d.querySelector(".sheet"),"Me stays put, nothing pops up");
 w.openDrawer();await W(300);ok([...d.querySelectorAll("#drawer .dr-list .dr-row")].some(r=>/Shopping/.test(r.textContent)),"every other page is in the drawer");
 console.log(errs.length?"FAILED "+JSON.stringify(errs):"all good");process.exit(0);})();
