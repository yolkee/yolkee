// Your color everywhere: before the Mac answers (splash, lock, sign-in) it's the one you picked, never yellow.
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:new VirtualConsole(),
 beforeParse(w){w.localStorage.setItem("yolkee.color","gray");w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};
  w.fetch=async(u)=>{const p=String(u).split("?")[0];return {ok:p==="/api/ping",status:p==="/api/ping"?200:423,headers:{get:()=>"application/json"},json:async()=>p==="/api/ping"?{ok:true,authed:true,locked:true}:{locked:true}};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
setTimeout(()=>{const w=dom.window,d=w.document;
 ok(w.eval("look()===COLORS.gray"),"no state yet: your color, not yellow");
 ok(w.eval('document.documentElement.style.getPropertyValue("--p-rgb")').trim()==="80,90,105","the lock tile and bars use it too");
 ok(!/#ffd84d/.test(d.querySelector("#lockYolkee")?.innerHTML||""),"the locked agent isn't yellow");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);},3200);
