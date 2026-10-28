// Shopping & Travel: preferences on top, 6 months of history from email/texts; no search/buy entry; tap opens the source.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e&&e.stack||"").split("\n").slice(1,3).join(" | "));});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[{id:5,title:"Dinner plans",updated_at:Date.now()/1000-600,last_prompt:"Book a table",pending:0,active:0}]},"/api/tabs":{order:[]},
 "/api/purchases":{prefs:{sizes:"M tops",brands:["Muji"],stores:[],budget:"",avoid:"",notes:""},learned:{stores:["Amazon","Target"],cats:["Home"],brands:["Apple","Muji"],spend:[["Electronics",179],["Home",20]],avg:100},
   suggest:{brands:["Apple"],stores:["Amazon","Target"],sizes:[],budget:["Balanced"]},count:2,spent:199,pending:0,
   packages:[{id:"p1",what:"AirPods Pro",from:"Amazon",status:"shipped",eta:"2099-01-01",label:"Arriving Tue Oct 20",mail:"11"}],
   purchases:[{id:"11",day:"2026-10-02",store:"Amazon",what:"AirPods Pro",total:179,cur:"$",cat:"Electronics"},{id:"sms55",day:"2026-09-12",store:"Target",what:"Towels",total:20,cur:"$",cat:"Home"}]},
 "/api/shopping":{orders:[],searches:[],profile:{}},
 "/api/travel":{upcoming:[{id:"t1",title:"BOS → Savannah",place:"Savannah",start:"2099-02-12",end:"2099-02-18",items:[{kind:"flight",title:"B6 1123 BOS → SAV",when:"2099-02-12T08:00",where:"",conf:"ABC123"},{kind:"stay",title:"Harbor View Inn",when:"2099-02-12",where:"Savannah",conf:""},{kind:"plan",title:"Dinner with Ann",when:"2099-02-13T19:00",where:"",conf:"",note:"From your calendar"}],packing:[]}],past:[{id:"t0",title:"BOS → Tokyo",place:"Tokyo",start:"2026-08-03",end:"2026-08-10",items:[{kind:"flight",title:"UA 837",when:"2026-08-03T11:00",where:"",conf:""}],packing:[]}],calendar:[],mail:[],life:{prefs:{seat:"Aisle",airlines:[]},learned:{airlines:["United"],places:["Tokyo"],hotels:[]},suggest:{airlines:["United"],home_airport:["SFO"]},bookings:[{id:"12",day:"2026-08-03",kind:"flight",title:"UA 837 SFO → NRT",from:"United",place:"Tokyo",conf:"ABC123"}]}},
 "/api/mail/11":{subject:"Your Amazon order",from:"Amazon <a@amazon.com>",date:"Fri",body:"Order total $179"},
 "/api/messages/thread":{with:"Target",handle:"",group:false,messages:[{from:"Target",when:"Sat Sep 12",text:"Your order is confirmed"}]},
 "/api/prefs/shopping":{prefs:{sizes:"M tops",brands:["Muji","Patagonia"],stores:[],budget:"",avoid:"",notes:""}},"/api/prefs/travel":{prefs:{home_airport:"SFO",seat:"Aisle"}},"/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/shopping",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{if(o&&o.body)(w.__p=w.__p||[]).push([String(u),o.body]);const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;const top=()=>[...d.querySelectorAll(".sheet")].pop();
 let v=d.querySelector("#v-shopping");
 const secs=()=>[...v.children].map(x=>x.id||(x.querySelector("h3,.ed-h")||x).textContent.trim().slice(0,30));
 ok(v.querySelector(":scope>.large #shQuiz")&&/How do you like to shop/.test(v.querySelector(".large").textContent)&&!v.querySelector(".fq-hero"),"the quiz rides in the Shopping title card, no second banner");
 ok(!/Recent Orders/.test(v.textContent)&&!/About You/.test(v.textContent),"no order history: this page is about how to shop for you");
 const order=secs().join("|");ok(/^Shopping[\s\S]*\|Your Preferences[\s\S]*Orders/.test(order),"title + quiz → your preferences → orders ("+order+")");
 ok(/Arriving Tue/.test(v.textContent),"packages show when they arrive");
 v.querySelector("#shQuiz").click();await W(400);
 const card=()=>top().querySelector(".fq-card");
 ok(/top size/.test(card().textContent),"card 1: your top size");top().querySelector('[data-v="M"]').click();await W(350);
 ok(/Pants waist/.test(card().textContent),"card 2: pants");top().querySelector('[data-v="30"]').click();await W(350);
 ok(/Shoe size/.test(card().textContent),"card 3: shoes");top().querySelector('[data-v="9"]').click();await W(350);
 ok(/Clothes you usually buy/.test(card().textContent)&&/✦ Apple/.test(card().textContent),"brands: from your orders first (✦)");
 top().querySelector('[data-v="Uniqlo"]').click();top().querySelector("[data-next]").click();await W(350);
 ok(/Shoes you love/.test(card().textContent),"shoe brands");top().querySelector('[data-v="Nike"]').click();top().querySelector("[data-next]").click();await W(350);
 ok(/buy online/.test(card().textContent),"what you buy online");top().querySelector('[data-v="Electronics"]').click();top().querySelector("[data-next]").click();await W(350);
 top().querySelector("[data-skip]").click();await W(350);
 ok(/you go for/.test(card().textContent),"budget");top().querySelector('[data-v="Balanced"]').click();await W(350);
 ok(/matters most/.test(card().textContent),"what matters");top().querySelector('[data-v="Free returns"]').click();top().querySelector("[data-next]").click();await W(350);
 ok(top().querySelector(".fq-result")&&/Uniqlo/.test(top().textContent),"your profile at a glance");top().querySelector("[data-save]").click();await W(500);
 const sp=(w.__p||[]).filter(p=>p[0]==="/api/prefs/shopping").pop(),b=sp&&JSON.parse(sp[1]);
 ok(b&&b.sizes==="Tops M · Pants 30 · Shoes 9"&&b.brands.includes("Uniqlo")&&b.brands.includes("Nike")&&b.interests.join()==="Electronics"&&b.budget==="Balanced"&&/Free returns/.test(b.notes)&&b.quiz,"saved as your shopping preferences");
 w.location.hash="#/travel";await W(900);v=d.querySelector("#v-travel");
 ok(v.querySelector(":scope>.large #trQuiz")&&!v.querySelector(".fq-hero"),"the quiz rides in the Travel title card");
 const o2=secs().join("|");ok(/^Travel[\s\S]*\|Your Preferences[\s\S]*Coming Up/.test(o2)&&!/Last 6 Months/.test(v.textContent),"quiz → preferences → coming up; no past trips ("+o2+")");
 v.querySelector("#trQuiz").click();await W(400);
 ok(/home airport/.test(card().textContent)&&top().querySelector('[data-v="SFO"]')&&/✦ SFO/.test(card().textContent),"home airport: tap the suggestion");
 top().querySelector('[data-v="SFO"]').click();top().querySelector("[data-next]").click();await W(350);
 top().querySelector('[data-v="Aisle"]').click();await W(350);top().querySelector('[data-v="Economy"]').click();await W(350);
 ok(/Airlines/.test(card().textContent),"airlines");top().querySelector('[data-v="United"]').click();top().querySelector("[data-next]").click();await W(350);
 top().querySelector("[data-skip]").click();await W(350);top().querySelector('[data-v="Nonstop only"]').click();top().querySelector("[data-next]").click();await W(350);top().querySelector("[data-skip]").click();await W(350);
 top().querySelector("[data-save]").click();await W(500);
 const tp=(w.__p||[]).filter(p=>p[0]==="/api/prefs/travel").pop(),t=tp&&JSON.parse(tp[1]);
 ok(t&&t.home_airport==="SFO"&&t.seat==="Aisle"&&t.cabin==="Economy"&&t.airlines.join()==="United"&&t.notes==="Nonstop only"&&t.quiz,"saved as your travel preferences");
 w.eval('toast("The string did not match the expected pattern.")');ok(!/expected pattern/.test(d.querySelector(".toast").textContent),"never a raw browser error in a toast");
 console.log(errs.length?"FAILED "+JSON.stringify(errs):"all good");process.exit(0);})();
