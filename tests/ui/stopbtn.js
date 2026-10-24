// While Yolkee works on this chat, the field's one button is Stop; typing turns it into Send; stopping keeps your draft.
process.on("unhandledRejection",()=>{});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];const now=Date.now()/1000;
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
let status="running";
const chat=()=>({id:5,title:"Dinner",messages:[{id:7,prompt:"Book a table",status,result:status==="done"?"Booked.":"",steps:[{ts:now,kind:"tool",text:"Look up places"}],approvals:[],files:[],attachments:[],created_at:now-5}]});
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/5",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{const p=String(u).split("?")[0];if(o&&o.method==="POST")(w.__p=w.__p||[]).push(p);
    const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},
      "/api/chats":{chats:[{id:5,title:"Dinner",updated_at:now,last_prompt:"Book a table",pending:0,active:1}]},"/api/chats/5":chat(),
      "/api/tasks/7/stop":{message:"Stopping…"},"/api/identity":{fields:{name:"Yolkee"}},"/api/approvals":{approvals:[]},"/api/tabs":{order:[]}};
    return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(3000);const d=dom.window.document,w=dom.window,$=s=>d.querySelector(s);
 ok(!$("#stopRun").hidden&&$("#mic").hidden&&$("#send").hidden,"working: the field's button is Stop");
 const inp=$("#input");inp.value="Make it 8 PM";inp.dispatchEvent(new w.Event("input",{bubbles:true}));await W(100);
 ok($("#stopRun").hidden&&!$("#send").hidden,"typing turns it into Send (it waits its turn)");
 inp.value="";inp.dispatchEvent(new w.Event("input",{bubbles:true}));await W(100);
 $("#stopRun").click();await W(300);ok((w.__p||[]).includes("/api/tasks/7/stop"),"Stop stops this chat's request");
 inp.value="Keep this";inp.dispatchEvent(new w.Event("input",{bubbles:true}));status="done";w.eval("loadChat()");await W(600);
 ok(inp.value==="Keep this","what you wrote stays");
 inp.value="";inp.dispatchEvent(new w.Event("input",{bubbles:true}));await W(100);
 ok($("#stopRun").hidden&&!$("#mic").hidden,"done: the mic is back");
 console.log(errs.length?`FAIL (${errs.length})`:"PASS");process.exit(errs.length?1:0);})();
