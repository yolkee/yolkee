// People → New Group: the form opens right under the row (type a name, tap them); Create opens the group as a chat.
// A group is a chat (listed in Chats, kept by Clear All); its first message opens Messages with everyone; Leave from inside.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000;
const P=(n,h)=>({key:h,name:n,handle:h,relation:"",phones:[h],emails:[],last:now-3600,about:[],likes:[],gifts:[],notes:[]});
const G={id:"g1",name:"Family",members:[{handle:"+15550001",name:"Mom Lee"},{handle:"+15550002",name:"Dad Lee"}]};
let started=false;
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
 "/api/friends":{on:false},"/api/people":{people:[P("Mom Lee","+15550001"),P("Dad Lee","+15550002"),P("Sam Park","+15550003")],book:[],groups:[G],remind:7,contacts:true},
 "/api/people/groups/g1":{...G,chat:false,messages:[]},"/api/people/groups":{id:"g2",name:"Climbing",members:[]}};
const LIST={groups:[G]};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/friends",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});w.localStorage.setItem("yolkee.seen","x");
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.HTMLAnchorElement.prototype.click=function(){if(this.href.startsWith("sms:"))w.__sms=this.href;};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.body)(w.__p=w.__p||[]).push([p,o.body]);
    if(p==="/api/people/groups"&&!(o&&o.method==="POST"))return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(LIST))};
    if(p==="/api/people/groups/g1/send")return {ok:false,status:409,headers:{get:()=>"application/json"},json:async()=>({start:true})};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 const v=d.querySelector("#v-friends");
 ok(/Groups/.test(v.textContent)&&v.querySelector('[data-gp="g1"]')&&/Mom, Dad/.test(v.querySelector('[data-gp="g1"]').textContent),"People shows your groups, with who's in them");
 d.querySelector("#pplGroup").click();await W(300);
 let sh=v.querySelector("#gpInline");ok(sh&&!sh.hidden&&sh.querySelector("#gpQ")&&!d.querySelector(".sheet")&&!sh.querySelector("[data-gh]"),"New Group: opens right under its row (no pop-up), a To: field");
 sh.querySelector("#gpName").value="Climbing";
 const type=async t=>{const q=sh.querySelector("#gpQ");q.value=t;q.dispatchEvent(new w.Event("input"));await W(100);};
 for(const [t,h] of [["Da","+15550002"],["Sa","+15550003"]]){await type(t);sh.querySelector(`[data-gh="${h}"]`).click();await W(100);}
 ok(sh.querySelectorAll(".gp-chip").length===2&&sh.querySelector("#gpQ").value===""&&!sh.querySelector("#gpMake").disabled,"type a name, tap them: a chip, and the field clears");
 sh.querySelector("#gpMake").click();await W(500);
 const made=(w.__p||[]).find(p=>p[0]==="/api/people/groups");ok(made&&/"Climbing"/.test(made[1])&&/15550002/.test(made[1])&&/15550003/.test(made[1]),"Create saves the name and the people");
 ok(/^#\/group\/g2/.test(w.location.hash),"…and opens the group as a chat");
 w.location.hash="#/group/g1";await W(900);const gv=d.querySelector("#v-group");
 ok(gv&&!gv.hidden&&/Family/.test(gv.textContent)&&gv.querySelector("#gcSend")&&gv.querySelector("#gcAsk"),"a group chat: write to everyone, or ask Yolkee to plan");
 gv.querySelector("#gcT").value="Dinner Sunday?";gv.querySelector("#gcSend").click();await W(400);
 ok(w.__sms&&/addresses=%2B15550001,%2B15550002/.test(w.__sms)&&/Dinner%20Sunday/.test(w.__sms),"not in Messages yet: Messages opens with everyone and your text");
 w.location.hash="#/chats";await W(900);const cv=d.querySelector("#v-chats");
 ok(cv.querySelector('[data-gopen="g1"]'),"the group sits in Chats with your other chats");
 w.location.hash="#/group/g1";await W(900);
 d.querySelector("#v-group .gpc-more").click();await W(200);[...d.querySelectorAll(".asheet button")].find(b=>b.textContent==="Leave Group").click();await W(200);
 ok([...d.querySelectorAll(".asheet button")].some(b=>b.textContent==="Leave and Say Bye"),"Leave: with a goodbye, or quietly");
 [...d.querySelectorAll(".asheet button")].find(b=>b.textContent==="Leave Quietly").click();await W(500);
 ok((w.__p||[]).some(p=>p[0]==="/api/people/groups/g1"&&/"delete":true/.test(p[1]))&&/^#\/chats/.test(w.location.hash),"…Leave Quietly: out of your chats");
 console.log(errs.length?"errors: "+JSON.stringify(errs):"all good");process.exit(0);})();
