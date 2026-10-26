// With your Chrome connected, Mac → Browser is your Chrome itself, live (no second browser): its bar and its page.
const fs=require("fs");const {JSDOM}=require("jsdom");const posts=[];
const dom=new JSDOM(fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8"),{runScripts:"dangerously",pretendToBeVisual:true,url:"http://localhost/#/mac",beforeParse(w){w.EventSource=function(){};w.WebSocket=undefined;w.scrollTo=()=>{};w.matchMedia=()=>({matches:false,addListener(){},addEventListener(){}});
 w.fetch=async(u,o)=>{const p=new URL(u,"http://localhost/").pathname;const J=x=>({ok:true,status:200,json:async()=>x,headers:{get:()=>null}});
   if(o&&o.method&&o.method!=="GET"){posts.push(p+" "+(o.body||""));return J({ok:true});}
   if(p==="/api/chrome")return J({connected:true,ready:true,use:true,email:"me@example.com"});
   if(p==="/api/ping")return J({ok:true,authed:true});if(p==="/api/state")return J({ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]});
   if(p==="/api/chats")return J({chats:[]});if(p==="/api/tabs")return J({order:[]});if(p==="/api/browser/state")return J({open:false,enabled:true});if(p==="/api/setup")return J({items:[]});if(p==="/api/devices")return J({here:false,mac:"MacBook",devices:[]});
   if(p==="/api/chrome/shot")return {ok:true,status:200,headers:{get:()=>"image/jpeg"},blob:async()=>new w.Blob(["jpg"])};
   return J({});};w.URL.createObjectURL=()=>"blob:x";w.URL.revokeObjectURL=()=>{};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const errs=[];const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;w.eval("S.macSeg='browser'");await w.eval("loadMac()");await W(400);
 ok(d.querySelector("#v-mac #cpU")&&d.querySelector("#v-mac #cpS")&&!d.querySelector("#v-mac #bpUrl"),"Mac → Browser: your Chrome, live (no second browser)");
 const u=d.querySelector("#v-mac #cpU");if(u){u.value="ubereats.com";d.querySelector("#v-mac #cpF").dispatchEvent(new w.Event("submit",{cancelable:true}));await W(300);}
 ok(posts.some(p=>p.startsWith("/api/chrome")&&/open/.test(p)),"its bar opens a site in your Chrome");
 // anything that needs your Chrome: a new agent chat (the page live there, Take Over to sign in) — never a pop-up
 w.eval("S.chrome={ready:true,use:true,connected:true}");let after=null;w.__after=v=>{after=v;};
 w.eval("macSignin({site:'healthplanco.com',url:'https://member.healthplanco.com',after:v=>window.__after(v)})");await W(200);
 ok(after===true&&!d.querySelector(".cv-sheet"),"connecting a portal: straight to its agent chat (no pop-up)");
 w.eval("macSignin({site:'chase.com',url:'https://www.chase.com'})");await W(1200);
 ok(posts.some(p=>p.startsWith("/api/tasks")&&/https:\/\/www.chase.com in my Chrome/.test(p))&&!d.querySelector(".cv-sheet"),"adding a login: a new agent chat");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
