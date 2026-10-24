// Wallet → Add Card: scan the card with the camera. The Mac reads it (no AI, photo not kept); the phone only sees the
// last four; you add the code from the back and Save (Face ID). Enter manually is still there.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const posts=[];
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},"/api/wallet":{cards:[]},
 "/api/wallet/scan":{scan:"tok1",last4:"4242",brand:"Visa",exp:"08/29",name:"Alex Rivera"}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:new VirtualConsole(),
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method==="POST")posts.push([p,typeof o.body==="string"?o.body:"(photo)"]);return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{ok:true}))};};
  w.HTMLInputElement.prototype.click=function(){if(this.type!=="file")return;w.__cap=this.getAttribute("capture");Object.defineProperty(this,"files",{value:[new w.File(["x"],"c.jpg",{type:"image/jpeg"})]});setTimeout(()=>this.onchange&&this.onchange(),10);};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2400);const d=dom.window.document,w=dom.window;w.shrinkPhoto=async f=>f;w.withFace=async fn=>fn({});
 w.walletAddSheet(()=>{});await W(200);let sh=[...d.querySelectorAll(".sheet")].pop();
 ok(sh.querySelector("#wnScan")&&!sh.querySelector("#wnNum")&&/no AI sees your card/.test(sh.textContent),"Add Card: one big Scan Card, no number to type");
 sh.querySelector("#wnScan").click();await W(400);sh=[...d.querySelectorAll(".sheet")].pop();
 ok(w.__cap==="environment"&&posts.some(p=>p[0]==="/api/wallet/scan"),"the camera opens; the photo goes to your Mac to be read");
 ok(/Visa •••• 4242/.test(sh.textContent)&&sh.querySelector("#wnExp").value==="08/29"&&sh.querySelector("#wnName").value==="Alex Rivera"&&!sh.querySelector("#wnNum"),"read: Visa •••• 4242, expiry and name filled; the number never comes to the phone");
 sh.querySelector("#wnCvc").value="123";sh.querySelector(".navbtn.r").click();await W(400);
 const sv=posts.find(p=>p[0]==="/api/wallet");ok(sv&&/"scan":"tok1"/.test(sv[1])&&/"cvc":"123"/.test(sv[1])&&!/"number"/.test(sv[1]),"Save: just the scan, the code and the name go back");
 w.walletAddSheet(()=>{});await W(200);sh=[...d.querySelectorAll(".sheet")].pop();sh.querySelector("#wnManual").click();await W(100);
 ok([...d.querySelectorAll(".sheet")].pop().querySelector("#wnNum"),"Enter manually is still there");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
