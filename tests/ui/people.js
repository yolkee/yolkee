// People: everyone you text right away (newest first, real names/photos), no suggestions on top; Text from the row;
// a person: Text / Call / Meet Up, "Catch Me Up" only when you tap it; Invite a Friend by iMessage (you see the text).
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e.stack||"").split("\n")[1]);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const posts=[];let caught=false;
const P=()=>({contacts:true,error:"",people:[
 {key:"5551234567",handle:"+15551234567",name:"Mom",relation:"family",contact:"c1",close:3,n:1240,phones:["+15551234567","+15551110000"],emails:["mom@x.org"],days:0,bday_in:1,birthday:"10-19",about:[],likes:[],gifts:[],notes:[],yolkee:false},
 {key:"sam@example.com",handle:"sam@example.com",name:"Sam Lee",relation:"",contact:"",close:2,n:80,phones:["+15550001111"],emails:["sam@example.com"],days:3,bday_in:null,birthday:"",
  about:caught?["Starting a new job"]:[],likes:caught?["sushi"]:[],gifts:caught?["Chalk bag"]:[],notes:[],yolkee:false},
 {key:"ann@x.org",handle:"ann@x.org",name:"Ann",relation:"friend",contact:"",days:20,bday_in:null,birthday:"",about:[],likes:[],gifts:[],notes:[],yolkee:true,linked:"ann@x.org"}],
 book:[{key:"5550007777",handle:"+15550007777",name:"Amy Park",relation:"",contact:"",days:null,bday_in:null,birthday:"",about:[],likes:[],gifts:[],notes:[],yolkee:false},
  {key:"5550008888",handle:"+15550008888",name:"Ben Ortiz",relation:"",contact:"",days:null,bday_in:null,birthday:"",about:[],likes:[],gifts:[],notes:[],yolkee:false}]});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
 "/api/chats":{chats:[]},"/api/tabs":{order:[]},"/api/friends":{on:false}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/friends",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method&&o.method!=="GET")posts.push([p,o.body||""]);
    let body=R[p]||{ok:true};if(p==="/api/people")body=P();
    if(p==="/api/people/invite")body=o.body==="{}"?{text:"Hey! I've been using Yolkee… https://github.com/yolkee/yolkee"}:/"send":true/.test(o.body)?{ok:true}:{text:"Hey Sam! I've been using Yolkee… https://github.com/yolkee/yolkee",to:"Sam Lee"};
    if(/catchup$/.test(p)){caught=true;body={ok:true};}
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,v=d.querySelector("#v-friends");
 const folded=!v.querySelector('[data-pp="5551234567"]')&&/People You Know/.test(v.textContent)&&!/Close to You/.test(v.textContent);
 v.querySelector("#pplBook").click();await W(600);
 const rows=[...v.querySelector("#pplBook").parentNode.querySelectorAll(".pp-open b")].map(b=>b.textContent.replace("♥","").trim());
 ok(folded,"everyone in one People You Know list, folded until you tap it");
 {ok(v.querySelector("#pplBdOpen")&&!v.querySelector("[data-pb]"),"Birthdays: folded into one row");
 v.querySelector("#pplBdOpen").click();await W(600);const bs=v.querySelector("#pplBd");
 ok(bs&&bs.querySelectorAll("[data-pb]").length===1&&/Mom/.test(bs.textContent)&&/Tomorrow · October 19/.test(bs.textContent)&&!bs.querySelector("#pplRemind"),"tap: who's soon (how early is set on the person's birthday)");
 bs.querySelector('[data-pbtext="5551234567"]').click();await W(600);
 ok(posts.some(p=>p[0]==="/api/tasks"&&/happy-birthday text to Mom/.test(p[1])),"…Text: a happy-birthday draft in a chat");
 d.querySelectorAll("#layer .navbtn.l").forEach(b=>b.click());dom.window.location.hash="#/friends";await W(900);
 if(!v.querySelector('[data-pp="5551234567"]')){v.querySelector("#pplBook").click();await W(500);}
 v.querySelector('[data-pp="5551234567"]').click();await W(400);
 d.querySelector("#psRemind").click();await W(300);[...d.querySelectorAll(".asheet button")].find(b=>b.textContent==="3 Days Before").click();await W(300);
 ok(posts.some(p=>p[0]==="/api/people/remind"&&/"days":3/.test(p[1])),"…Remind Me: pick how many days before");}
 ok(rows.join()==="Amy Park,Ann,Ben Ortiz,Mom,Sam Lee","the people you text and your contacts together, A to Z");
 ok(!/Reach Out|Coming Up|Your People|Getting to know/.test(v.textContent),"no suggestions on top");
 ok(/🎂 Tomorrow/.test(v.querySelector('[data-pp="5551234567"]').textContent)&&!/Today|Yesterday|days ago/.test(v.textContent),"no times on rows; a close birthday shows quietly");
 ok(v.querySelector('[data-pp="5551234567"] .pp-heart')&&!v.querySelector('[data-pp="5550007777"] .pp-heart'),"the people you text most: a small heart");
 ok(v.querySelector('[data-pinv="5550007777"]')&&!v.querySelector('[data-pinv="ann@x.org"]'),"Invite on everyone who isn't on Yolkee yet");
 v.querySelector('[data-pinv="sam@example.com"]').click();await W(600);{const iv=[...d.querySelectorAll(".sheet")].pop();
 ok(iv&&/Invite Sam/.test(iv.textContent)&&/Hey Sam!/.test(iv.querySelector("#ivT").value)&&!posts.some(p=>/"send":true/.test(p[1])),"Invite from the row: the text first, nothing sent yet");
 [...d.querySelectorAll(".sheet")].forEach(x=>x.remove());[...d.querySelectorAll(".scrim")].forEach(x=>x.remove());}
 ok(v.querySelector("#pplInvite .fr-av"),"Invite a Friend has an avatar like everyone else");
 ok([...v.querySelectorAll(".pp-letter")].map(x=>x.textContent).join()==="A,B,M,S"&&v.querySelector('[data-pp="5550007777"]'),"then all your contacts, A to Z");
 ok(v.querySelector('[data-pp="ann@x.org"] .pp-ykb')&&!v.querySelector('[data-pp="sam@example.com"] .pp-ykb'),"🥚 on the avatar: they use Yolkee");
 ok(v.querySelector('[data-pp="5551234567"]').parentNode.querySelectorAll(".pp-meter i.on").length===3&&v.querySelector('[data-pp="sam@example.com"]').parentNode.querySelectorAll(".pp-meter i.on").length===2,"closeness from your texts: a small meter");
 v.querySelector('[data-pp="5551234567"]').click();await W(300);{const s0=d.querySelector(".sheet");
 ok(!/texts this year|A draft in your voice|Find a time|from your texts/.test(s0.textContent)&&s0.querySelectorAll("[data-pnum]").length===2&&/mom@x.org/.test(s0.textContent)&&s0.querySelector('a[href="mailto:mom@x.org"]'),"a person: every number and email (text, call, mail); no small hint text");
 s0.querySelector('[data-pnum="+15551110000"]').click();await W(600);
 ok(posts.some(p=>p[0]==="/api/tasks"&&/\+15551110000/.test(p[1])),"text that exact number");}
 d.querySelectorAll("#layer .navbtn.l").forEach(b=>b.click());dom.window.location.hash="#/friends";await W(900);
 d.querySelector('#v-friends [data-pp="ann@x.org"]').click();await W(300);{const pin=d.querySelector(".sheet #psPin");
 const tg=d.querySelector(".sheet .pp-tg");ok(tg&&!tg.classList.contains("off")&&tg.querySelectorAll("[data-tg]").length===4,"With Their Agent: 4 things, on (Ann is connected)");
 ok(pin&&!pin.checked,"Keep at Top switch");pin.checked=true;pin.dispatchEvent(new dom.window.Event("change",{bubbles:true}));await W(300);
 ok(posts.some(p=>p[0]==="/api/people/ann%40x.org"&&/"pinned":true/.test(p[1])),"…keeps them first");
 d.querySelector('.sheet [data-tg="place"]').click();await W(400);[...d.querySelectorAll(".asheet button")].find(b=>/Dinner/.test(b.textContent)).click();await W(300);
 ok(posts.some(p=>p[0]==="/api/friends/together"&&/"what":"taste"/.test(p[1])&&/Dinner/.test(p[1])),"Pick a Place: asks their agent for tastes");}
 d.querySelectorAll("#layer .navbtn.l,#layer .asheet .cancel").forEach(b=>b.click());dom.window.location.hash="#/friends";await W(900);
 d.querySelector('#v-friends [data-pp="5551234567"]').click();await W(300);{const tg=d.querySelector(".sheet .pp-tg");
 ok(tg&&tg.classList.contains("off"),"not on Yolkee: the four are grey");
 tg.querySelector('[data-tg="gift"]').click();await W(400);const as=d.querySelector(".asheet");
 ok(as&&/isn't on Yolkee yet/.test(as.textContent)&&/Invite Mom/.test(as.textContent),"tap one: invite them");}
 d.querySelectorAll("#layer .navbtn.l").forEach(b=>b.click());dom.window.location.hash="#/friends";await W(900);
 v.querySelector('[data-ptext="sam@example.com"]').click();await W(600);
 ok(posts.some(p=>p[0]==="/api/tasks"&&/Draft a short, warm text to Sam Lee/.test(p[1])),"Text from the row: a draft in a chat");
 d.querySelectorAll("#layer .navbtn.l").forEach(b=>b.click());dom.window.location.hash="#/friends";await W(900);
 d.querySelector('#v-friends [data-pp="sam@example.com"]').click();await W(300);let sh=d.querySelector(".sheet");
 ok(sh&&sh.querySelector("#psText")&&sh.querySelector("#psCall").getAttribute("href")==="facetime-audio:sam@example.com"&&sh.querySelector("#psMeet"),"a person: Text, Call, Meet Up");
 ok(sh.querySelector("#psCatch")&&!/Going On/.test(sh.textContent),"Catch Me Up only when you ask");
 sh.querySelector("#psCatch").click();await W(800);sh=d.querySelector(".sheet");
 ok(posts.some(p=>/sam%40example.com\/catchup$|sam@example.com\/catchup$/.test(p[0]))&&/Starting a new job/.test(sh.textContent)&&/sushi/.test(sh.textContent),"…then what's going on, likes and gift ideas");
 sh.querySelector("#psInvite").click();await W(700);sh=d.querySelector(".sheet");
 ok(sh&&/Invite Sam/.test(sh.textContent)&&/Hey Sam!/.test(sh.querySelector("#ivT").value)&&!posts.some(p=>/"send":true/.test(p[1])),"Invite: you see the text first; nothing sent yet");
 sh.querySelector("#ivT").value="Hey Sam, try this: link";sh.querySelector(".navbtn.r").click();await W(300);
 ok(posts.some(p=>p[0]==="/api/people/invite"&&/"send":true/.test(p[1])&&/try this/.test(p[1])),"Send: your words, from your iMessage");
 let opened="";dom.window.HTMLAnchorElement.prototype.click=function(){opened=this.href;};d.querySelectorAll("#layer .navbtn.l").forEach(b=>b.click());
 d.querySelector("#pplInvite").click();await W(300);
 ok(/^sms:&body=Hey/.test(opened)&&!d.querySelector(".sheet [data-iv]"),"Invite a Friend: Messages opens with the invite written; you pick who (no second list)");
 d.querySelectorAll(".scrim").forEach(x=>x.click());await W(200);
 d.querySelector('#v-friends [data-pp="5550008888"]').click();await W(300);
 {const b=d.querySelector(".sheet #psBday");let asked=false;dom.window.prompt=()=>{asked=true;return "";};b.click();await W(300);
  const sh=[...d.querySelectorAll(".sheet")].pop();ok(!asked&&sh.querySelector("#bdT"),"Birthday: type it in the app's own sheet, not a browser pop-up");
  const t=sh.querySelector("#bdT");t.value="3/7";t.dispatchEvent(new dom.window.Event("input"));ok(/Saves as March 7/.test(sh.textContent),"'3/7' → March 7");
  t.value="12月25日";t.dispatchEvent(new dom.window.Event("input"));ok(/December 25/.test(sh.textContent),"'12月25日' → December 25");
  t.value="March 7";sh.querySelector(".navbtn.r").click();await W(900);
  ok(posts.some(p=>/"birthday":"03-07"/.test(p[1])),"…saved as March 7");
  ok(d.querySelector("#psRemind"),"…and right under it: how early to remind you");
  ok(dom.window.bdayParse("2/30")===null&&dom.window.bdayParse("14 Feb")==="02-14","a day that doesn't exist is caught; '14 Feb' works");
  posts.length=0;dom.window.bdaySheet("Mom","03-07",v=>posts.push(["bd",JSON.stringify({birthday:v})]));await W(200);
  const s2=[...d.querySelectorAll(".sheet")].pop();ok(s2.querySelector("#bdT").value==="March 7","an existing birthday shows, ready to edit");
  s2.querySelector("#bdDel").click();await W(200);ok(posts.some(p=>p[1]==='{"birthday":""}'),"Remove Birthday clears it");}
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})();
