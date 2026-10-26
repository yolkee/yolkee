// The live view's own link: the page's pictures come down as they change (no asking every half second), taps and
// scrolls go up the same link at once, a minimized window shows its note, and an older extension falls back to plain
// requests. The link is closed when you leave the page.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const socks=[];let shots=0;
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  let n=0;w.URL.createObjectURL=()=>"blob:f"+(++n);w.URL.revokeObjectURL=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.body!==undefined)(w.__p=w.__p||[]).push([p,JSON.parse(o.body)]);
    if(p==="/api/chrome/shot"){shots++;return {ok:true,status:200,blob:async()=>new w.Blob(["jpg"])};}
    const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
      "/api/identity":{fields:{name:"Yolkee"}},"/api/approvals":{approvals:[]},"/api/chrome/url":{url:"https://www.starbucks.com/"},"/api/chrome/act":{ok:true},"/api/chrome/sites":{sites:[]}};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};
  w.WebSocket=class{constructor(u){this.url=u;this.readyState=0;this.sent=[];socks.push(this);setTimeout(()=>{this.readyState=1;this.onopen&&this.onopen();},5);}
    send(s){this.sent.push(JSON.parse(s));}close(){this.readyState=3;this.closed=true;this.onclose&&this.onclose();}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 const box=d.createElement("div");d.body.appendChild(box);w.chromePane(box,()=>box.isConnected);await W(300);
 const s=socks[socks.length-1];
 ok(s&&s.url==="ws://127.0.0.1:8787/api/chrome/live?task=-1","opens the live link to this Mac");
 const img=box.querySelector("#cpImg");
 s.onmessage({data:new w.Blob(["frame1"])});await W(20);
 ok(img.src==="blob:f1"||/^blob:f\d+$/.test(img.src),"a picture from Chrome shows at once");
 await W(1500);ok(shots===0,"no asking for pictures while the link is up");
 img.getBoundingClientRect=()=>({left:0,top:0,width:400,height:800,right:400,bottom:800});
 img.dispatchEvent(new w.MouseEvent("click",{bubbles:true,clientX:200,clientY:400}));await W(20);
 ok(s.sent.some(b=>b.op==="tap"&&b.x===0.5&&b.y===0.5),"a tap goes up the same link");
 ok(!(w.__p||[]).some(x=>x[0]==="/api/chrome/act"&&x[1].op==="tap"),"…not as a separate request");
 s.onmessage({data:JSON.stringify({note:"This page is paused while Chrome is minimized. Restart Chrome once and it stays live, even minimized.",restores:true})});await W(20);
 ok(!!box.querySelector("#cpShow"),"a paused page: its note and Restart Chrome");
 s.onmessage({data:new w.Blob(["frame2"])});await W(20);ok(!box.querySelector("#cpShow"),"…gone with the next picture");
 // an older extension: plain requests instead
 s.onmessage({data:JSON.stringify({fallback:true})});await W(1200);
 ok(s.closed&&shots>0,"an older extension: back to asking for pictures");
 // leaving the page closes the link
 const box2=d.createElement("div");d.body.appendChild(box2);w.chromePane(box2,()=>box2.isConnected);await W(300);
 const s2=socks[socks.length-1];box2.remove();await W(1300);ok(s2.closed,"leaving the page closes its link");
 console.log(errs.length?`FAIL (${errs.length})`:"PASS");process.exit(errs.length?1:0);})();
