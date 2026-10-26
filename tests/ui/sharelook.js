// Share Pumpkin: one clear Share Image button, then each app as its own icon tile (drawn here, no fetched logos);
// in the US Messages and WhatsApp come first, WeChat and RedNote at the end
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/home",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:new VirtualConsole(),
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u)=>{const p=String(u).split("?")[0];let b={ok:true};if(p==="/api/ping")b={ok:true,authed:true};else if(p==="/api/state")b={ais:["claude"],agent:{name:"Pumpkin"},start_done:true,onboarded:true,waiting:[]};
   else if(p.startsWith("/api/chats"))b={chats:[]};
   return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>b};};w.EventSource=class{close(){}addEventListener(){}};}});
const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
setTimeout(()=>{const d=dom.window.document,box=d.createElement("div");box.innerHTML=dom.window.shareButtons();
 const go=box.querySelector(".sh-go .hs-go");ok(go&&go.dataset.to==="share"&&go.textContent==="Share Image","one clear Share Image button on top");
 const apps=[...box.querySelectorAll(".sh-apps [data-to]")];ok(apps.length>=10&&!apps.some(b=>b.dataset.to==="share"),"the places to send it sit in a row below");
 ok(box.querySelector('[data-to="messages"] .sh-tile[style*="gradient"]')&&!box.querySelector(".sh-ic img"),"each app looks like its own icon, drawn here (no fetched logos)");
 const ks=[...box.querySelectorAll("[data-to]")].map(b=>b.dataset.to);ok(ks.indexOf("messages")<ks.indexOf("wechat")&&ks.indexOf("whatsapp")<ks.indexOf("wechat")&&ks.at(-1)==="rednote","Messages and WhatsApp first, WeChat near the end: "+ks.join(","));
 ok(["save","copy","wechat"].every(k=>box.querySelector(`[data-to="${k}"]`)),"Save Image, Copy Text and WeChat are still there");
 const C=dom.window.eval("CARDS");ok(C.length===1&&C.every(k=>!k.scene&&k.title("Pumpkin","Sam")&&k.say("Pumpkin","Sam")),"one picture: one big line and one short sentence, no drawn scene");
 ok(C.length===1&&C[0].title()==="Meet Yolkee"&&C.every(k=>k.crew.length>=3)&&!C.some(k=>/Pumpkin|undefined/.test(k.title()+k.say())),"one picture: Yolkee itself with a crowd of colours, not one person's helper");
 ok(/open source/i.test(dom.window.eval("shareText()"))&&/runs on your Mac/.test(dom.window.eval("shareText()")),"the words: the AI agent that runs on your Mac, open source");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);},3000);
