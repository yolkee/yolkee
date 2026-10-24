// Locked: the lock tries Face ID by itself as it appears; a tap goes straight to Face ID (the challenge is already
// fetched, so no network wait between the tap and Face ID); an auto try iOS refuses shows no error.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let locked=true,chal=0,gets=0,refuse=true;const order=[];
const dom=new JSDOM(html,{url:"https://mac.example.ts.net/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.PublicKeyCredential=function(){};w.TextEncoder=TextEncoder;   // jsdom has no TextEncoder; every browser does
  Object.defineProperty(w.navigator,"credentials",{value:{get:async()=>{gets++;order.push("faceid");if(refuse){const e=new Error("needs a tap");e.name="NotAllowedError";throw e;}
    const b=new Uint8Array([1,2,3]).buffer;return {rawId:b,response:{clientDataJSON:b,authenticatorData:b,signature:b}};}},configurable:true});
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];let body={ok:true},st=200;
    if(p==="/api/ping")body={ok:true,authed:true,locked};
    else if(p==="/api/passkey/challenge"){chal++;order.push("challenge");body={challenge:"c"+chal,rp_id:"mac.example.ts.net",cred_id:"AQID"};}
    else if(p==="/api/passkey/unlock"){locked=false;body={ok:true};}
    else if(locked&&p.startsWith("/api/")){st=423;body={locked:true};}
    else if(p==="/api/state")body={ais:["claude"],agent:{name:"Pumpkin"},start_done:true,onboarded:true,waiting:[]};
    else if(p.startsWith("/api/chats"))body={chats:[]};
    return {ok:st<400,status:st,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3500);const d=dom.window.document;
 ok(!d.querySelector("#v-lock").hidden&&/ is Locked/.test(d.querySelector("#lockTitle").textContent),"locked: the lock screen");
 ok(gets>=1,"it tries Face ID by itself as it appears");
 ok(!d.querySelector("#lockErr").textContent,"iOS wanted a tap: no error shown");
 await W(300);const n=order.length;refuse=false;
 d.querySelector("#unlockBtn").click();await W(30);
 ok(order[n]==="faceid","tap: straight to Face ID, no network wait first");
 await W(1500);
 ok(d.querySelector("#v-lock").hidden,"unlocked");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
