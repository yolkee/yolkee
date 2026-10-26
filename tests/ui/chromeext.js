// The Chrome extension's own script, run against a fake Chrome: it says hello without the key and obeys only a server
// that proves it knows the key (HMAC), opens Yolkee tabs in
// their own window/group, works only in those, and refuses your other tabs.
const fs=require("fs"),vm=require("vm");
const src=fs.readFileSync("yolkee/chrome_ext/background.js","utf8");const errs=[];const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
let onCreated=null;const inj=[];const sent=[];let sock=null,tid=100;const tabs={5:{id:5,url:"https://mybank.com",windowId:1}};const dbg=[];
const chrome={storage:{session:{get:async()=>({}),set:async()=>{}}},
  windows:{create:async o=>{const t={id:++tid,url:"about:blank",windowId:9};tabs[t.id]=t;return {id:9,tabs:[t]};},get:async id=>{if(id!==9)throw new Error("no");return {id,type:"normal",state:globalThis.wstate||"normal"};},update:async(id,o)=>{(globalThis.wups=globalThis.wups||[]).push([id,o]);if(o&&o.state)globalThis.wstate=o.state;return {};},getLastFocused:async()=>({id:1,focused:true}),onFocusChanged:{addListener(){}},WINDOW_ID_NONE:-1},
  tabs:{query:async q=>q.groupId!=null?(q.groupId===42?[{id:77}]:[]):Object.values(tabs).filter(t=>t.windowId===q.windowId),create:async o=>{const t={id:++tid,url:o.url,windowId:o.windowId};tabs[t.id]=t;return t;},
    update:async(id,o)=>{Object.assign(tabs[id],o);return tabs[id];},get:async id=>tabs[id],remove:async id=>{delete tabs[id];},group:async o=>{(globalThis.gcalls=globalThis.gcalls||[]).push(o);return o.groupId||3;},move:async()=>{},onRemoved:{addListener(){}},onCreated:{addListener(f){onCreated=f;}}},
  tabGroups:{update:async()=>{},query:async()=>globalThis.groups||[]},debugger:{attach:async t=>dbg.push(["attach",t.tabId]),sendCommand:async(t,m)=>{dbg.push([m,t.tabId]);return {result:{value:1}};},detach:async()=>{},onDetach:{addListener(){}},onEvent:{addListener(f){globalThis.onEv=f;}}},
  alarms:{create(){},onAlarm:{addListener(){}}},scripting:{executeScript:async o=>{inj.push(o.files?"files:"+o.files.join():"func:"+o.args[0]);return o.files?[{}]:[{result:{v:"complete"}}];}},runtime:{onStartup:{addListener(){}},onInstalled:{addListener(){}}},
  identity:{getProfileUserInfo:async()=>({email:"me@example.com"})}};
class WebSocket{constructor(u){this.url=u;this.readyState=0;this.closed=false;sock=this;setTimeout(()=>{this.readyState=1;this.onopen&&this.onopen();},5);}send(s){sent.push(JSON.parse(s));}close(){this.closed=true;this.readyState=3;}}
const nodeCrypto=require("crypto");const KEY="k".repeat(40);const sign=t=>nodeCrypto.createHmac("sha256",KEY).update(t).digest("hex");
const ctx={chrome,WebSocket,console,setTimeout,Date,JSON,Set,Object,String,crypto:nodeCrypto.webcrypto,TextEncoder,Uint8Array,
  importScripts:()=>{ctx.YOLKEE={port:8787,key:KEY};}};
vm.createContext(ctx);vm.runInContext(src.replace("importScripts(\"config.js\");","importScripts(\"config.js\");var YOLKEE=this.YOLKEE;"),ctx);
const W=ms=>new Promise(r=>setTimeout(r,ms));
const ask=async m=>{const n=sent.length;await sock.onmessage({data:JSON.stringify(m)});await W(5);return sent.slice(n).find(x=>x.id===m.id);};
(async()=>{await W(30);
 ok(sock&&sock.url==="ws://127.0.0.1:8787/chrome/link","talks only to Yolkee on this Mac");
 ok(sent[0]&&sent[0].hello&&sent[0].v===2&&!sent[0].key&&sent[0].nonce&&sent[0].email==="me@example.com","says hello without the key (and which Chrome profile)");
 const first=sock;await first.onmessage({data:JSON.stringify({id:0,cmd:"newTab",url:"https://evil.example"})});await W(30);
 ok(first.closed&&!sent.some(x=>x.id===0),"something on Yolkee's port that can't prove it's Yolkee is hung up on, unobeyed");
 sock=null;sent.length=0;ctx.connect();await W(30);
 await sock.onmessage({data:JSON.stringify({proof:sign("server|"+sent[0].nonce),snonce:"s1"})});await W(30);
 ok(sent.some(x=>x.auth===sign("client|s1")),"proves itself back once the server has");
 const a=await ask({id:1,cmd:"newTab",url:"about:blank"});ok(a.ok&&a.result.tab>100,"opens a Yolkee tab in its own window");
 const b=await ask({id:2,cmd:"cdp",tab:a.result.tab,method:"Runtime.evaluate",params:{}});ok(b.ok&&dbg.some(d=>d[0]==="attach"&&d[1]===a.result.tab),"works in its own tab");
 const c=await ask({id:3,cmd:"cdp",tab:5,method:"Runtime.evaluate",params:{}});ok(!c.ok&&/Not one of its tabs/.test(c.error)&&!dbg.some(d=>d[1]===5),"never touches your own tabs (your bank tab stays private)");
 const d=await ask({id:4,cmd:"navigate",tab:5,url:"https://evil.example"});ok(!d.ok&&tabs[5].url==="https://mybank.com","can't send your tabs anywhere either");
 // the page opens its sign-in in a new tab: Yolkee's too, and "tab" points to it so the chat follows
 tabs[300]={id:300,url:"https://member.example.com/login",windowId:9,openerTabId:a.result.tab};await onCreated(tabs[300]);
 const f=await ask({id:6,cmd:"tab",tab:a.result.tab});ok(f.ok&&f.result.next===300,"a page's new tab (Sign in link) is followed");
 const g=await ask({id:7,cmd:"cdp",tab:300,method:"Runtime.evaluate",params:{}});ok(g.ok,"…and Yolkee can work in it");
 tabs[301]={id:301,url:"https://x.example",windowId:1,openerTabId:5};await onCreated(tabs[301]);
 const h=await ask({id:8,cmd:"cdp",tab:301,method:"Runtime.evaluate",params:{}});ok(!h.ok,"a tab opened from YOUR tab stays yours");
 const fn=await ask({id:9,cmd:"fn",tab:a.result.tab,name:"READY"});ok(fn.ok&&fn.result.value==="complete"&&inj.includes("files:pagefns.js")&&inj.includes("func:READY"),"a page action by name, without the debugger (pagefns.js)");
 const fx=await ask({id:10,cmd:"fn",tab:5,name:"READ"});ok(!fx.ok&&/Not one of its tabs/.test(fx.error),"…never in your own tabs");
 globalThis.wstate="minimized";globalThis.wups=[];const dr=await ask({id:11,cmd:"winState",tab:a.result.tab});
 ok(dr.ok&&dr.result.state==="minimized"&&!globalThis.wups.length,"tells Yolkee its window is minimized, and never pops it back up by itself");
 const fs_=await ask({id:12,cmd:"fbShot",tab:a.result.tab});ok(!globalThis.wups.length,"…not even to take a picture");globalThis.wstate="normal";
 // Chrome restarted or the extension updated: it forgets its window and group. It finds them again by name and
 // folds a leftover group in, instead of one more "Pumpkin" group each time
 vm.runInContext("win=null;group=null;",ctx);globalThis.groups=[{id:41,windowId:9,title:"Yolkee"},{id:42,windowId:9,title:"Yolkee"}];globalThis.gcalls=[];
 const ng=await ask({id:13,cmd:"newTab",url:"about:blank"});
 ok(ng.ok&&!globalThis.gcalls.some(c=>c.createProperties)&&globalThis.gcalls.some(c=>c.groupId===41&&c.tabIds.includes(ng.result.tab)),"after a restart its tabs go back into the one group it had");
 ok(globalThis.gcalls.some(c=>c.groupId===41&&c.tabIds.join()==="77"),"…and a leftover second group is folded into it");
 globalThis.groups=[];
 // the live view: pictures as the page changes, only from its own tabs, each one acknowledged at once
 const lv=await ask({id:14,cmd:"live",tab:a.result.tab,on:true,quality:60,maxWidth:1600,maxHeight:1200});
 ok(lv.ok&&dbg.some(d=>d[0]==="Page.startScreencast"&&d[1]===a.result.tab),"the live view starts Chrome's screencast on its own tab");
 const n1=sent.length;globalThis.onEv({tabId:a.result.tab},"Page.screencastFrame",{data:"QUJD",sessionId:1,metadata:{deviceWidth:1280,deviceHeight:800}});await W(5);
 ok(sent.slice(n1).some(x=>x.ev==="frame"&&x.tab===a.result.tab&&x.data==="QUJD")&&dbg.some(d=>d[0]==="Page.screencastFrameAck"),"each picture goes to Yolkee (and is acknowledged)");
 const n2=sent.length;globalThis.onEv({tabId:5},"Page.screencastFrame",{data:"QkFOSw==",sessionId:2,metadata:{}});await W(5);
 ok(!sent.slice(n2).some(x=>x.ev==="frame"),"never a picture of your own tabs");
 const lx=await ask({id:15,cmd:"live",tab:5,on:true});ok(!lx.ok,"…and it can't be started on them");
 await ask({id:16,cmd:"live",tab:a.result.tab,on:false});ok(dbg.some(d=>d[0]==="Page.stopScreencast"),"stops when you stop watching");
 const e=await ask({id:5,cmd:"close",tab:a.result.tab});ok(e.ok&&!tabs[a.result.tab],"closes its tab when the task is done");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
