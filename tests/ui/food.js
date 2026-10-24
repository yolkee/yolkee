// Food: a playful 1-minute card quiz → your food profile (allergies first); edit any part by tapping.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e&&e.stack||"").split("\n").slice(1,3).join(" | "));});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[{id:5,title:"Dinner plans",updated_at:Date.now()/1000-600,last_prompt:"Book a table",pending:0,active:0}]},"/api/tabs":{order:[]},"/api/food":{prefs:{allergies:[],diet:"",avoid:[],loves:[],spice:"",cuisines:[],quiz_at:0},meals:{totals:{kcal:0}}},"/api/prefs/food":{prefs:{}},"/api/approvals":{approvals:[]},"/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/food",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{if(o&&o.body!==undefined)(w.__p=w.__p||[]).push([String(u),o.body]);const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 const v=d.querySelector("#v-food");ok(v&&!v.hidden&&/What do you love to eat/.test(v.textContent),"Food page: the quiz invites you first");
 ok(v.querySelector(":scope>.large #fqGo")&&!v.querySelector(".fq-hero"),"the quiz rides in the Food title card, no second banner");
 ok([...d.querySelectorAll(".navrow[data-nav], .tabs .tab[data-tab]")].some(x=>(x.dataset.nav||x.dataset.tab)==="food"),"Food is a tab, next to Shopping");
 d.querySelector("#fqGo").click();await W(400);const sh=()=>[...d.querySelectorAll(".sheet")].pop();
 ok(/Any food allergies/.test(sh().textContent)&&sh().querySelectorAll(".fq-tile").length===9,"card 1: allergies, picture tiles");
 sh().querySelector('[data-v="Peanuts"]').click();sh().querySelector('[data-v="Shellfish"]').click();sh().querySelector("[data-next]").click();await W(300);
 ok(/How do you eat/.test(sh().textContent),"card 2: how you eat");sh().querySelector('[data-v="Pescatarian"]').click();await W(400);
 let foods=0;for(let k=0;k<8;k++){const c=sh().querySelector(".fq-food");if(!c)break;foods++;c.querySelector(k===0?'[data-f="no"]':k===3?'[data-f="love"]':'[data-f="ok"]').click();await W(320);}
 ok(foods===8,"8 food cards, one tap each");
 ok(/How spicy/.test(sh().textContent),"then spice");sh().querySelector('[data-v="Medium"]').click();await W(400);
 sh().querySelector('[data-v="Japanese"]').click();sh().querySelector("[data-next]").click();await W(400);
 const r=sh().querySelector(".fq-result");ok(r&&/Peanuts/.test(r.textContent)&&/Raw fish/.test(r.textContent)&&/Cilantro/.test(r.textContent)&&/Japanese/.test(r.textContent),"your profile, at a glance");
 ok(sh().querySelector(".fq-bar i").style.width==="100%","progress bar full");
 sh().querySelector("[data-save]").click();await W(500);
 const p=(w.__p||[]).filter(x=>x[0]==="/api/prefs/food").pop(),b=p&&JSON.parse(p[1]);
 ok(b&&b.allergies.join()==="Peanuts,Shellfish"&&b.diet==="Pescatarian"&&b.avoid.join()==="Cilantro"&&b.loves.join()==="Raw fish"&&b.spice==="Medium"&&b.cuisines.join()==="Japanese"&&b.quiz,"saved as your food preferences");
 ok(d.querySelector(".confetti"),"a little celebration");
 console.log(errs.length?"FAILED "+JSON.stringify(errs):"all good");process.exit(0);})();
