// Accounts → Google Chrome: three short steps (Open opens Chrome's Extensions + the folder on the Mac); once the
// extension connects the sheet closes by itself and the row shows ✓ with the Chrome profile's email.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const CH={connected:false,email:"",use:true,installed:true,here:false,tried:{}};const posts=[];
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
 "/api/chats":{chats:[]},"/api/tabs":{order:[]},"/api/accounts":{accounts:[]},"/api/logins":{logins:[]},"/api/connectors":{apps:[]},"/api/wallet":{cards:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/accounts",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method==="POST")posts.push([p,o.body]);
    const body=p==="/api/chrome"?CH:R[p]||{ok:true};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document;
 const row=d.querySelector("#aChrome");ok(row&&/Google Chrome/.test(row.textContent)&&/Set Up/.test(row.textContent),"Accounts: Google Chrome · Set Up");
 ok(d.querySelector("#siteAdd")&&d.querySelector("#acctBox .row")===row,"Chrome is the first row; your own Logins list is there before Chrome");
 row.click();await W(300);const sh=d.querySelector(".sheet");
 ok(sh&&/Use My Chrome/.test(sh.textContent)&&sh.querySelectorAll(".row").length===3&&/Waiting for Chrome/.test(sh.textContent),"three short steps; it says it's waiting for Chrome");
 sh.querySelector("#chGo").click();await W(200);ok(posts.some(p=>p[0]==="/api/chrome"&&/"setup":true/.test(p[1])),"Open: Chrome's Extensions and the folder open on the Mac");
 CH.tried={at:1,why:"key"};await W(2300);ok(/old key/.test(d.querySelector("#chWait").textContent),"if Chrome knocks with an old key, it says so");
 CH.connected=true;CH.ready=true;CH.email="me@example.com";await W(3200);
 ok(!d.querySelector(".sheet"),"connected: the sheet closes by itself");
 ok(/✓/.test(d.querySelector("#aChromeV").textContent)&&/me@example.com/.test(d.querySelector("#aChromeS").textContent),"row: ✓ and which Chrome profile");
 ok(!d.querySelector("#siteAdd")&&!/Import Passwords|Logins/.test(d.querySelector("#acctBox").textContent),"with Chrome: no second place for logins (Chrome keeps them)");
 d.querySelector("#aChrome").click();await W(300);const t=d.querySelector("#chUse");ok(t&&t.checked,"tap again: Use my Chrome (on)");
 t.checked=false;t.dispatchEvent(new dom.window.Event("change",{bubbles:true}));await W(200);
 ok(posts.some(p=>/"use":false/.test(p[1])),"switch it off any time");
 d.querySelectorAll(".scrim").forEach(x=>x.click());await W(200);
 CH.use=true;CH.outdated=true;await dom.window.chromeRow();await W(200);
 ok(/update ready/i.test(d.querySelector("#aChromeS").textContent),"row: says when the extension has an update");
 d.querySelector("#aChrome").click();await W(300);{const sh=[...d.querySelectorAll(".sheet")].pop();
  ok(sh.querySelector("#chReload")&&sh.querySelector("#chExt"),"Chrome sheet: Refresh Extension + Open Chrome Extensions, right here");
  posts.length=0;sh.querySelector("#chReload").click();await W(300);ok(posts.some(p=>p[0]==="/api/chrome"&&/"reload":true/.test(p[1])),"Refresh Extension: done from the app");
  sh.querySelector("#chExt").click();await W(200);ok(posts.some(p=>/"extensions":true/.test(p[1])),"Open Chrome Extensions: opens it in Chrome on the Mac");}
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
