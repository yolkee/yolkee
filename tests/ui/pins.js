// Home pins: hold a page in the drawer (or right-click it in the Mac's sidebar) to add it to Home, up to 6; hold a
// pin on Home to take it off. Saved on the Mac (the same on every device).
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const posts=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:["inbox","calendar","health","goals","money"]},"/api/home":{greeting:"Hi",line:""}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/home",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method==="POST"){posts.push([p,JSON.parse(o.body||"{}")]);}
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{ok:true}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
const LP=async(w,el)=>{const e=new w.Event("touchstart",{bubbles:true});e.touches=[{clientX:10,clientY:10}];e.changedTouches=e.touches;el.dispatchEvent(e);await W(600);
  const e2=new w.Event("touchend",{bubbles:true});e2.touches=[];e2.changedTouches=[{clientX:10,clientY:10}];el.dispatchEvent(e2);await W(50);};
const btn=(d,re)=>[...d.querySelectorAll(".asheet button")].find(b=>re.test(b.textContent));
(async()=>{await W(2600);const d=dom.window.document,w=dom.window;
 const pins=()=>[...d.querySelectorAll("#homePins .hp-t")].map(a=>a.dataset.pin);
 ok(pins().join()==="inbox,calendar,health,goals,money","Home shows the pages you kept ("+pins().join()+")");
 w.openDrawer();await W(300);let row=[...d.querySelectorAll("#drawer .dr-list .dr-row")].find(r=>/News/.test(r.textContent));
 await LP(w,row);let b=btn(d,/Add to Home/);ok(b,"hold a page in the drawer: Add to Home");b.click();await W(300);
 ok(pins().includes("news")&&posts.some(p=>p[0]==="/api/tabs"&&p[1].order.includes("news")),"…it's on Home, saved on the Mac");
 w.openDrawer();await W(300);const drawerHas=n=>[...d.querySelectorAll("#drawer .dr-list .dr-row")].some(r=>r.querySelector("span")?.textContent.trim()===n);
 ok(!drawerHas("News")&&!drawerHas("Inbox")&&drawerHas("Travel"),"what's on Home leaves the drawer (nothing twice)");w.closeDrawer();
 w.openDrawer();await W(300);row=[...d.querySelectorAll("#drawer .dr-list .dr-row")].find(r=>/Travel/.test(r.textContent));
 await LP(w,row);ok(!btn(d,/^Add to Home$/)&&btn(d,/Instead of/),"a 7th: Home holds 6, pick one to replace");btn(d,/Instead of Finance/).click();await W(300);
 ok(pins().length===6&&pins().includes("travel")&&!pins().includes("money"),"…replaced, still 6");
 await LP(w,d.querySelector('#homePins .hp-t[data-pin="inbox"]'));b=btn(d,/Remove from Home/);ok(b,"hold a pin on Home: Remove from Home");b.click();await W(300);
 ok(!pins().includes("inbox"),"…it's gone from Home");
 w.openDrawer();await W(300);ok([...d.querySelectorAll("#drawer .dr-list .dr-row")].some(r=>r.getAttribute("href")==="#/inbox"),"…and back in the drawer");w.closeDrawer();
 ok(d.querySelector('#side .navrow[data-nav="news"]').hidden&&!d.querySelector('#side .navrow[data-nav="inbox"]').hidden,"the Mac's sidebar too: pinned pages aren't listed twice");
 await LP(w,d.querySelector('.tabs .tab[data-tab="chat"]'));ok(!d.querySelector(".asheet"),"the three tabs: nothing to pin");
 console.log(errs.length?`FAIL (${errs.length})`:"PASS");process.exit(errs.length?1:0);})();
