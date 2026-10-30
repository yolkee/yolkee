// Email draft card → Edit → Send with Face ID Lock on: the Mac asks for Face ID, the page asks the phone and sends the
// edited version (not "already handled"). And a draft left open never keeps you from going back Home.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e&&e.stack||"").split("\n").slice(1,3).join(" | "));});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
 "/api/approvals/9/edit":{ok:true,id:9,hash:"h2h2h2h2h2h2h2h2h2"}};
const posts=[];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];const b=o&&o.body?JSON.parse(o.body):{};if(o&&o.method&&o.method!=="GET")posts.push([p,b]);
    if(p==="/api/approvals/9/approve"){
      if(b.hash!=="h2h2h2h2h2h2h2h2h2")return {ok:false,status:409,headers:{get:()=>"application/json"},json:async()=>({ok:false,message:"This approval was already handled or its content changed. Nothing was sent."})};
      if(!b.face)return {ok:false,status:403,headers:{get:()=>"application/json"},json:async()=>({error:"Confirm with Face ID.",face:true})};
      return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>({ok:true,message:"Sending…",sending:true})};}
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{ok:true}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2200);const d=dom.window.document,w=dom.window;
 w.eval(`FACE.assertion=async()=>({id:"cred",clientDataJSON:"c",authenticatorData:"a",signature:"s"})`);
 const box=d.createElement("div");box.id="tbox";d.body.appendChild(box);
 box.innerHTML=w.eval(`card({id:9,kind:"send_email",hash:"h1h1h1h1h1h1h1h1h1",status:"pending",from:"me@example.org",payload:{to:["sam@example.com"],subject:"Dinner",body:"See you at 7"}},"")`);
 w.eval(`bindCards(document.getElementById("tbox"),()=>{})`);
 const c=box.querySelector(".card");c.querySelector('[data-act="revise"]').click();await W(200);
 c.querySelector(".ed-txt").value="See you at 8";c.querySelector('[data-ed="send"]').click();await W(600);
 const ap=posts.filter(p=>p[0]==="/api/approvals/9/approve");
 ok(ap.length===2&&ap[1][1].face&&ap[1][1].hash==="h2h2h2h2h2h2h2h2h2","Send after an edit: Face ID asked, then sent with the edited version");
 ok(!errs.length,"no 'already handled'");
 ok(!!d.querySelector(".send-fx"),"Send: the paper plane takes off");
 // a draft open in a chat, then you go Home: Home draws (the open draft doesn't hold the screen)
 const msgs=d.querySelector("#msgs");msgs.insertAdjacentHTML("beforeend",`<textarea class="ed-txt" data-chat="42"></textarea>`);
 w.eval(`S.chatId=null;S.msgs=[];renderChat()`);await W(100);
 ok(!d.querySelector("#msgs .ed-txt"),"left the chat with a draft open: Home still draws");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
