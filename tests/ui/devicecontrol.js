// See and control your computers from any of your devices. On a Mac window (mouse and keyboard): Take Control asks
// the iPhone that has Face ID, then clicks, drags, scrolls and keys (⌘ too) land where they should; ⌃⌘Q isn't sent.
// Devices: a Mac that allowed it says "Screen and control · Online" and Show Screen opens it, with End.
// On the iPhone: another device's ask is one Allow (Face ID) or Not Now.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");
const W=ms=>new Promise(r=>setTimeout(r,ms));const errs=[];const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
const MAC_UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 14_3) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Safari/605.1.15";
const PHONE_UA="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)";
const NODE={id:"studio-mac",name:"Studio Mac",online:true,os:"Darwin 23.3.0",host:"studio",can:["info","screen"],shares:[]};
const it=(i,t,st="ok")=>({id:i,title:t,detail:"",status:st,actions:[],listed:true});

function page(ua,st){   // st: what the pretend Mac answers, changed by the test as it goes
  const posts=[];const vc=new VirtualConsole();
  vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));console.log("Error: "+m.slice(0,150));});
  const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
    beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{get:()=>ua});
      w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
      w.URL.createObjectURL=()=>"blob:x";w.URL.revokeObjectURL=()=>{};w.EventSource=class{close(){}addEventListener(){}};
      w.fetch=async(u,o)=>{const p=new URL(String(u),"http://127.0.0.1:8787").pathname;let body={ok:true},status=200;
        if(o&&o.method&&o.method!=="GET"){const b=JSON.parse(o.body||"{}");posts.push([p,b]);
          if(p.endsWith("/control/start")){if(st.ask&&!b.ask){status=202;body={waiting:true,ask:"a1"};}
            else if(b.ask){st.polls=(st.polls||0)+1;if(st.polls<2){status=202;body={waiting:true,ask:"a1"};}else{st.on=true;body={ok:true,left:600};}}
            else{st.on=true;body={ok:true,left:600};}}
          else if(p.endsWith("/control/input"))body={ok:true,left:599};
          else if(p.endsWith("/control/end"))st.on=false;}
        else if(p==="/api/screen"||/\/api\/nodes\/[^/]+\/screen$/.test(p))return {ok:true,status:200,headers:{get:()=>"image/jpeg"},blob:async()=>new w.Blob(["x"])};
        else if(p==="/api/ping")body={ok:true,authed:true};
        else if(p==="/api/state")body={ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]};
        else if(p==="/api/control")body={active:!!st.on,busy:false,left:st.on?600:0};
        else if(p==="/api/control/asks")body={asks:st.asks||[]};
        else if(p==="/api/setup")body={items:[it("claude","Claude"),it("tailscale","Private link"),it("mail","Mail"),it("browser","Browser"),it("screen","Screen"),it("voice","Voice"),it("autostart","Open at login"),it("power","Keep awake")],ai_off:[]};
        else if(p==="/api/devices")body={here:false,mac:"MacBook Pro",devices:[{id:"1",name:"MacBook Air · window",last_seen:1,current:true}]};
        else if(p==="/api/nodes")body={nodes:[NODE,{...NODE,id:"old-mac",name:"Old Mac",online:false}]};
        else if(p==="/api/mac/status")body={name:"MacBook Pro",power:{}};
        else if(p==="/api/ai")body={providers:[]};
        else if(p==="/api/chats")body={chats:[]};
        else if(p==="/api/tabs")body={order:[]};
        else if(p==="/api/identity")body={fields:{name:"Yolkee",persona:"calm",color:"yellow"},memory:[]};
        return {ok:status<300,status,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(body))};};}});
  return {dom,w:dom.window,d:dom.window.document,posts};
}
const inputs=posts=>posts.filter(p=>/\/control\/input$/.test(p[0])).flatMap(p=>p[1].events);

(async()=>{
 // ---------------------------------------------------------------- a Mac window: Take Control, then mouse and keyboard
 {const st={ask:true};const {w,d,posts}=page(MAC_UA,st);await W(2500);
  w.location.hash="#/mac";await W(100);w.eval("S.macSeg='screen'");w.eval("loadMac()");await W(600);
  const go=d.querySelector("#ctlGo");ok(go&&!d.querySelector("#macRot")&&!d.querySelector("#macZoom"),"a desktop window: one Take Control, no Rotate or Zoom");
  go.click();await W(400);
  const wait=[...d.querySelectorAll(".sheet")].pop();ok(wait&&/Allow on Your iPhone/.test(wait.textContent),"no Face ID here: it waits for Allow on the iPhone");
  await W(4600);
  ok(posts.filter(p=>p[0]==="/api/control/start"&&p[1].ask==="a1").length>=2&&st.on,"…and starts once the iPhone allowed it");
  ok(!d.querySelector(".sheet .ctl-wait"),"the waiting sheet goes");
  await W(700);
  const wrap=d.querySelector("#macWrap"),img=d.querySelector("#macScr");
  ok(d.querySelector("#macBox").classList.contains("ctl-desk")&&wrap.tabIndex===0,"the screen fits the window and takes the keyboard");
  ok(d.querySelector("#ctlEnd")&&!d.querySelector("#ctlType"),"End, and no typing box (the keyboard types straight on the Mac)");
  img.getBoundingClientRect=()=>({left:100,top:50,width:800,height:500,right:900,bottom:550});
  const M=(t,x,y,o={})=>wrap.dispatchEvent(new w.MouseEvent(t,{bubbles:true,cancelable:true,clientX:x,clientY:y,button:0,...o}));
  posts.length=0;
  M("mousedown",500,300);M("mouseup",500,300,{detail:1});await W(250);
  let ev=inputs(posts);ok(ev.length===1&&ev[0].type==="click"&&ev[0].x===0.5&&ev[0].y===0.5,"a click lands on the same spot of the Mac's screen");
  posts.length=0;M("mousedown",500,300);M("mouseup",500,300,{detail:2});await W(250);
  ok(inputs(posts)[0]?.type==="double","a double-click is a double-click");
  posts.length=0;M("mousedown",180,90);M("mousemove",400,200);M("mouseup",900,550,{detail:1});await W(250);
  ev=inputs(posts).filter(e=>e.type!=="move");ok(ev.length===1&&ev[0].type==="drag"&&ev[0].x0===0.1&&ev[0].y0===0.08&&ev[0].x===1&&ev[0].y===1,"a drag goes from where it started to where it ended");
  posts.length=0;wrap.dispatchEvent(new w.MouseEvent("contextmenu",{bubbles:true,cancelable:true,clientX:100,clientY:50}));await W(250);
  ok(inputs(posts)[0]?.type==="right"&&inputs(posts)[0].x===0,"right-click is a right-click");
  posts.length=0;wrap.dispatchEvent(new w.WheelEvent("wheel",{bubbles:true,cancelable:true,clientX:500,clientY:300,deltaY:120,deltaX:0}));
  wrap.dispatchEvent(new w.WheelEvent("wheel",{bubbles:true,cancelable:true,clientX:500,clientY:300,deltaY:30,deltaX:0}));await W(300);
  ev=inputs(posts);ok(ev.length===1&&ev[0].type==="scroll"&&ev[0].dy===-150&&ev[0].x===0.5,"wheel turns become one scroll, the same way round as fingers on the phone");
  posts.length=0;M("mousemove",300,175);await W(400);
  ev=inputs(posts);ok(ev.length===1&&ev[0].type==="move"&&ev[0].x===0.25,"the pointer moves too (menus and tooltips)");
  const K=(key,code,o={})=>wrap.dispatchEvent(new w.KeyboardEvent("keydown",{bubbles:true,cancelable:true,key,code,...o}));
  posts.length=0;K("h","KeyH");K("i","KeyI");K("!","Digit1",{shiftKey:true});await W(300);
  ev=inputs(posts);ok(ev.map(e=>e.type==="text"?e.text:"?").join("")==="hi!","typing on the keyboard types on the Mac");
  posts.length=0;K("c","KeyC",{metaKey:true});K("Enter","Enter");K("ArrowLeft","ArrowLeft",{shiftKey:true});K("/","Slash",{metaKey:true});await W(300);
  ev=inputs(posts);ok(JSON.stringify(ev.map(e=>[e.key,e.mods]))===JSON.stringify([["c",["cmd"]],["return",[]],["left",["shift"]],["/",["cmd"]]]),"⌘C, return, ⇧← and ⌘/ go as keys");
  posts.length=0;K("q","KeyQ",{metaKey:true,ctrlKey:true});K("Shift","ShiftLeft",{shiftKey:true});await W(300);
  ok(inputs(posts).length===0,"⌃⌘Q (it would lock that Mac) and a lone Shift aren't sent");
  posts.length=0;[...d.querySelectorAll("#ctlBar [data-ck]")].find(b=>b.textContent==="⌘Tab").click();await W(250);
  ok(inputs(posts)[0]?.key==="tab"&&inputs(posts)[0].mods[0]==="cmd","the browser's own shortcuts (⌘Tab) are buttons");
  d.querySelector("#ctlEnd").click();await W(300);
  ok(posts.some(p=>p[0]==="/api/control/end")&&!st.on,"End stops it");
  posts.length=0;M("mousedown",500,300);M("mouseup",500,300,{detail:1});await W(250);
  ok(inputs(posts).length===0,"after End, nothing reaches the Mac");
  w.location.hash="#/chats";await W(400);}

 // ---------------------------------------------------------------- Devices: another Mac that allowed it, one tap to see it
 {const st={};const {w,d,posts}=page(MAC_UA,st);await W(2500);
  w.location.hash="#/yolkee";await W(200);await w.eval("loadYolkee()");await W(1500);w.eval("renderSettings()");await W(300);
  const row=d.querySelector('[data-node="studio-mac"]'),off=d.querySelector('[data-node="old-mac"]');
  ok(row&&/Studio Mac/.test(row.textContent)&&/Screen and control · Online/.test(row.textContent),"a Mac that allowed it says what's possible: Screen and control · Online");
  ok(row.querySelector("[data-nshow]")?.textContent==="Show Screen","…with Show Screen right on the row");
  ok(off&&/Screen and control · Offline/.test(off.textContent)&&!off.querySelector("[data-nshow]"),"an offline one: no Show Screen");
  const mr=d.querySelector("#macRow");ok(mr&&/Main Mac · Screen and control/.test(mr.textContent)&&mr.querySelector("#macShow"),"the main Mac, from another device: Screen and control, Show Screen");
  ok([row,off,mr].every(r=>r.querySelector("small").textContent.replace(/·/g,"").trim().split(/\s+/).length<=9),"no computer's fact over nine words");
  row.querySelector("[data-nshow]").click();await W(800);
  ok(posts.some(p=>p[0]==="/api/nodes/studio-mac/control/start"),"Show Screen is the start: it asks that Mac (Face ID first)");
  const full=d.querySelector(".ctl-full");ok(full&&/Studio Mac/.test(full.textContent)&&full.querySelector("#ncEnd"),"its screen fills the window, with End");
  const img=full.querySelector("#ncScr"),wrap=full.querySelector("#ncWrap");img.getBoundingClientRect=()=>({left:0,top:0,width:1000,height:600});
  posts.length=0;wrap.dispatchEvent(new w.MouseEvent("mousedown",{bubbles:true,clientX:250,clientY:150,button:0}));
  wrap.dispatchEvent(new w.MouseEvent("mouseup",{bubbles:true,clientX:250,clientY:150,button:0,detail:1}));
  wrap.dispatchEvent(new w.KeyboardEvent("keydown",{bubbles:true,cancelable:true,key:"v",code:"KeyV",metaKey:true}));await W(300);
  const ni=posts.filter(p=>p[0]==="/api/nodes/studio-mac/control/input").flatMap(p=>p[1].events);
  ok(ni[0]?.type==="click"&&ni[0].x===0.25&&ni[0].y===0.25&&ni.some(e=>e.key==="v"&&e.mods[0]==="cmd"),"clicks and ⌘V go to that Mac, not this one");
  ok(!posts.some(p=>p[0]==="/api/control/input"),"…and never to the main Mac");
  full.querySelector("#ncEnd").click();await W(300);
  ok(posts.some(p=>p[0]==="/api/nodes/studio-mac/control/end")&&!d.querySelector(".ctl-full"),"End stops it and closes the screen");
  row.click();await W(200);const acts=[...d.querySelectorAll(".asheet button")].map(b=>b.textContent.trim());
  ok(acts[0]==="Show Screen"&&acts.includes("Remove"),"tap the row: Show Screen first, Remove too");
  d.querySelectorAll(".asheet .cancel").forEach(b=>b.click());await W(100);}

 // ---------------------------------------------------------------- the iPhone: another device asks; Allow is Face ID
 {const st={asks:[{id:"a1",device:"Your MacBook Air",name:"MacBook Pro"}]};const {w,d,posts}=page(PHONE_UA,st);await W(2500);
  await w.eval("ctlAskCheck()");await W(200);
  const sh=d.querySelector(".asheet");ok(sh&&/Your MacBook Air wants to control MacBook Pro/.test(sh.textContent),"the iPhone asks: who wants to control which Mac");
  [...sh.querySelectorAll("button")].find(b=>b.textContent==="Allow").click();await W(300);
  ok(posts.some(p=>p[0]==="/api/control/allow"&&p[1].ask==="a1"&&p[1].yes!==false),"Allow answers (with Face ID)");
  await w.eval("ctlAskCheck()");await W(200);ok(!d.querySelector(".asheet"),"the same ask isn't shown twice");
  st.asks=[{id:"a2",device:"Your PC",name:"MacBook Pro"}];await w.eval("ctlAskCheck()");await W(200);
  d.querySelector(".asheet .cancel").click();await W(200);
  ok(posts.some(p=>p[0]==="/api/control/allow"&&p[1].ask==="a2"&&p[1].yes===false),"Not Now turns it down");}

 console.log(errs.length?`FAIL (${errs.length})`:"PASS");process.exit(errs.length?1:0);})();
