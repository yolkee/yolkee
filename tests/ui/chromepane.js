// Browser = your own Chrome on the Mac, live: the bar opens a site or searches, the page is tapped and scrolled where it
// is, back and reload work, and from the iPhone the page lays itself out for a phone. Passwords go to the page only.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let pageUrl="";
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.URL.createObjectURL=()=>"blob:x";w.URL.revokeObjectURL=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.body!==undefined)(w.__p=w.__p||[]).push([p,JSON.parse(o.body)]);
    if(p==="/api/chrome/act"){const b=JSON.parse(o.body);if(b.op==="open")pageUrl=b.url;}
    const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
      "/api/identity":{fields:{name:"Yolkee"}},"/api/approvals":{approvals:[]},"/api/chrome/url":{url:pageUrl},"/api/chrome/act":{ok:true}};
    if(p==="/api/chrome/shot")return pageUrl?{ok:true,status:200,blob:async()=>new w.Blob(["jpg"])}:{ok:false,status:404,json:async()=>({error:"No page yet."})};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};w.WebSocket=undefined;   /* the request-by-request way (tests/ui/chromelive.js has the live link) */}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 const box=d.createElement("div");d.body.appendChild(box);w.eval("window.__alive=()=>true");
 w.chromePane(box,()=>box.isConnected);await W(400);
 ok(box.querySelector("#cpU")&&box.querySelector('[data-nav="back"]')&&box.querySelector('[data-nav="reload"]'),"a quiet bar: back, address, reload");
 ok(box.querySelector("#cpS").classList.contains("empty"),"nothing open yet: no empty frame, just the bar");
 const u=box.querySelector("#cpU");u.value="ubereats.com";box.querySelector("#cpF").dispatchEvent(new w.Event("submit",{cancelable:true}));await W(300);
 const P=()=>(w.__p||[]).filter(x=>x[0]==="/api/chrome/act").map(x=>x[1]);
 ok(P().some(b=>b.op==="open"&&b.url==="https://ubereats.com"&&b.task===-1),"a site name opens that site in your Chrome");
 ok(P().some(b=>b.op==="view"&&b.phone===true&&b.h>=500&&b.h<=1200),"from the iPhone the page lays itself out for a phone, as tall as the room");
 u.value="thai food near me";box.querySelector("#cpF").dispatchEvent(new w.Event("submit",{cancelable:true}));await W(300);
 ok(P().some(b=>b.op==="open"&&b.url==="https://www.google.com/search?q=thai%20food%20near%20me"),"words search the web");
 await W(900);const img=box.querySelector("#cpImg");ok(img.src==="blob:x"&&!box.querySelector("#cpS").classList.contains("empty"),"the live page shows");
 img.getBoundingClientRect=()=>({left:0,top:0,width:200,height:400});
 img.dispatchEvent(new w.MouseEvent("click",{bubbles:true,clientX:50,clientY:100}));await W(200);
 ok(P().some(b=>b.op==="tap"&&b.x===0.25&&b.y===0.25),"a tap lands where you tapped");
 box.querySelector('[data-nav="back"]').click();await W(150);ok(P().some(b=>b.op==="back"),"Back");
 box.querySelector("#cpPw").click();ok(box.querySelector("#cpT").type==="password"&&box.querySelector("#cpT").autocomplete==="current-password","the key turns the field into a password the iPhone can fill");
 console.log(errs.length?`FAIL (${errs.length})`:"PASS");process.exit(errs.length?1:0);})();
