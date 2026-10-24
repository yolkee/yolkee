// Typing on Home: the page stays still (no scroll jump when the keyboard comes up), the tab bar slides away
// instead of vanishing, and nothing on Home is redrawn while you type.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},
 "/api/home":{greeting:"Hi",line:"",slot:"afternoon",weather:{place:"X",now:50,unit:"°F",sky:"clear",high:55,low:40,rain:0}},
 "/api/suggest":{items:[{id:"r",kind:"reply",label:"Reply to Dana",why:"Asks you to sign",prompt:"x"}]}};
let scrolls=0, vv;
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.scrollTo=()=>{scrolls++;};
  vv=new w.EventTarget();vv.height=800;vv.offsetTop=0;w.visualViewport=vv;Object.defineProperty(w,"innerHeight",{value:800,configurable:true});
  w.fetch=async(u)=>{const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2800);const d=dom.window.document,w=dom.window;const today=d.querySelector("#today");
 d.querySelector("#composer").getBoundingClientRect=()=>({top:vv.height-64,bottom:vv.height,left:0,right:400,width:400,height:64});   // the field rides the keyboard
 let redraws=0;new w.MutationObserver(ms=>{for(const m of ms)if(m.type==="childList")redraws++;}).observe(d.querySelector("#msgs"),{childList:true,subtree:true});
 scrolls=0;const inp=d.querySelector("#input");inp.focus();
 vv.height=460;vv.dispatchEvent(new w.Event("resize"));await W(120);vv.dispatchEvent(new w.Event("resize"));
 for(let i=0;i<8;i++){inp.value+="a";inp.dispatchEvent(new w.Event("input",{bubbles:true}));await W(60);}
 await W(700);
 ok(d.body.classList.contains("kb"),"the keyboard is up");
 ok(scrolls===0,`Home doesn't jump when the keyboard comes up (${scrolls} scrolls)`);
 ok(d.querySelector("#today")===today&&redraws===0,`nothing on Home is redrawn while you type (${redraws})`);
 const css=[...d.querySelectorAll("style")].map(s=>s.textContent).join("");
 ok(/body\.kb \.tabs\{opacity:0!important;transform:translateY\(110%\)/.test(css)&&!/body\.kb \.tabs,body\.kb #nbBar\{display:none/.test(css),"the tab bar slides away, it doesn't vanish");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
