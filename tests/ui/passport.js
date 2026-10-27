// A passport into People: one photo; what the Mac read shown back; whose it is already chosen (you, one of your
// people, or someone new) and one tap saves it. Nothing to type.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const P={surname:"Eriksson",given:"Anna Maria",name:"Anna Maria Eriksson",number:"L898902C3",nationality:"UTO",birth:"1974-08-12",expiry:"2031-04-15",sex:"Female",complete:true};
const CI={people:[{id:"p1",name:"Anna Eriksson",relation:"Spouse",private:[]}],relations:["Partner","Spouse","Child","Mom","Dad","Other"]};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/friends",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];let body={};if(o?.method==="POST")posts.push([p,o.body instanceof w.FormData?"form":o.body?JSON.parse(o.body):null]);
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[]};else if(p==="/api/people")body={people:[],book:[],groups:[]};else if(p==="/api/friends")body={on:false};
    else if(p==="/api/circle")body=CI;else if(p==="/api/passport/read")body={passport:P,whose:{kind:"person",id:"p1",name:"Anna Eriksson"}};
    else if(p==="/api/passport/save")body={ok:true,saved:["Passport number"],who:"Anna Eriksson"};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2800);const w=dom.window,d=w.document;
  ok(/Add from a Passport/.test(d.querySelector("#pplCircle")?.textContent||""),"People: Add from a Passport");
  let made=null;const orig=d.createElement.bind(d);d.createElement=t=>{const e=orig(t);if(t==="input")made=e;return e;};
  d.querySelector("#ciPass").click();await W(50);
  Object.defineProperty(made,"files",{value:[new w.File(["x"],"page.jpg",{type:"image/jpeg"})]});made.onchange();await W(500);
  const sh=[...d.querySelectorAll(".sheet")].pop();
  ok(/L898902C3/.test(sh.textContent)&&/Apr 15, 2031/.test(sh.textContent)&&!sh.querySelector("input:not([type=file]),textarea"),"what was read, shown back, nothing to type");
  ok(sh.querySelector('[data-to="p1"]').classList.contains("on"),"whose: already Anna");
  sh.querySelector(".navbtn.r").click();await W(400);
  const s=posts.find(x=>x[0]==="/api/passport/save");ok(s&&s[1].to==="p1"&&s[1].passport.number==="L898902C3","one tap: saved to Anna's private details");
  ok(posts.some(x=>x[0]==="/api/passport/read"&&x[1]==="form"),"the photo went to the Mac only");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
