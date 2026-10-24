// iPhone: five tabs to start (Profile included), each with its name under the icon, the rest in a drawer you swipe in
// from the left (no menu button: the page gets the room); no hint lines.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e&&e.stack||"").split("\n").slice(1,3).join(" | "));});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[{id:5,title:"Dinner plans",updated_at:Date.now()/1000-600,last_prompt:"Book a table",pending:0,active:0}]},"/api/tabs":{order:[]},"/api/approvals":{approvals:[]},"/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/inbox",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async u=>{const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 const on=[...d.querySelectorAll(".tabs > .tab[data-tab]:not(.pt-off)")].map(t=>t.dataset.tab);
 ok(on.join(",")==="inbox,calendar,chat,health,yolkee","five tabs: Inbox Calendar Chat Health Profile: "+on.join(","));
 {const css=[...d.querySelectorAll("style")].map(s=>s.textContent).join("\n"),names=on.map(k=>{const t=d.querySelector(`.tabs .tab[data-tab="${k}"]`).cloneNode(true);t.querySelectorAll(".badge").forEach(b=>b.remove());return t.textContent.trim();});
  ok(!/\.tab\{font-size:0/.test(css)&&!/\.tab>span:not\(\.badge\):not\(#tabYolkee\)\{display:none/.test(css),"each tab shows its name, not just an icon");
  ok(names.join(",")==="Inbox,Calendar,Chat,Health,Profile","…the names: "+names.join(","));}
 ok(!d.querySelector("#tabMore"),"no More button");
 {const bc=d.body.cloneNode(true);bc.querySelectorAll("script").forEach(x=>x.remove());const m=bc.textContent.match(/.{0,60}(Above the line|on your iPhone).{0,40}/);ok(!m,"no hint lines"+(m?": "+m[0]:""));}
 w.location.hash="#/chat";await W(800);
 {const v=d.querySelector("#v-chat");
  ok(!v.querySelector(".hc")&&!d.querySelector("#compChats"),"home: no Chats line under the message box");
  const ct=()=>d.querySelector('.tabs .tab[data-tab="chat"]');
  ct().click();await W(500);ok(w.location.hash==="#/chats","on Home, the Chat tab opens all your chats");
  w.location.hash="#/inbox";await W(300);ct().click();await W(500);ok(w.location.hash==="#/chat"&&d.querySelector("#helloH"),"from another tab, it takes you Home");
  w.location.hash="#/chat";await W(400);
  ok(!/My email|My finances/.test(v.textContent),"home: no duplicates of the tabs");}
 w.location.hash="#/inbox";await W(400);
 const touch=(type,x)=>{const e=new w.Event(type,{bubbles:true}),at=[{clientX:x,clientY:300}];Object.defineProperty(e,"touches",{value:type==="touchend"?[]:at});Object.defineProperty(e,"changedTouches",{value:at});d.querySelector("#v-inbox").dispatchEvent(e);};
 ok(!d.querySelector("#drawerBtn")&&!d.querySelector("#navL button"),"no menu button: the top left is the page's");
 touch("touchstart",40);touch("touchend",220);await W(200);ok(d.querySelector("#drawer.open"),"swipe right: the drawer opens");
 const rows=[...d.querySelectorAll("#drawer .dr-list .dr-row")];ok(rows.length===w.eval("phoneRest().length")&&rows.length>=6,"drawer lists the other tabs: "+rows.map(r=>r.textContent).join(","));
 ok(!rows.filter(r=>!r.classList.contains("dr-chat")).some(r=>on.includes(r.getAttribute("href").slice(2))),"nothing doubled between bar and drawer");
 ok(rows[0]&&!/Notes/.test(rows[0].textContent),"Notes doesn't lead the drawer");
 ok(d.querySelector("#drFold")&&!d.querySelector("#drawer .dr-chat"),"drawer: your chats start folded");
 d.querySelector("#drFold").click();await W(100);
 ok([...d.querySelectorAll("#drawer .dr-chat")].some(r=>/Dinner plans/.test(r.textContent)),"tap Chats: they unfold");
 ok(!d.querySelector("#drawer .dr-panel .orb, #drawer .ring"),"the drawer is a plain list, not a circle");
 rows.find(r=>/People/.test(r.textContent)).click();await W(300);
 ok(w.location.hash==="#/friends"&&!d.querySelector("#drawer").classList.contains("open"),"tap opens the tab and closes the drawer");
 w.location.hash="#/yolkee";await W(800);
 ok(d.querySelector("#themeBtn")&&!d.querySelector("#v-yolkee .ap-card"),"Appearance: a symbol at the top right, not a card");
 const pm=d.querySelector("#pfMac");ok(pm&&pm.previousElementSibling?.id==="memTop"&&/Home/.test(pm.textContent),"Profile: Home sits between Memory and Routines");pm.click();await W(900);
 ok(w.location.hash==="#/mac"&&d.querySelector("#macBack")&&d.querySelector('#v-mac [data-mseg="screen"].on')&&d.querySelector('#v-mac [data-mseg="browser"]'),"it opens your Mac's screen, with Browser next to it and a way back");
 console.log(errs.length?"FAILED "+JSON.stringify(errs):"all good");process.exit(0);})();
