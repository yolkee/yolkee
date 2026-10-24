// Shopping → Orders: each order is one card — store logo, the real item, when it comes, and a status line
// Ordered → Shipped → Out for Delivery → Delivered (pickup and delays shown too). Log a Meal: take or choose a photo.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
 "/api/shopping":{orders:[{id:"o1",title:"Sony WH-1000XM6",store:"Best Buy",status:"shipped",eta:"2026-10-22"}],searches:[]},
 "/api/purchases":{prefs:{quiz_at:1},learned:{},suggest:{},purchases:[],packages:[
  {id:"p1",what:"Anker USB-C charger",from:"Amazon",carrier:"UPS",status:"out_for_delivery",label:"Arriving today",mail:"11"},
  {id:"p2",what:"",from:"Target",status:"delivered",label:"Delivered 2:14 PM",mail:"12"},
  {id:"p3",what:"Running shoes",from:"Nike",status:"ready_for_pickup",label:"Ready for pickup · code 4821",code:"4821",where:"Amazon Locker - Hub",mail:"13"},
  {id:"p4",what:"Desk lamp",from:"IKEA",status:"delayed",label:"Delayed",mail:"14"}]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/shopping",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async u=>{const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{ok:true}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2600);const d=dom.window.document,v=d.querySelector("#v-shopping");
 const cards=[...v.querySelectorAll(".sh-card")];ok(cards.length===5,"one card per order (Yolkee's and from your emails)");
 const c=t=>cards.find(x=>x.textContent.includes(t));
 const anker=c("Anker");ok(anker&&/Arriving today/.test(anker.textContent)&&/UPS/.test(anker.textContent)&&anker.querySelectorAll(".sh-line i.on").length===2&&anker.querySelector(".sh-line i.now em").textContent==="Out for Delivery","Anker charger: out for delivery, line at step 3, carrier UPS");
 const tgt=c("Target");ok(tgt&&/Your Target order/.test(tgt.textContent)&&tgt.classList.contains("done")&&tgt.querySelectorAll(".sh-line i.on").length===4&&!/Shipped 1 item/.test(tgt.textContent),"no item name in the email: 'Your Target order', all four steps done (green)");
 const nk=c("Running shoes");ok(nk&&nk.classList.contains("pick")&&/Pickup/.test(nk.textContent)&&/4821/.test(nk.textContent),"pickup: orange, last step Pickup, code shown");
 ok(c("Desk lamp")?.classList.contains("late")&&/Delayed/.test(c("Desk lamp").textContent),"delayed: red");
 ok(c("Sony")&&c("Sony").querySelector(".sh-line i.now em").textContent==="Shipped","what Yolkee bought: same card");
 const posts=[];const of=dom.window.fetch;dom.window.fetch=async(u,o)=>{if(o&&o.method==="POST")posts.push(String(u));return of(u,o);};
 nk.click();await W(200);let as0=d.querySelector(".asheet");ok(as0&&/I Picked It Up/.test(as0.textContent),"pickup: tap → I Picked It Up");
 [...as0.querySelectorAll("button")].find(b=>/I Picked It Up/.test(b.textContent)).click();await W(300);
 ok(posts.some(u=>/\/api\/packages\/p3\/picked/.test(u))&&d.querySelector(".confetti"),"…celebration, and it stops waiting");
 dom.window.eval("quickMeal()");await W(200);
 ok(!d.querySelector(".asheet")&&d.querySelector("#mealPick"),"Log a Meal: straight to the iPhone's photo picker, no menu of ours");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
