// Home: weather taps use where you are now; briefs come as chat messages (no tiles); new mail → banner, +N, red counts; asks fold.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e&&e.stack||"").split("\n")[1]);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const now=Date.now()/1000;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const d0=new Date(),today=`${d0.getFullYear()}-${String(d0.getMonth()+1).padStart(2,"0")}-${String(d0.getDate()).padStart(2,"0")}`;
const calls=[];let geo=0;
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
 "/api/home":{greeting:"Good morning",line:"",items:[],people:[],weather:{place:"Boston",now:61,unit:"°F",sky:"sunny",high:66,low:50,rain:0,here:true}},
 "/api/reports":{reports:[{id:today+"-morning",kind:"morning",date:today,summary:"Three meetings, one package."}],morning:"08:00",evening:"20:00",chat:9},
 "/api/chats/9":{chat:{id:9,title:"Briefs"},messages:[{id:1,prompt:"Morning brief",label:"Morning brief",source:"yolkee",status:"done",result:"Three meetings, one package.",steps:[],approvals:[],files:[],attachments:[],created_at:Date.now()/1000}]},
 "/api/reports/now":{id:today+"-evening",kind:"evening",summary:"Calm evening"},
 "/api/mail-important":{items:[{id:"1",from:"Ann <a@x.org>",subject:"Lunch",why:"Asks about lunch",ts:now,src:"email"}],stats:{seen:1,kept:1,filtered:0,checked:now}},
 "/api/weather":{place:"Boston",now:61,unit:"°F",sky_now:"sunny",feels:60,today:{high:66,low:50,rain:0},hours:[],wear:[],here:true},
 "/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}},"/api/chats":{chats:[]},"/api/tabs":{order:[]},"/api/approvals":{approvals:[]},"/api/mail-log":{items:[]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  Object.defineProperty(w.navigator,"geolocation",{value:{getCurrentPosition(ok){geo++;ok({coords:{latitude:42.36,longitude:-71.06,accuracy:20}});}}});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const full=String(u),p=full.split("?")[0];calls.push(full+(o&&o.body?" "+o.body:""));
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;w.eval("loadImportant()");await W(800);
 const v=d.querySelector("#v-chat");
 ok(!/Use my location/.test(v.textContent),"no separate Use my location");
 const wx=v.querySelector("#helloWx .wx");ok(wx&&wx.querySelector(".wx-pin"),"weather shows a location pin");
 const g0=geo;wx.click();await W(900);ok(geo>g0&&calls.some(c=>/\/api\/home\?lat=42\.36/.test(c)),"tap the weather: it uses where you are now");
 ok(d.querySelector("#layer .wx-sheet"),"…then shows today's weather");d.querySelector("#layer .navbtn.l")?.click();await W(300);
 ok(!v.querySelector("#briefs")&&!/Morning Brief/.test(v.textContent),"no brief tiles on Home: briefs arrive in chat");
 // new things → banner with +N, red counts
 ok(d.querySelector("#inboxBadge")&&!d.querySelector("#inboxBadge").hidden&&d.querySelector("#inboxBadge").textContent==="1","Inbox shows 1 new");
 ok(d.querySelector(".arr"),"a banner says something came in");
 d.querySelector(".arr")?.remove();
 const R2=R["/api/mail-important"].items;R2.unshift({id:"2",from:"Bo",why:"Free Friday?",ts:now,src:"text"},{id:"3",from:"Cy",subject:"Invoice",why:"Invoice due",ts:now,src:"email"});
 w.eval("loadImportant()");await W(600);
 const a=d.querySelector(".arr");ok(a&&/\+1/.test(a.textContent)&&/Bo texted you/.test(a.textContent),"two more arrive: 'Bo texted you' +1");
 ok(d.querySelector("#inboxBadge").textContent==="3","Inbox count 3");
 a.click();await W(1900);ok(w.location.hash==="#/inbox"&&!d.querySelector("#inboxBadge").hidden&&d.querySelectorAll(".ny-row.new").length>0,"tap → Inbox: the new ones are marked, and stay counted until you open them");
 // a new brief: banner → the Briefs chat, where Yolkee's message stands alone
 R["/api/reports"].reports.push({id:today+"-evening",kind:"evening",date:today,summary:"Calm evening ahead."});
 d.querySelectorAll(".arr").forEach(x=>x.remove());w.location.hash="#/chat";await W(900);
 const ab=d.querySelector(".arr");ok(ab&&/evening brief is ready/.test(ab.textContent)&&/Calm evening/.test(ab.textContent),"new brief → a banner with its first line");
 ab.click();await W(1200);ok(w.location.hash==="#/chat/9","tap → the Briefs chat");
 ok(!d.querySelector('.me[data-tid="1"]')&&/Three meetings/.test(d.querySelector("#v-chat").textContent),"the brief is a message from Yolkee, no bubble from you");
 // shortcuts (above Chat's field): the chat shows the short name; the long prompt folds under it
 w.location.hash="#/chat/main";await W(900);
 const cu=[...d.querySelectorAll("#askRow .ask-c")].find(b=>/Catch Me Up/.test(b.textContent));cu.click();await W(900);
 ok(calls.some(c=>/\/api\/tasks .*"label":"Catch Me Up"/.test(c)),"the ask is sent with its short name");
 const me=d.querySelector(".me.me-fold");ok(me&&/Catch Me Up/.test(me.querySelector(".mf-l").textContent)&&me.querySelector(".mf-p").hidden,"chat shows 'Catch Me Up', the prompt folded");
 me.querySelector(".mf-x").click();ok(!me.querySelector(".mf-p").hidden&&/what needs me today/.test(me.textContent),"tap the arrow: the full prompt opens");
 ok(w.eval('autoLabel("Look at my insurance claim from Dr. Lee on 2026-01-02 (billed $300, paid $100). Explain what I owe and why.")').length<=45,"any other long one-tap ask gets a short name too");
 {const L=w.getComputedStyle(d.querySelector("#layer")).zIndex, Dz=80;ok(+L>Dz,"menus from a long-press sit above the sidebar ("+L+" > "+Dz+")");}
 console.log(errs.length?"FAILED "+JSON.stringify(errs):"all good");process.exit(0);})();
