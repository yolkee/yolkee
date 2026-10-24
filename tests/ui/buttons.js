// One button language: a main action is blue with white text on every screen (none black), a second choice is light
// blue with blue text, and News' "what do you like to read" is a card like the other pages, not a loud gradient.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},
 "/api/briefing":{topics:[],items:[]},"/api/feed":{items:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/news",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async u=>{const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document;
 const css=[...d.querySelectorAll("style")].map(s=>s.textContent).join("\n");
 const rules=[...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map(m=>[m[1].replace(/\/\*[\s\S]*?\*\//g,"").trim(),m[2]]);
 const rule=sel=>rules.filter(([s])=>s===sel).map(([,b])=>b).join(";");   // every rule for exactly this selector
 for(const sel of [".btn-wide",".hs-go",".fm-go",".ws-go",".lk-go",".fq-next",".bp-lock-b button",".pill-btn.fill"])
   ok(/background:var\(--tint\)/.test(rule(sel))&&/color:#fff/.test(rule(sel)),`main action ${sel}: blue with white text`);
 for(const sel of [".pill-btn",".btn-wide.ghost",".hs-go.alt",".hs-go.ghost",".bp-lock-b .alt"])
   ok(/background:var\(--tint-soft\)/.test(rule(sel))&&/color:var\(--tint\)/.test(rule(sel)),`second choice ${sel}: light blue with blue text`);
 const card=d.querySelector("#v-news #nwQuiz");
 ok(card&&!/gradient/.test(card.getAttribute("style")||"")&&/background:var\(--cell\)/.test(rule(".fq-hero")),"News: the reading card is a plain card, no gradient");
 console.log(errs.length?"errors: "+JSON.stringify(errs):"all good");process.exit(0);})();
