// Runs Yolkee's real Chrome extension (background.js + the config.js Yolkee made) against the real server.
const fs=require("fs"),vm=require("vm"),WS=require("ws");const dir=process.argv[2];
const tabs={};let tid=100;const log=[];
const chrome={storage:{session:{get:async()=>({}),set:async()=>{}}},
  windows:{create:async()=>{const t={id:++tid,url:"about:blank",windowId:9};tabs[t.id]=t;return {id:9,tabs:[t]};},get:async id=>{if(id!==9)throw 0;return {id};}},
  tabs:{query:async q=>Object.values(tabs).filter(t=>t.windowId===q.windowId),create:async o=>{const t={id:++tid,url:o.url,windowId:9,status:"complete"};tabs[t.id]=t;return t;},
    update:async(id,o)=>{Object.assign(tabs[id],o);log.push("nav "+o.url);return tabs[id];},get:async id=>({...tabs[id],title:"Uber Eats"}),remove:async id=>{delete tabs[id];},group:async()=>3,onRemoved:{addListener(){}}},
  tabGroups:{update:async()=>{}},debugger:{attach:async()=>{},detach:async()=>{},onDetach:{addListener(){}},
    sendCommand:async(t,m,p)=>{log.push(m);if(m==="Runtime.evaluate")return {result:{value:/readyState/.test(p.expression)?"complete":/data-yolkee-ref/.test(p.expression)&&/removeAttribute/.test(p.expression)?{url:"https://www.ubereats.com/",title:"Uber Eats",elements:[],text:"Hi"}:null}};
      if(m==="Page.captureScreenshot")return {data:Buffer.from("jpg").toString("base64")};return {};}},
  alarms:{create(){},onAlarm:{addListener(){}}},runtime:{onStartup:{addListener(){}},onInstalled:{addListener(){}}},
  identity:{getProfileUserInfo:async()=>({email:"me@example.com"})}};
class WebSocket extends WS{constructor(u){super(u,{origin:"chrome-extension://abcdefghijklmnop"});
  this.on("open",()=>this.onopen&&this.onopen());this.on("message",d=>this.onmessage&&this.onmessage({data:String(d)}));this.on("close",()=>this.onclose&&this.onclose());this.on("error",e=>{log.push("wserr "+e.message);this.onerror&&this.onerror(e);});}}
const ctx={chrome,WebSocket,console,setTimeout,Date,JSON,Set,Object,String,Promise,Buffer};
ctx.importScripts=f=>vm.runInContext(fs.readFileSync(dir+"/"+f,"utf8").replace("const YOLKEE","var YOLKEE"),ctx);
vm.createContext(ctx);vm.runInContext(fs.readFileSync(dir+"/background.js","utf8"),ctx);
setInterval(()=>fs.writeFileSync("/tmp/e2e/extlog",log.join("\n")),300);
