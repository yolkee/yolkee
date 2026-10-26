// Wallet → Agent Card: a card just for Yolkee with a limit per purchase and per month. Add it (scan or by hand) with
// its limits; it shows what's left this month; when paying, it's offered first, labelled Agent Card.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const posts=[];
const AG={id:"ag1",brand:"Mastercard",last4:"4444",exp:"11/29",name:"",label:"Privacy.com",default:false,per:100,month:500,spent:180};
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
 "/api/wallet":{cards:[{id:"c1",brand:"Visa",last4:"4242",exp:"12/30",name:"Me",label:"",default:true}],prefer:"applepay",agent:null}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:new VirtualConsole(),
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method==="POST")posts.push([p,o.body]);return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{ok:true}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2400);const d=dom.window.document,w=dom.window;w.withFace=async fn=>fn({});
 const box=d.createElement("div");box.id="walletBox";d.body.appendChild(box);await w.loadWallet();
 ok(/Agent Card/.test(box.textContent)&&box.querySelector("#wlAgAdd")&&/with its own limits/.test(box.textContent),"Wallet: Add Agent Card, a card just for Yolkee with its own limits");
 box.querySelector("#wlAgAdd").click();await W(200);let sh=[...d.querySelectorAll(".sheet")].pop();
 ok(sh.querySelector(".sheet-nav b").textContent==="Agent Card","…its own sheet");
 ok(sh.querySelector("#wnShot")&&/Choose a Screenshot/.test(sh.textContent),"a virtual card: choose a screenshot, not just the camera");
 sh.querySelector("#wnManual").click();await W(100);sh=[...d.querySelectorAll(".sheet")].pop();
 ok(sh.querySelector("#wnPer")&&sh.querySelector("#wnMonth")&&/Privacy\.com/.test(sh.textContent),"limits for each purchase and each month; where to get one");
 sh.querySelector("#wnNum").value="5555555555554444";sh.querySelector("#wnExp").value="11/29";sh.querySelector("#wnCvc").value="456";sh.querySelector("#wnPer").value="100";
 sh.querySelector(".navbtn.r").click();await W(300);
 const sv=posts.find(p=>p[0]==="/api/wallet");ok(sv&&/"agent":true/.test(sv[1])&&/"per":"100"/.test(sv[1])&&/"month":"500"/.test(sv[1]),"Save sends it as the Agent Card with its limits");
 R["/api/wallet"].agent=AG;await w.loadWallet();
 ok(/Privacy\.com •• 4444/.test(box.textContent)&&/\$100 a purchase · \$320 of \$500 left this month/.test(box.textContent),"it shows what's left this month: "+box.querySelector("#wlAg small")?.textContent);
 w.cardSheet({id:7,hash:"h"});await W(300);sh=[...d.querySelectorAll(".sheet")].pop();
 const rows=[...sh.querySelectorAll("[data-use]")];ok(rows[0]?.dataset.use==="ag1"&&/Agent Card •• 4444/.test(rows[0].textContent),"paying: the Agent Card comes first");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(errs.length?1:0);})();
