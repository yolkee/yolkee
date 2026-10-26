// The live Chrome page on the Mac: click it and type, like in Chrome itself (no extra bar). Browser = your own Chrome, the bar opens a site or searches, the page is tapped and scrolled where it
// is, back and reload work, and from the iPhone the page lays itself out for a phone. Passwords go to the page only.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let pageUrl="";
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.URL.createObjectURL=()=>"blob:x";w.URL.revokeObjectURL=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.body!==undefined)(w.__p=w.__p||[]).push([p,JSON.parse(o.body)]);
    if(p==="/api/chrome/act"){const b=JSON.parse(o.body);if(b.op==="open")pageUrl=b.url;}
    if(p==="/api/chrome/sites"){if(o&&o.method==="POST"){const b=JSON.parse(o.body);w.__kept=[{host:"starbucks.com",title:"Starbucks",url:b.url}];}
      if(o&&o.method==="DELETE")w.__kept=[];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>({sites:w.__kept||[]})};}
    const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
      "/api/identity":{fields:{name:"Yolkee"}},"/api/approvals":{approvals:[]},"/api/chrome/url":{url:pageUrl},"/api/chrome/act":{ok:true}};
    if(p==="/api/chrome/shot"&&w.__min)return {ok:false,status:404,json:async()=>({error:"This page is paused while Chrome is minimized. Restart Chrome once and it stays live, even minimized."})};
    if(p==="/api/chrome/shot")return pageUrl?{ok:true,status:200,blob:async()=>new w.Blob(["jpg"])}:{ok:false,status:404,json:async()=>({error:"No page yet."})};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};w.WebSocket=undefined;   /* the request-by-request way (tests/ui/chromelive.js has the live link) */}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 const P=()=>(w.__p||[]).filter(x=>x[0]==="/api/chrome/act").map(x=>x[1]);
 const box=d.createElement("div");d.body.appendChild(box);w.chromePane(box,()=>box.isConnected);await W(400);
 ok(box.querySelector("#cpK").hidden,"on the Mac there's no extra typing bar");
 const s=box.querySelector("#cpS"),ta=box.querySelector("#cpIn"),img=box.querySelector("#cpImg");
 ok(ta&&ta.tagName==="TEXTAREA","the page takes your keys through a real text box (so input methods work)");
 img.dispatchEvent(new w.MouseEvent("click",{bubbles:true,clientX:40,clientY:30}));await W(50);
 ok(d.activeElement===ta&&s.classList.contains("typing"),"clicking the page gets it ready for typing");
 const put=(v,comp)=>{ta.value=v;ta.dispatchEvent(new w.InputEvent("input",{bubbles:true,isComposing:!!comp}));};
 put("pad thai");await W(300);
 ta.dispatchEvent(new w.KeyboardEvent("keydown",{key:"Enter",bubbles:true,cancelable:true}));await W(200);
 ok(P().some(b=>b.op==="type"&&b.text==="pad thai"),"typing goes to the page, a word at a time");
 ok(P().some(b=>b.op==="type"&&b.key==="Enter"),"Enter too");
 ok(ta.value==="","the hidden box stays empty");
 ta.dispatchEvent(new w.CompositionEvent("compositionstart",{bubbles:true}));put("tai g",true);
 ta.dispatchEvent(new w.KeyboardEvent("keydown",{key:"Process",keyCode:229,isComposing:true,bubbles:true,cancelable:true}));await W(300);
 ok(!P().some(b=>b.text&&b.text.includes("tai g")),"while you pick a word in pinyin, nothing goes yet");
 put("泰国菜");ta.dispatchEvent(new w.CompositionEvent("compositionend",{bubbles:true,data:"泰国菜"}));await W(300);
 ok(P().some(b=>b.op==="type"&&b.text==="泰国菜"),"the word you picked goes to the page");
 for(const k of ["ArrowLeft","Delete","Backspace"])ta.dispatchEvent(new w.KeyboardEvent("keydown",{key:k,bubbles:true,cancelable:true}));await W(200);
 ok(["ArrowLeft","Delete","Backspace"].every(k=>P().some(b=>b.op==="type"&&b.key===k)),"arrows, Delete and Backspace work");
 const n=P().length;ta.dispatchEvent(new w.KeyboardEvent("keydown",{key:"c",metaKey:true,bubbles:true,cancelable:true}));await W(200);
 ok(P().length===n,"⌘C stays a Mac shortcut");
 // scrolling goes where the pointer is (the list, not the map in the middle), gathered into one step
 img.getBoundingClientRect=()=>({left:0,top:0,width:400,height:800,right:400,bottom:800});
 const n0=P().length;for(let i=0;i<10;i++)img.dispatchEvent(new w.WheelEvent("wheel",{deltaY:12,clientX:100,clientY:600,bubbles:true,cancelable:true}));await W(200);
 const sc=P().slice(n0).filter(b=>b.op==="scroll");
 ok(sc.length===1&&sc[0].dy===120&&sc[0].x===0.25&&sc[0].y===0.75,"a swipe is one smooth scroll, where the pointer is");
 // kept sites: open Starbucks, tap the pin, it stays under the page; a tap opens it again
 const url=box.querySelector("#cpU");url.value="starbucks.com";box.querySelector("#cpF").dispatchEvent(new w.Event("submit",{cancelable:true}));await W(2800);
 const pin=box.querySelector("#cpPin");ok(!pin.hidden,"on a site, the pin shows");
 pin.click();await W(300);
 ok((w.__p||[]).some(x=>x[0]==="/api/chrome/sites"&&x[1].url==="https://starbucks.com"),"the pin keeps the site you're on");
 const chip=box.querySelector("[data-site='starbucks.com']");ok(chip&&pin.classList.contains("on"),"…and it's under the page now");
 pageUrl="";chip.click();await W(300);ok(pageUrl==="https://starbucks.com","a tap opens it where you left off");
 pin.click();await W(300);ok(!box.querySelector("[data-site]"),"tap the pin again to let it go");
 // you minimized Chrome's window: it says so, and only your tap puts it back (never by itself)
 w.__min=true;await W(1800);const show=box.querySelector("#cpShow");
 ok(show&&/Restart Chrome/.test(show.textContent)&&!P().some(b=>b.op==="restart_chrome"),"a Chrome you opened yourself, minimized: one calm line, and Chrome is left alone");
 ok(!/Show it|behind your windows/.test(box.textContent),"…no window juggling");
 show.click();await W(200);ok(P().some(b=>b.op==="restart_chrome"),"…until you tap Restart Chrome (then it stays live for good)");
 w.__min=false;await W(1800);ok(!box.querySelector("#cpShow")&&box.querySelector("#cpMsg").hidden,"the picture back, the note goes");
 console.log(errs.length?`FAIL (${errs.length})`:"PASS");process.exit(errs.length?1:0);})();
