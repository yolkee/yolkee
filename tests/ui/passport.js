// An ID into People: "Scan an ID" is the first row of Add Someone (no separate passport row, no small print); one
// photo; what the Mac read shown back under the kind of ID it was; whose it is already chosen (you, one of your
// people, or someone new) and one tap saves it. Nothing to type. A driver's license reads the same way.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const P={doc:"Passport",surname:"Eriksson",given:"Anna Maria",name:"Anna Maria Eriksson",number:"L898902C3",nationality:"UTO",birth:"1974-08-12",expiry:"2031-04-15",sex:"Female",complete:true};
const DL={doc:"Driver's license",surname:"Sample",given:"Jordan",name:"Jordan Sample",number:"D1234567",state:"CA",nationality:"",birth:"1990-01-15",expiry:"2031-01-15",sex:"Female",complete:true};
let READ={passport:P,whose:{kind:"person",id:"p1",name:"Anna Eriksson"}};
const CI={people:[{id:"p1",name:"Anna Eriksson",relation:"Spouse",private:[]}],relations:["Partner","Spouse","Child","Mom","Dad","Other"]};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/friends",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];let body={};if(o?.method==="POST")posts.push([p,o.body instanceof w.FormData?"form":o.body?JSON.parse(o.body):null]);
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[]};else if(p==="/api/people")body={people:[],book:[],groups:[]};else if(p==="/api/friends")body={on:false};
    else if(p==="/api/circle")body=CI;else if(p==="/api/passport/read"){await new Promise(r=>setTimeout(r,60));body=READ;}
    else if(p==="/api/passport/save")body={ok:true,saved:["Passport number"],who:"Anna Eriksson"};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2800);const w=dom.window,d=w.document;
  const sec=d.querySelector("#pplCircle")?.textContent||"";
  ok(!d.querySelector("#ciPass")&&!/Passport|photo isn't kept/.test(sec),"People: no separate passport row, no small print");
  let made=null;const orig=d.createElement.bind(d);d.createElement=t=>{const e=orig(t);if(t==="input")made=e;return e;};
  const pick=async(name)=>{Object.defineProperty(made,"files",{value:[new w.File(["x"],name,{type:"image/jpeg"})]});made.onchange();
    const t=[...d.querySelectorAll(".toast")].map(x=>x.textContent.trim()).join(" | ");await W(500);return t;};
  d.querySelector("#ciAdd").click();await W(300);let sh=[...d.querySelectorAll(".sheet")].pop();
  const first=sh.querySelector(".sheet-body .row");
  ok(first&&first.id==="ciScan"&&first.textContent.trim()==="Scan an ID"&&!first.querySelector("small"),"Add Someone: Scan an ID first, nothing under it");
  first.click();await W(50);
  const toast=await pick("page.jpg");
  ok(toast==="Reading the ID…","toast: Reading the ID…");
  sh=[...d.querySelectorAll(".sheet")].pop();
  ok(sh.querySelector(".sheet-nav b").textContent==="Passport"&&/Passport number/.test(sh.textContent),"confirm: says it was a passport");
  ok(/L898902C3/.test(sh.textContent)&&/Apr 15, 2031/.test(sh.textContent)&&!sh.querySelector("input:not([type=file]),textarea"),"what was read, shown back, nothing to type");
  ok(sh.querySelector('[data-to="p1"]').classList.contains("on"),"whose: already Anna");
  sh.querySelector(".navbtn.r").click();await W(400);
  const s=posts.find(x=>x[0]==="/api/passport/save");ok(s&&s[1].to==="p1"&&s[1].passport.number==="L898902C3","one tap: saved to Anna's private details");
  ok(posts.some(x=>x[0]==="/api/passport/read"&&x[1]==="form"),"the photo went to the Mac only");
  // a driver's license, for someone new
  READ={passport:DL,whose:{kind:"new",name:"Jordan Sample"}};posts.length=0;
  d.querySelector("#ciAdd").click();await W(300);[...d.querySelectorAll(".sheet")].pop().querySelector("#ciScan").click();await W(50);
  await pick("back.jpg");sh=[...d.querySelectorAll(".sheet")].pop();
  ok(sh.querySelector(".sheet-nav b").textContent==="Driver's license"&&/Driver's license number/.test(sh.textContent)&&/D1234567/.test(sh.textContent)&&/CA/.test(sh.textContent),"a license: says so, its number and state");
  ok(!/passport/i.test(sh.textContent)&&sh.querySelector('[data-to="new"]').classList.contains("on"),"…no word of a passport, and it's someone new");
  sh.querySelector('[data-prel="Mom"]').click();sh.querySelector(".navbtn.r").click();await W(400);
  const s2=posts.find(x=>x[0]==="/api/passport/save");ok(s2&&s2[1].to==="new"&&s2[1].relation==="Mom"&&s2[1].passport.doc==="Driver's license","saved as a license, for a new person");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
