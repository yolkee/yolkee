// Start Over on This Mac: on the Mac's own page only (never from the phone); one confirmation, then Yolkee restarts into setup.
const fs=require("fs");const {JSDOM}=require("jsdom");let HERE=false;
const it=(i,t,st="ok",d="",listed=false)=>({id:i,title:t,detail:d,status:st,actions:[],listed});
const MOCK={"/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"},memory:[]},"/api/identity/knowledge":{percent:40,topics:[{key:"food",label:"Food",known:true}]},"/api/profile":{phone:"+16175551234",email:"a@b.c",address_fields:{},addresses:{}},
 "/api/setup":{items:[it("claude","Claude","ok","Max",true),it("codex","ChatGPT"),it("apple","Apple"),it("tailscale","Private link"),it("mail","Mail"),it("browser","Browser"),it("screen","Screen"),it("voice","Voice"),it("autostart","Open at login"),it("power","Keep awake")],ai_off:[]},
 "/api/ai":{providers:[]},"/api/devices":{here:HERE,mac:"MacBook",devices:[{id:1,name:"iPhone · Safari",last_seen:1,current:!HERE},{id:2,name:"iPad · Safari",last_seen:1,current:false}]},"/api/perms":{files:true,mail:true},"/api/voice/settings":{voices:[]},"/api/start/over":{ok:true},"/api/ping":{ok:true}};const posts=[];
const dom=new JSDOM(fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8"),{runScripts:"dangerously",pretendToBeVisual:true,url:"http://localhost/",beforeParse(w){w.EventSource=function(){};w.matchMedia=()=>({matches:false,addListener(){},addEventListener(){}});
 w.fetch=async(u,o)=>{const p=new URL(u,"http://localhost/").pathname;if(o?.method==="POST")posts.push(p);if(p==="/api/devices")MOCK[p].here=HERE;if(p in MOCK)return {ok:true,status:200,json:async()=>MOCK[p]};return new Promise(()=>{});};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));
const errs=[];const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(1500);const w=dom.window,d=w.document;w.eval("S.online=true;S.st=S.st||{};S.st.ais=['claude']");w.location.hash="#/yolkee";await W(200);
 const top=()=>[...d.querySelectorAll(".sheet")].pop(), close=async()=>{while(d.querySelector(".sheet")){d.querySelector(".scrim")?.click();await W(80);}};
 const open=async()=>{await w.eval("loadYolkee()");await W(1200);w.eval("renderSettings()");await W(200);d.querySelector("#macRow").click();await W(250);return top();};
 let sh=await open();ok(!sh.querySelector("#mdOver"),"from the phone: no Start Over");await close();
 HERE=true;sh=await open();const b=sh.querySelector("#mdOver");ok(b&&/Start Over on This Mac/.test(b.textContent),"on the Mac: Start Over on This Mac, at the bottom of the Mac's page");
 b.click();await W(250);const as=[...d.querySelectorAll(".as-sheet,.action-sheet,.sheet")].pop();
 ok(/chats, memory/.test(d.body.textContent)&&/Trash/.test(d.body.textContent),"it says what goes, and where the folder goes");
 ok(!posts.includes("/api/start/over"),"nothing happens before you confirm");
 const go=[...d.querySelectorAll("button")].find(x=>x.textContent.trim()==="Start Over");go.click();await W(400);
 ok(posts.includes("/api/start/over"),"confirm: it starts over");
 ok(/Starting over/.test(d.querySelector(".so-wait")?.textContent||""),"…and says it's restarting into setup");
 console.log(errs.length?`FAILED: ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
