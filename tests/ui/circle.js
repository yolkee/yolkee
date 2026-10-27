// Important People (on People): the ones who matter most, each with what helps Yolkee book for them; Add Someone;
// a private detail goes to the Keychain under their name ("Mia · Passport number"), never shown back.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let CI={people:[{id:"p1",name:"Mia Kim",relation:"Spouse",birthday:"1991-03-14",email:"mia@example.org",about:"Aisle seat.",private:["Passport number"]}],
  relations:["Partner","Spouse","Child","Mom","Dad","Parent","Sibling","Grandparent","Friend","Other"]};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/friends",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];let body={};if(o?.method==="POST"||o?.method==="DELETE")posts.push([o.method,p,o.body?JSON.parse(o.body):null]);
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[]};else if(p==="/api/people")body={people:[],book:[],groups:[]};else if(p==="/api/friends")body={on:false};
    else if(p==="/api/circle"&&o?.method==="POST")body={person:{id:"p2"}};else if(p==="/api/circle")body=CI;
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2800);const w=dom.window,d=w.document,sec=d.querySelector("#pplCircle");
  ok(sec&&/Important People/.test(sec.textContent)&&/Mia Kim/.test(sec.textContent)&&/Spouse · 1 private detail saved/.test(sec.textContent),"People: your people first, how they're related, what's saved");
  d.querySelector("#ciAdd").click();await W(300);let sh=[...d.querySelectorAll(".sheet")].pop();
  sh.querySelector("#ciN").value="Ana";sh.querySelector('[data-rel="Mom"]').click();sh.querySelector("#ciA").value="Lives in Springfield.";
  sh.querySelector(".navbtn.r").click();await W(400);
  const a=posts.find(x=>x[1]==="/api/circle");ok(a&&a[2].name==="Ana"&&a[2].relation==="Mom"&&/Springfield/.test(a[2].about),"Add Someone: name, how they're related, about them");
  d.querySelector('[data-ci="0"]').click();await W(300);sh=[...d.querySelectorAll(".sheet")].pop();
  ok(sh.querySelector("#ciN").value==="Mia Kim"&&sh.querySelector('[data-rel="Spouse"]').classList.contains("on")&&/Saved/.test(sh.querySelector('[data-cipv="Passport number"]').textContent),"open: everything filled in, the passport shown only as Saved");
  sh.querySelector('[data-cipv="Known Traveler Number"]').click();await W(300);const pv=[...d.querySelectorAll(".sheet")].pop();
  pv.querySelector("#pvV").value="KTN12345";pv.querySelector(".navbtn.r").click();await W(400);
  const v=posts.find(x=>x[1]==="/api/vault");ok(v&&v[2].label==="Mia Kim · Known Traveler Number"&&v[2].value==="KTN12345","a private detail goes to the Keychain under their name");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
