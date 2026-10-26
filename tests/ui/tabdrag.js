// The iPhone tab bar is the same four for everyone (Home · Chat · Profile), even if an older version saved a bar
// you built: holding and sliding a tab moves nothing, saves nothing and pops nothing up.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:["inbox","calendar","health","goals","money"]}};   // a full bar someone built (the default has fewer)
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});w.localStorage.setItem("yolkee.seen","x");w.localStorage.setItem("yolkee.bar",JSON.stringify(R["/api/tabs"].order));
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.body)(w.__p=w.__p||[]).push([p,o.body]);
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 const tabs=()=>[...d.querySelectorAll(".tabs > .tab[data-tab]:not(.pt-off)")];
 tabs().forEach((t,i)=>t.getBoundingClientRect=()=>({left:i*60,width:60,top:800,height:50,right:i*60+60,bottom:850}));
 const touch=(type,el,x,y)=>{const e=new w.Event(type,{bubbles:true,cancelable:true});Object.defineProperty(e,"touches",{value:[{clientX:x,clientY:y}]});Object.defineProperty(e,"changedTouches",{value:[{clientX:x,clientY:y}]});el.dispatchEvent(e);};
 ok(tabs().map(t=>t.dataset.tab).join()==="home,chat,yolkee","the three, even with an older saved bar: "+tabs().map(t=>t.dataset.tab).join());
 const t0=tabs()[0];touch("touchstart",t0,30,820);await W(500);
 ok(!t0.classList.contains("lifted"),"hold a tab: it doesn't lift");
 touch("touchmove",t0,150,820);await W(50);touch("touchend",t0,150,820);await W(300);
 ok(tabs().map(t=>t.dataset.tab).join()==="home,chat,yolkee"&&!(w.__p||[]).some(p=>p[0]==="/api/tabs"),"slide it: nothing moves, nothing saved");
 ok(!d.querySelector(".asheet"),"no menu pops up");
 console.log(errs.length?"FAILED "+JSON.stringify(errs):"all good");process.exit(0);})();
