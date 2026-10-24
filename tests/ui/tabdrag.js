// The iPhone tab bar: hold a tab and slide it left or right to reorder; lift it up to send it to the sidebar;
// hold without moving: the menu. Saved on the Mac like before.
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
 ok(tabs().map(t=>t.dataset.tab).join()==="inbox,calendar,health,chat,goals,money,yolkee","starts: Inbox · Calendar · Health · Chat · Goals · Finance · Profile (Chat in the middle)");
 const inbox=tabs()[0];touch("touchstart",inbox,30,820);await W(500);
 ok(d.querySelector(".tabs.arranging")&&inbox.classList.contains("lifted"),"hold Inbox: it lifts up");
 touch("touchmove",inbox,160,820);await W(50);
 ok(/translate\(130px/.test(inbox.style.transform)&&/translateX\(-60px\)/.test(tabs()[1].style.transform),"slide right: it follows the finger and Calendar steps aside");
 touch("touchend",inbox,160,820);await W(300);
 const saved=(w.__p||[]).filter(p=>p[0]==="/api/tabs").pop();
 ok(saved&&JSON.parse(saved[1]).order.join()==="calendar,health,inbox,goals,money","let go: Inbox now sits after Health, saved on the Mac");
 ok(tabs().map(t=>t.dataset.tab).join()==="calendar,health,inbox,chat,goals,money,yolkee"&&!d.querySelector(".tabs.arranging"),"…and the bar shows the new order, Chat still in the middle");
 const ch=tabs().find(t=>t.dataset.tab==="chat");touch("touchstart",ch,210,820);await W(500);
 ok(!ch.classList.contains("lifted")&&!d.querySelector(".tabs.arranging"),"hold Chat: it stays in the middle");touch("touchend",ch,210,820);await W(200);
 ok(!d.querySelector(".sheet")||!/Move to Sidebar/.test(d.querySelector(".sheet").textContent),"…and can't be sent to the sidebar");
 w.eval('BAR=["chat","inbox","calendar","health","goals","money"]');ok(w.eval("phoneBar()").join()==="inbox,calendar,health,chat,goals,money,yolkee","an older saved bar with Chat first: Chat goes to the middle");w.eval("applyTabOrder()");
 tabs().forEach((t,i)=>t.getBoundingClientRect=()=>({left:i*60,width:60,top:800,height:50,right:i*60+60,bottom:850}));
 const goals=tabs().find(t=>t.dataset.tab==="goals");touch("touchstart",goals,270,820);await W(500);touch("touchmove",goals,270,700);await W(50);touch("touchend",goals,270,700);await W(300);
 ok(!tabs().some(t=>t.dataset.tab==="goals")&&/sidebar/.test(d.querySelector(".toast")?.textContent||""),"lift a tab up: it goes to the sidebar");
 const yk=tabs().find(t=>t.dataset.tab==="yolkee");touch("touchstart",yk,400,820);await W(500);touch("touchend",yk,400,820);await W(200);
 ok(!yk.classList.contains("lifted"),"Profile stays put");
 console.log(errs.length?"errors: "+JSON.stringify(errs):"all good");process.exit(0);})();
