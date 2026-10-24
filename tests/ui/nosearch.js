// Clean pages: no search bars anywhere (Ask Yolkee does that), About you has just Home and Work, and first-run
// setup has a "Your Chrome" step.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000;const posts=[];
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
 "/api/chats":{chats:[]},"/api/tabs":{order:[]},"/api/mail-important":{items:[{id:"1",from:"Ann",subject:"Hi",why:"Lunch?",ts:now,src:"email"}]},
 "/api/notebook":{items:[{id:"n1",kind:"note",title:"Milk",preview:"",ts:now}]},"/api/home":{items:[],people:[]},
 "/api/profile":{first:"Jordan",phone:"",email:"",address_fields:{Home:{street:"1 Main St",city:"Boston"},Other:{street:"9 Side St"}},addresses:{Home:"1 Main St, Boston"}},
 "/api/chrome":{connected:false,installed:true,ready:false,use:true},"/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}},"/api/voice/settings":{voices:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/inbox",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method==="POST")posts.push([p,o.body]);
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{ok:true}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 for(const t of ["inbox","notes","money","health"]){w.location.hash="#/"+t;await W(700);
   ok(!d.querySelector(`#v-${t} .sbar`)&&!d.querySelector(`#v-${t} input[type=search]`),`${t}: no search bar`);}
 w.location.hash="#/yolkee";await W(2500);const ab=d.querySelector("#aboutYou");
 const rows=[...ab.querySelectorAll("[data-addr]")].map(r=>r.dataset.addr);
 ok(rows.join()==="Home,Work"&&/Add/.test(ab.querySelector('[data-addr="Work"]').textContent),"About you: just Home and Work (Work: Add)");
 ok(!/Add Address|Other/.test(ab.textContent),"no Add Address, no Other");
 w.eval("ST.i=ST.steps.indexOf('chrome');startDraw()");await W(600);const st=d.querySelector("#v-start");
 ok(/Your Chrome/.test(st.textContent)&&st.querySelector("#stChGo"),"first-run setup: Your Chrome step");
 st.querySelector("#stChGo").click();await W(200);ok(posts.some(p=>p[0]==="/api/chrome"&&/setup/.test(p[1])),"Open: Chrome's Extensions on the Mac");
 R["/api/chrome"]={connected:true,ready:true,installed:true,use:true,email:"me@example.com"};await W(2400);
 ok(/Chrome connected/.test(st.textContent)&&/me@example.com/.test(st.textContent),"connects: ✓ with your Chrome profile");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
