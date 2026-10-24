// A white app tile (Health's empty page) is white in Light Mode and dark grey in Dark Mode, like iOS's dark icons.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/health",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async u=>{const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document;
 const css=[...d.querySelectorAll("style")].map(s=>s.textContent).join("\n");
 const dark=css.slice(css.indexOf("@media (prefers-color-scheme: dark)"));
 ok(/--app-white:#ffffff/.test(css.slice(0,css.indexOf("@media (prefers-color-scheme: dark)"))),"Light Mode: the tile is white");
 ok(/^@media \(prefers-color-scheme: dark\)\{\s*:root\{[^}]*--app-white:#2c2c2e/.test(dark),"Dark Mode: the tile is dark grey");
 const tile=d.querySelector("#v-health .hx-empty .hs-app");
 ok(tile&&/background:\s*var\(--app-white\)/.test(tile.getAttribute("style")),"Health's empty page uses it (not a fixed white)");
 ok(!/\.hs-app\{[^}]*background:#fff/.test(css),"…and so does every other tile by default");
 console.log(errs.length?"errors: "+JSON.stringify(errs):"all good");process.exit(0);})();
