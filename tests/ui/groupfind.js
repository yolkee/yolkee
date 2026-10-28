// Finding a time with a group: Share My Free Times → A Group (with what it's for); on Calendar, who replied and
// the time that suits the most people; Book & Invite puts it on the calendar and the invite to everyone waits for
// your OK. Where: Zoom with your own link (found in your calendar), which goes in the invite.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const G={groups:[{k:"g1",title:"Book club",minutes:60,made:1,people:[{who:"Sam",email:"sam@example.org"},{who:"Mia",email:"mia@example.org"}],
  best:[{start:"2026-10-28T14:00",n:2,who:["Sam","Mia"]},{start:"2026-10-29T10:00",n:1,who:["Sam"]}]}]};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/calendar",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];let body={};if(o?.method==="POST")posts.push([p,o.body?JSON.parse(o.body):null]);
    if(p==="/api/ping")body={ok:true,authed:true};else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
    else if(p==="/api/chats")body={chats:[]};else if(p==="/api/booking/groups")body=G;else if(p==="/api/booking")body={email:"alex@example.org",emails:["alex@example.org"],place:"",links:{zoom:"https://zoom.us/j/5550001234"},found:["zoom"]};
    else if(p==="/api/booking/groups/g1/book")body={ok:true,invite:true,people:2};
    else if(p==="/api/booking/link")body={url:"https://yolkee.dev/book/#abc",until:"2026-11-03T23:59",code:"g2"};
    else if(p==="/api/calendar")body={allowed:true,events:[]};else if(p==="/api/tasks")body={id:9,chat_id:4};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3000);const w=dom.window,d=w.document;
  const row=d.querySelector('#calGroups [data-grp="0"]');
  ok(row&&/Book club/.test(row.textContent)&&/2 replied/.test(row.textContent)&&/works for 2/.test(row.textContent),"Calendar: who replied, and the time that suits the most");
  row.click();await W(300);let sh=[...d.querySelectorAll(".sheet")].pop();
  ok(/2 of 2: Sam, Mia/.test(sh.textContent)&&/sam@example.org/.test(sh.textContent),"the best times, who can come, who replied");
  sh.querySelector('[data-book="0"]').click();await W(600);
  const t=posts.find(x=>x[0]==="/api/booking/groups/g1/book");ok(t&&t[1].start==="2026-10-28T14:00","Book & Invite: that time, on the calendar");
  ok(/invite to everyone is waiting for your OK/.test(d.querySelector(".toast")?.textContent||d.body.textContent),"and the invite waits for your OK");
  w.location.hash="#/calendar";await W(600);w.eval("freeTimesSheet()");await W(400);sh=[...d.querySelectorAll(".sheet")].pop();
  ok(sh.querySelector("#ftTW").hidden,"one person: no 'For' field");
  sh.querySelector('[data-seg="group"] [data-v="1"]').click();ok(!sh.querySelector("#ftTW").hidden,"A Group: what it's for");
  ok(!sh.querySelector('[data-pl] [data-v=""]')&&sh.querySelector('[data-pl] button').dataset.v==="in_person"&&sh.querySelector('[data-pl] [data-v="in_person"]').classList.contains("on")&&!sh.querySelector("#ftWhere").hidden,"In Person first, with its place; no Any");
  sh.querySelector('[data-pl] [data-v="zoom"]').click();
  ok(!sh.querySelector("#ftWhere").hidden&&sh.querySelector("#ftWhereV").value==="https://zoom.us/j/5550001234"&&/Found in your calendar/.test(sh.querySelector("#ftWhereF").textContent),"Zoom: your own link, found in your calendar");
  ok(!sh.querySelector('[data-pl] [data-v="phone"]')&&sh.querySelector('[data-pl] [data-v="zoom"] svg')&&sh.querySelector('[data-pl] [data-v="zoom"]').getAttribute("aria-label")==="Zoom","Zoom, Meet, Teams as icons; no Phone");
  sh.querySelector("#ftTitle").value="Book club";sh.querySelector("#ftGo").click();await W(500);
  const l=posts.find(x=>x[0]==="/api/booking/link");ok(l&&l[1].group===true&&l[1].title==="Book club"&&l[1].days===14,"the link is a group link, for two weeks");
  ok(l&&l[1].place==="zoom"&&l[1].meet_url==="https://zoom.us/j/5550001234","the link says Zoom; your link is kept for the invite");
  ok(/Book club: which times work for you\?/.test(decodeURIComponent(sh.querySelector('a[href^="sms:"]')?.getAttribute("href")||"")),"the message asks everyone which times work");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
