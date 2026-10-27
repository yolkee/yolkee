// Important People (on People): the ones who matter most, each with what helps Yolkee book for them; Add Someone;
// a private detail goes to the Keychain under their name ("Mia · Passport number"), never shown back.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let CI={people:[{id:"p1",name:"Mia Kim",relation:"Spouse",birthday:"1991-03-14",email:"mia@example.org",about:"Aisle seat.",private:[{what:"Passport number",key:"mia_kim_passport_number",hint:"•••• 67"}]}],you:{name:"Alex Kim",private:[]},
  relations:["Partner","Spouse","Child","Mom","Dad","Parent","Sibling","Grandparent","Friend","Other"]};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/friends",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];let body={};if(o?.method==="POST"||o?.method==="DELETE")posts.push([o.method,p,o.body?JSON.parse(o.body):null]);
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[]};else if(p==="/api/people")body={people:[],book:[],groups:[]};else if(p==="/api/friends")body={on:false};
    else if(p==="/api/circle"&&o?.method==="POST")body={person:{id:"p2"}};else if(p==="/api/circle")body=CI;
    else if(/\/api\/vault\/.+\/reveal/.test(p))body={value:"X1234567"};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2800);const w=dom.window,d=w.document,sec=d.querySelector("#pplCircle");
  ok(sec&&/Important People/.test(sec.textContent)&&/Mia Kim/.test(sec.textContent)&&/Spouse · 1 private detail saved/.test(sec.textContent),"People: your people first, how they're related, what's saved");
  d.querySelector("#ciAdd").click();await W(300);let sh=[...d.querySelectorAll(".sheet")].pop();
  sh.querySelector("#ciN").value="Ana";sh.querySelector('[data-rel="Mom"]').click();sh.querySelector("#ciA").value="Lives in Springfield.";
  sh.querySelector(".navbtn.r").click();await W(400);
  const a=posts.find(x=>x[1]==="/api/circle");ok(a&&a[2].name==="Ana"&&a[2].relation==="Mom"&&/Springfield/.test(a[2].about),"Add Someone: name, how they're related, about them");
  ok(d.querySelector("#ciYou b")?.textContent==="You"&&d.querySelector("#pplCircle .row").id==="ciYou","you first, your passport and more");
  d.querySelector('[data-ci="0"]').click();await W(300);sh=[...d.querySelectorAll(".sheet")].pop();
  const row=sh.querySelector('[data-pvkey="mia_kim_passport_number"]');
  ok(sh.querySelector("#ciN").value==="Mia Kim"&&sh.querySelector('[data-rel="Spouse"]').classList.contains("on")&&/•••• 67/.test(row.textContent)&&!/X1234567/.test(sh.innerHTML),"a saved passport number: hidden, only its last two");
  row.querySelector("[data-pvshow]").click();await W(300);
  ok(/X1234567/.test(row.textContent)&&row.querySelector(".pv-copy"),"tap: the whole number, with Copy");
  ok(sh.querySelector("[data-pscan]")&&/Scan Mia's Passport/.test(sh.textContent),"…and a passport is one photo away");
  sh.querySelector('[data-pvadd="Known Traveler Number"]').click();await W(300);const pv=[...d.querySelectorAll(".sheet")].pop();
  pv.querySelector("#pvV").value="KTN12345";pv.querySelector(".navbtn.r").click();await W(400);
  const v=posts.find(x=>x[1]==="/api/vault");ok(v&&v[2].label==="Mia Kim · Known Traveler Number"&&v[2].value==="KTN12345","not saved yet: Add, and it goes to the Keychain under their name");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
