const fs=require("fs");const {JSDOM}=require("jsdom");const HERE=process.argv[2]==="mac";
const it=(i,t,st="ok",d="",listed=false)=>({id:i,title:t,detail:d,status:st,actions:[],listed});
const MOCK={"/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"},memory:[]},"/api/identity/knowledge":{percent:40,topics:[{key:"food",label:"Food",known:true}]},"/api/profile":{phone:"+16175551234",email:"a@b.c",address_fields:{},addresses:{}},
 "/api/setup":{items:[it("claude","Claude","ok","Max",true),it("codex","ChatGPT"),it("apple","Apple"),it("tailscale","Private link"),it("mail","Mail"),it("browser","Browser"),it("screen","Screen"),it("voice","Voice"),it("autostart","Open at login"),it("power","Keep awake")],ai_off:[]},
 "/api/ai":{providers:[]},"/api/devices":{here:HERE,mac:"MacBook",devices:[{id:1,name:"iPhone · Safari",last_seen:1,current:!HERE},{id:2,name:"iPad · Safari",last_seen:1,current:false}]},"/api/perms":{files:true,mail:true},"/api/voice/settings":{voices:[]}};
const dom=new JSDOM(fs.readFileSync("yolkee/static/index.html","utf8"),{runScripts:"dangerously",pretendToBeVisual:true,url:"http://localhost/",beforeParse(w){w.EventSource=function(){};w.matchMedia=()=>({matches:false,addListener(){},addEventListener(){}});
 w.fetch=async u=>{const p=new URL(u,"http://localhost/").pathname;if(p in MOCK)return {ok:true,status:200,json:async()=>MOCK[p]};return new Promise(()=>{});};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{await W(1500);const w=dom.window,d=w.document;w.eval("S.online=true;S.st=S.st||{};S.st.ais=['claude']");w.location.hash="#/yolkee";await W(200);await w.eval("loadYolkee()");await W(1500);
 w.eval("renderSettings()");await W(200);w.eval("renderSettings()");await W(200);
 const v=d.querySelector("#v-yolkee"), top=()=>[...d.querySelectorAll(".sheet")].pop(), close=async()=>{while(d.querySelector(".sheet")){d.querySelector(".scrim")?.click();await W(80);}};
 const rows=sh=>[...sh.querySelectorAll(".row b,.rm-go")].map(b=>b.textContent.trim()).join(", ");
 console.log("buttons:",[...v.querySelectorAll(".pf-row .by-act span")].map(x=>x.textContent).join(","));
 console.log("page headers:",[...v.querySelectorAll(".ed-h h3,.section>h3")].filter(h=>!h.closest("#pfStore")&&!h.closest("#setBox")).map(h=>h.textContent).join(" | "));
 console.log("device rows:",[...v.querySelectorAll("#pf-devices .row b")].map(b=>b.textContent).join(", "));
 d.querySelector("#macRow").click();await W(250);console.log("Mac page:",top().querySelector(".sheet-nav b").textContent,"→",rows(top()));await close();
 const cur=[...v.querySelectorAll("[data-devg]")];for(const b of cur){b.click();await W(250);console.log(b.querySelector("b").textContent,"page →",rows(top()));await close();}
 d.querySelector("#knowOpen").click();await W(300);console.log("avatar sheet →",rows(top()).slice(0,140));await close();
 console.log("panels home after closing:",["pf-macset","pf-thisdev","pf-assistant"].map(id=>id+":"+(d.getElementById(id)?.parentNode?.id||"-")).join(" "));
 w.eval("renderSettings()");await W(200);d.querySelector("#macRow").click();await W(250);console.log("after re-draw, Mac page rows:",top().querySelectorAll(".pf-slot .row").length);
 process.exit(0);})();
