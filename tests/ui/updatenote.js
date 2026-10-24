// A new version that waits for your tap: a message in the Updates chat with Update Now (Face ID, then it updates).
// The same card in an AI's reply does nothing.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const now=Date.now()/1000,posts=[];
const card="\n\n```cards\n"+JSON.stringify([{type:"update",head:"bbb2222"}])+"\n```";
const base={backend:null,thread_id:5,attachments:[],created_at:now-60,updated_at:now,error_code:null,error_text:"",error_detail:"",can_continue:false,steps:[],files:[],approvals:[]};
const msgs=[{...base,id:1,prompt:"Update",label:"Update",status:"done",source:"yolkee",result:"A new version of Yolkee is ready.\n\n- Text Me answers back"+card},
            {...base,id:2,prompt:"hi",status:"done",source:"web",result:"Sure."+card}];
const R={"/api/ping":{ok:true,authed:true,build:"dev-aaa1111-1"},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/tabs":{order:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/5",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method&&o.method!=="GET")posts.push([p,o.body||""]);
    let body=R[p]||{ok:true};if(p.startsWith("/api/chats/5"))body={chat:{id:5,title:"Updates"},messages:msgs};else if(p.startsWith("/api/chats"))body={chats:[{id:5,title:"Updates",unread:1,updated_at:now}]};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.URL.createObjectURL=()=>"blob:x";w.URL.revokeObjectURL=()=>{};w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3000);const d=dom.window.document;
 const btns=d.querySelectorAll("[data-updnow]");
 ok(btns.length===1&&/Update Now/.test(btns[0].textContent),"Yolkee's note has Update Now; an AI reply's copy shows nothing");
 const T=[...d.body.querySelectorAll("*")].filter(x=>!x.closest("script")&&!x.children.length).map(x=>x.textContent).join(" ");
 ok(/Text Me answers back/.test(T)&&!/"type":"update"/.test(T),"what's new, in plain words");
 btns[0].click();await W(400);
 ok(posts.some(p=>p[0]==="/api/dev/update"),"one tap: Restart & Update");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
