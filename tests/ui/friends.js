// Friends tab: turn on, people row, posting, interested, interests, friend sheet. Mocked API.
process.on("unhandledRejection",e=>{console.log("Error: REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const now=Date.now()/1000;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let on=false;const posts=[];
const FR={friends:[{handle:"+15555550002",name:"Bob Lee",code:"123456",perms:{free_times:false,places:false,board:true,interests:true},muted:false,interests:["Climbing","Jazz"],common:["Climbing"]}],
  board:[{pid:"p1",kind:"offer",title:"IKEA desk",note:"White",ts:now-7200,mine:false,open:true,from:"+15555550002",name:"Bob Lee"}],
  my_interests:["climbing"],perms:{free_times:"See when you're free",places:"Send you places",board:"See what you post",interests:"See your interests"}};
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/friends",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method==="POST"){posts.push([p,o.body]);if(p==="/api/switch")on=true;
      if(p==="/api/friends/post")return J({ok:true,message:"Sent to 1 friend.",post:{}});return J({ok:true,...FR});}
    if(p==="/api/friends")return J({...FR,on});return J(R[p]||{});};
  const J=x=>({ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(x))});
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;const v=()=>d.querySelector("#v-friends");
 ok(d.querySelector('[data-tab="friends"]')&&d.querySelector('[data-nav="friends"]'),"Friends tab in the bar and sidebar");
 ok(!/Connect with friends/.test(v().textContent)&&/People/.test(v().textContent),"People page: no 'connect' promo while Yolkee friends are off");
 on=true;w.eval("loadFriends()");await W(600);
 ok(v().querySelectorAll(".fr-p").length===2&&/Bob/.test(v().querySelector(".fr-people").textContent),"people row + Add");
 ok(/IKEA desk/.test(v().textContent)&&/In common/.test(v().textContent)&&/Climbing/.test(v().textContent),"board and in common");
 v().querySelector("[data-pint]").click();await W(300);ok(posts.some(p=>p[0]==="/api/friends/post/p1/reply"),"Interested replies");
 v().querySelector("#frPost").click();await W(300);let sh=[...d.querySelectorAll(".sheet")].pop();
 sh.querySelector('[data-k="sell"]').click();ok(!sh.querySelector("#poP").hidden,"sell shows a price");
 sh.querySelector("#poT").value="Bike";sh.querySelector("#poP").value="$80";sh.querySelector(".navbtn.r").click();await W(400);
 const pp=posts.find(p=>p[0]==="/api/friends/post");ok(pp&&JSON.parse(pp[1]).kind==="sell"&&JSON.parse(pp[1]).price==="$80","posts a sale");
 v().querySelector("#frInt").click();await W(300);sh=[...d.querySelectorAll(".sheet")].pop();sh.querySelector('[data-add="Jazz"]').click();sh.querySelector(".navbtn.r").click();await W(400);
 const ip=posts.find(p=>p[0]==="/api/friends/interests");ok(ip&&JSON.parse(ip[1]).tags.includes("Jazz"),"saves interests");
 v().querySelector('.fr-p[data-fr]').click();await W(300);sh=[...d.querySelectorAll(".sheet")].pop();
 ok(/123456/.test(sh.textContent)&&sh.querySelectorAll("[data-perm]").length===4,"friend sheet: safety code + 4 permissions");
 const c=sh.querySelector('[data-perm="free_times"]');c.checked=true;c.dispatchEvent(new w.Event("change"));await W(200);
 ok(posts.some(p=>p[0]==="/api/friends/perm"&&p[1].includes("free_times")),"permission switch posts");
 console.log(errs.length?"FAILED "+JSON.stringify(errs):"all good");process.exit(0);})();
