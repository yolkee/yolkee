// Inbox in three tiers: "N for you · N worth a look · N filtered" at the top, each a door; a Worth a Look list under
// For you (sender and one line, tap opens the email, ✓ clears it, Always Tell Me moves it to For you, folded after 5);
// the Today sheet says which tier each message went to. Home's For you stays action-only.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");const errs=[];const now=Date.now()/1000;let scrolled={},opened=[],posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const worth=[{id:"w1",src:"email",from:"Alex Kim <alex@example.edu>",subject:"Notes from today",why:"Shares the class notes",ts:now-60},
 ...[2,3,4,5,6,7].map(i=>({id:"w"+i,src:"email",from:`Friend ${i} <f${i}@example.org>`,subject:"Photos",why:`Sent photos ${i}`,ts:now-60*i}))];
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
 "/api/mail-important":{items:[{id:"1",from:"Sam Lee <sam@example.org>",subject:"Dinner",why:"Asks about dinner",ts:now,src:"email"}],worth,
   stats:{seen:9,kept:1,worth:7,filtered:1,checked:now}},
 "/api/mail-log":{items:[{id:"1",src:"email",from:"Sam Lee",subject:"Dinner",state:"kept",ts:now},
   {id:"w1",src:"email",from:"Alex Kim",subject:"Notes from today",why:"From someone you know",state:"worth",ts:now-60},
   {id:"2",src:"email",from:"Deals Weekly",subject:"50% off",why:"A promotion",state:"filtered",ts:now-90}],kept:1,worth:1,filtered:1},
 "/api/home":{items:[],people:[]},"/api/chats":{chats:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/inbox",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};
  w.HTMLElement.prototype.scrollIntoView=function(){scrolled[this.id]=(scrolled[this.id]||0)+1;};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method==="POST")posts.push(p);
    if(/\/always$/.test(p))return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>({ok:true})};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{})),blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
const top=d=>[...d.querySelectorAll(".sheet")].pop(),close=async d=>{while(d.querySelector(".sheet")){d.querySelector(".scrim")?.click();await W(80);}};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;w.openInMail=id=>opened.push(id);
  const split=d.querySelector(".ib-split")?.textContent.replace(/\s+/g," ")||"";
  ok(/1 for you/.test(split)&&/7 worth a look/.test(split)&&/1 filtered/.test(split),"the counts: for you · worth a look · filtered");
  const box=d.querySelector("#worthLook");
  ok(box&&/Worth a Look/.test(box.textContent)&&/Alex Kim/.test(box.textContent)&&/Shares the class notes/.test(box.textContent),"Worth a Look: sender and one line");
  ok(!/Alex Kim/.test(d.querySelector("#needsYou").textContent),"For you keeps only what needs you");
  const shown=()=>[...box.querySelectorAll(".wl-row")].filter(r=>!r.closest("[hidden]")).length;
  ok(shown()===5&&box.querySelector("[data-wlall]"),"folded after 5, with Show All");
  for(const r of box.querySelectorAll(".wl-row small"))ok(r.textContent.split(/\s+/).length<=9,"a row is one short line: "+r.textContent);
  box.querySelector("[data-wlall]").click();await W(50);ok(shown()===7&&!box.querySelector("[data-wlall]"),"Show All shows the rest");
  box.querySelector('[data-wl="w1"] [data-mid]').click();await W(50);ok(opened.includes("w1"),"tap opens the email");
  box.querySelector('[data-wldone="w2"]').click();await W(100);
  ok(!box.querySelector('[data-wl="w2"]')&&posts.includes("/api/mail-important/w2/done"),"✓ clears it");
  box.querySelector('[data-wlalways="w3"]').click();await W(300);
  ok(posts.includes("/api/mail-important/w3/always"),"Always Tell Me moves it to For you");
  d.querySelector('[data-ibgo="worth"]').click();await W(100);ok(scrolled.worthLook===1,"worth a look: goes to the list");
  d.querySelector('[data-ibgo="all"]').click();await W(300);let s=top(d);
  const tags=s?[...s.querySelectorAll(".wl-tag")].map(t=>t.textContent):[];
  ok(tags.join("|")==="For you|Worth a look|Filtered","today: each row says its tier");
  await close(d);d.querySelector('[data-ibgo="filtered"]').click();await W(300);s=top(d);
  ok(s&&/Deals Weekly/.test(s.textContent)&&!/Alex Kim/.test(s.textContent),"filtered: not the ones worth a look");
  await close(d);
  w.location.hash="#/";await W(800);
  const home=d.querySelector("#v-chat");ok(home&&home.textContent.length>0&&!/Alex Kim|Worth a Look/.test(home.textContent),"Home stays action-only");
  console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
