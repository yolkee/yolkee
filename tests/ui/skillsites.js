// Skills also lists what Yolkee learned on a site (an order that went through in your Chrome): tap one to read what it
// keeps and the steps, Forget lets it go (one confirm: it doesn't come back).
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
 "/api/skills":{folder:"~/Yolkee/skills",skills:[{name:"weekly-review",title:"Weekly review",source:"bundled",on:true}]},
 "/api/usuals":{usuals:[{id:"u1",site:"shop.example.org",title:"Corner Market",what:"Oat milk, 2 bananas",steps:["Open shop.example.org","Search oat milk","Add to cart"],total:"$9.40"}]}};
const dels=[];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/yolkee",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{if(o&&o.method==="DELETE")dels.push(String(u));const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{ok:true}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;const top=()=>[...d.querySelectorAll(".sheet")].pop();
 w.eval("skillsSheet()");await W(400);
 const sh=top(),row=sh.querySelector('[data-usite="u1"]');
 ok(/Sites/.test(sh.textContent)&&row&&/Corner Market/.test(row.textContent)&&/shop\.example\.org/.test(row.textContent),"Skills lists what it learned on a site: its name and the site");
 row.click();await W(300);
 const s2=top();ok(s2!==sh&&/Oat milk/.test(s2.textContent)&&/2\. Search oat milk/.test(s2.textContent),"tap it: what it keeps, and the steps");
 s2.querySelector("[data-usrm]").click();await W(300);
 ok(!dels.length,"Forget asks once first (it doesn't come back)");
 const yes=[...d.querySelectorAll("button")].find(b=>b.textContent==="Forget"&&!b.hasAttribute("data-usrm"));if(yes)yes.click();await W(400);
 ok(dels.some(u=>u==="/api/usuals/u1"),"…then it's forgotten");
 ok(!sh.querySelector('[data-usite="u1"]')&&!/Sites/.test(sh.querySelector(".sheet-body").textContent),"…and gone from Skills");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(errs.length?1:0);})();
