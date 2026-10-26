// Shopping → Orders: the arrival email doesn't always come, so you say. Swipe right: Got It. Swipe left: Not Yet, and
// Yolkee writes to the store for you (in the chat, a draft you approve). Long-press does the same.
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
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method==="POST")(w.__posts=w.__posts||[]).push([p,o.body?JSON.parse(o.body):null]);if(p==="/api/tasks")return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>({id:3,chat_id:4})};return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{ok:true}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2600);const d=dom.window.document,w=dom.window,v=d.querySelector("#v-shopping");
 const sw=k=>v.querySelector(`.sh-sw[data-id="${k}"]`);
 ok(sw("o1")&&sw("p1")&&sw("p3")&&/Swipe right when it's here/.test(v.textContent),"every order card can be swiped, with one line saying how");
 ok(/Picked Up/.test(sw("p3").querySelector(".sh-act.got").textContent)&&/Got It/.test(sw("p1").querySelector(".sh-act.got").textContent),"a pickup says Picked Up, a delivery Got It");
 const swipe=(el,dx)=>{const f=el.querySelector(".sh-front"),T=x=>({touches:[{clientX:x,clientY:100}],changedTouches:[{clientX:x,clientY:100}]});let last=100;
   const ev=(n,x)=>{const e=new w.Event(n,{bubbles:true});if(x!=null)last=x;Object.assign(e,x==null?{touches:[],changedTouches:[{clientX:last,clientY:100}]}:T(x));f.dispatchEvent(e);};ev("touchstart",100);ev("touchmove",100+dx/2);ev("touchmove",100+dx);ev("touchend");};
 swipe(sw("p1"),120);await W(300);ok((w.__posts||[]).some(p=>p[0]==="/api/packages/p1/got"),"swipe right: Got It");
 swipe(sw("o1"),120);await W(300);ok((w.__posts||[]).some(p=>p[0]==="/api/shopping/order/o1/got"),"…on an order Yolkee placed too");
 swipe(sw("p4"),-120);await W(300);let sh=[...d.querySelectorAll(".asheet")].pop();
 ok(sh&&/Ask IKEA for Me/.test(sh.textContent)&&/Not here yet/.test(sh.textContent),"swipe left: Not Yet, and Ask IKEA for Me");
 [...sh.querySelectorAll("button")].find(b=>/Ask IKEA/.test(b.textContent)).click();await W(300);
 const t=(w.__posts||[]).find(p=>p[0]==="/api/tasks");
 ok(t&&/Desk lamp/.test(t[1].prompt)&&/reply_to 14/.test(t[1].prompt)&&/don't send it/.test(t[1].prompt),"it asks Yolkee for a draft in the store's thread, not sent until you say");
 ok(/#\/chat\/4/.test(w.location.hash),"…and you see it in the chat");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(errs.length?1:0);})();
