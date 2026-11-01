// Skills (a switch each), computers that share files (what each shares, Share a Computer with Face ID), and MCP servers On This Mac.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[]},"/api/tabs":{order:[]},
 "/api/approvals":{approvals:[]},"/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}},
 "/api/skills":{folder:"~/Yolkee/skills",skills:[{name:"weekly-review",title:"Weekly review",about:"A calm review",source:"bundled",on:true},{name:"my-way",title:"My way",about:"x",source:"yours",on:false}]},
 "/api/nodes":{nodes:[{id:"office-pc",name:"Office PC",online:true,os:"Linux 6.8",host:"box",can:["info","fs.list","fs.read"],shares:["/home/sam/Documents"]}]},
 "/api/nodes/invite":{code:"AbC123xyz",minutes:10},
 "/api/activity":{items:[],trust:[],always:"Sending and paying always ask",watching:[{id:"w1",label:"Sony headphones",kind:"below",value:"99.0"}]},
 "/api/connectors":{apps:[{id:"github",name:"GitHub",auth:"token",connected:true,color:"#000"},{id:"local-notes",name:"notes",auth:"local",connected:true,color:"#636366"},{id:"notion",name:"Notion",auth:"oauth",connected:false}]}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/yolkee",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{if(o&&o.body!==undefined)(w.__p=w.__p||[]).push([String(u),o.body,o.method]);if(o&&o.method)(w.__m=w.__m||[]).push([o.method,String(u)]);const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;const top=()=>[...d.querySelectorAll(".sheet")].pop();
 const words=el=>el.textContent.replace(/\s+/g," ").trim();
 w.eval("skillsSheet()");await W(400);
 ok(/Skills/.test(top().querySelector(".sheet-nav").textContent),"Skills opens");
 const rows=[...top().querySelectorAll(".row")];ok(rows.length===2&&/Weekly review/.test(rows[0].textContent)&&/Built In/.test(rows[0].textContent)&&/Yours/.test(rows[1].textContent),"a row per skill: its name and where it came from");
 ok(rows.every(r=>words(r).split(" ").length<=9),"no row over nine words");
 const sw=top().querySelector('[data-skon="my-way"]');sw.checked=true;sw.dispatchEvent(new w.Event("change"));await W(200);
 const sp=(w.__p||[]).find(p=>p[0]==="/api/skills");ok(sp&&JSON.parse(sp[1]).name==="my-way"&&JSON.parse(sp[1]).on===true,"the switch turns a skill on");
 top().querySelector(".navbtn.l").click();await W(200);
 const nf=w.eval("nodeFact")(JSON.parse(JSON.stringify(R["/api/nodes"].nodes[0])));ok(nf==="Shares Documents · Online","a computer in a few words: what it shares, online");
 ok(w.eval("nodeFact")({can:["run","fs.read"],shares:[],online:false})==="Files and commands · Offline","…or that it runs commands, offline");
 w.eval("nodeInviteSheet()");await W(300);top().querySelector("#ndName").value="Lab box";top().querySelector(".navbtn.r").click();await W(500);
 const ip=(w.__p||[]).find(p=>p[0]==="/api/nodes/invite");ok(ip&&JSON.parse(ip[1]).name==="Lab box","Share a Computer asks the Mac for a join code");
 ok(/AbC123xyz/.test(top().textContent)&&/python -m yolkee\.node join http:\/\/127\.0\.0\.1:8787 AbC123xyz/.test(top().textContent),"the code and the one command to run there");
 d.querySelectorAll("#layer .navbtn.l").forEach(b=>b.click());await W(200);
 w.eval("connectionsSheet()");await W(500);
 const hs=[...top().querySelectorAll(".section h3")].map(h=>h.textContent);ok(hs.includes("On This Mac")&&hs.includes("Connected"),"servers on this Mac have their own section");
 const here=[...top().querySelectorAll(".section")].find(s=>/On This Mac/.test(s.textContent));ok(here&&here.querySelector('[data-conn="local-notes"]')&&!here.querySelector('[data-conn="github"]'),"…holding only them");
 here.querySelector('[data-conn="local-notes"]').click();await W(200);const acts=[...d.querySelectorAll(".asheet button")].map(b=>b.textContent.trim());
 ok(acts.includes("Refresh")&&!acts.includes("Disconnect"),"a server on this Mac: Refresh, no Disconnect (it's in mcp.json)");
 d.querySelectorAll("#layer .navbtn.l").forEach(b=>b.click());d.querySelectorAll(".asheet .cancel").forEach(b=>b.click());await W(200);
 w.eval("activitySheet()");await W(400);
 const wr=[...top().querySelectorAll(".row")].find(r=>/Sony headphones/.test(r.textContent));ok(wr&&/Under \$99/.test(wr.textContent),"Activity shows what's being watched, in a few words");
 wr.querySelector("[data-wstop]").click();await W(300);ok((w.__m||[]).some(m=>m[0]==="DELETE"&&m[1]==="/api/watches/w1"),"Stop ends the watch");
 console.log(errs.length?`FAIL (${errs.length})`:"PASS");process.exit(errs.length?1:0);})();
