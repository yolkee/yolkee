// Sign-in card: when the page offers Google / Apple, those come first — one tap, no password.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e&&e.stack||"").split("\n").slice(1,3).join(" | "));});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
 "/api/logins":{logins:[]},"/api/browser/sso":{options:[{kind:"google",label:"Continue as Alex",onetap:true},{kind:"apple",label:"Continue with Apple",onetap:false}]}};
const posts=[];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method==="POST"){posts.push([p,o.body]);if(p==="/api/browser/sso")return J({ok:true,moved:true});}return J(R[p]||{ok:true});};
  const J=x=>({ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(x))});
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2200);const d=dom.window.document,w=dom.window;
 w.eval(`loginCard({site:"ubereats.com",aid:12,hash:"h"})`);await W(500);const sh=[...d.querySelectorAll(".sheet")].pop();
 const bs=[...sh.querySelectorAll("[data-sso]")];
 ok(bs.length===2&&/Continue as Alex/.test(bs[0].textContent)&&/Apple/.test(bs[1].textContent),"Google (as Alex) and Apple, first");
 ok(sh.querySelector(".lc-or")&&sh.querySelector("#lcPass"),"…then 'or' and the password way");
 ok(!sh.querySelector(".app-badge.pending"),"the site icon shows its letter right away (no empty gray box)");
 bs[0].click();await W(400);
 ok(posts.some(p=>p[0]==="/api/browser/sso"&&/"kind":"google"/.test(p[1])&&/"aid":12/.test(p[1])),"one tap → Yolkee taps Continue as Alex on the page");
 ok(/Signed in/.test(d.querySelector(".toast")?.textContent||""),"signed in, card closes");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
