// Profile: every Settings button stays wired after the page re-draws (it re-draws every few seconds).
const fs=require("fs");const FILE=process.argv[2]||"yolkee/static/index.html";const {JSDOM}=require("jsdom");
const it=(i,t,st="ok",d="",listed=false)=>({id:i,title:t,detail:d,status:st,actions:st==="ok"?[]:[{action:"x",label:"Sign In",primary:true}],listed});
const MOCK={"/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"},memory:[]},"/api/identity/knowledge":{percent:40,topics:[]},"/api/profile":{phone:"",email:"",address_fields:{},addresses:{}},
 "/api/setup":{items:[it("claude","Claude","ok","Max",true),it("codex","ChatGPT","signin"),it("apple","Apple Intelligence","signin"),it("tailscale","Private link"),it("mail","Mail"),it("browser","Browser"),it("screen","Screen"),it("voice","Voice"),it("autostart","Open at login"),it("power","Keep awake")],ai_off:[]},
 "/api/ai":{providers:[{id:"openai",name:"OpenAI",configured:false},{id:"anthropic",name:"Anthropic",configured:true,model:"claude"}]},"/api/devices":{here:true,mac:"MacBook",devices:[{id:1,name:"iPhone · Safari",last_seen:1,current:false}]},"/api/perms":{files:true},"/api/voice/settings":{voices:[]},"/api/update":{configured:false}};
const dom=new JSDOM(fs.readFileSync(FILE,"utf8"),{runScripts:"dangerously",pretendToBeVisual:true,url:"http://localhost/",beforeParse(w){w.EventSource=function(){};w.matchMedia=()=>({matches:false,addListener(){},addEventListener(){}});
 w.fetch=async u=>{const p=new URL(u,"http://localhost/").pathname;if(p in MOCK)return {ok:true,status:200,json:async()=>MOCK[p]};return new Promise(()=>{});};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{await W(1500);const w=dom.window,d=w.document;w.eval("S.online=true;S.st=S.st||{};S.st.ais=['claude'];S.st.ai_choice={cloud:'claude',local:'',found:[{id:'claude',name:'Claude',fact:'Your plan',where:'cloud'},{id:'api:anthropic',name:'Anthropic',fact:'Pay per use',where:'cloud'}]}");w.location.hash="#/yolkee";await W(200);await w.eval("loadYolkee()");await W(1500);
 const top=()=>[...d.querySelectorAll(".sheet")].pop(), closeAll=async()=>{while(d.querySelector(".sheet")){d.querySelector(".scrim")?.click();await W(80);}};
 for(let round=1;round<=3;round++){
   if(round>1){w.eval("renderSettings()");await W(200);}
   const ids=["cloudAi","localAi","macRow","addDevice","allowAll","devRow","rtAllRow","siriRow"];const res=[];
   for(const id of ids){const els=d.querySelectorAll("#"+id);res.push(id+(els.length!==1?"(x"+els.length+")":"")+":"+(els.length?(els[0].onclick?"wired":"DEAD"):"missing"));}
   const sw=[...d.querySelectorAll("[data-sw]")];res.push("switches:"+sw.filter(x=>x.onchange).length+"/"+sw.length);
   d.querySelector("#cloudAi").click();await W(300);res.push("Cloud AI opens:"+(top()?.querySelector(".sheet-nav b")?.textContent||"NOTHING"));await closeAll();
   console.log("render",round,res.join(" "));if(res.some(r=>/DEAD|missing|NOTHING/.test(r)))console.log("Error: a button stopped working on render",round);}
 // Siri and Text Me are ways to reach Yolkee, not routines; the morning letter's row lives in Routines now
 const rp=d.querySelector('[data-pf="routines"]'),reach=rp?.querySelector(".rt-reach")?.nextElementSibling;
 console.log(reach&&/Siri/.test(reach.textContent)&&/Text Me/.test(reach.textContent)&&/Reach Yolkee/.test(rp.textContent)&&!/Every Day/.test(rp.textContent)
   ?"ok   Siri and Text Me under Reach Yolkee":"Error: Siri and Text Me should be under Reach Yolkee");
 d.querySelector("#rtAllRow").click();await W(200);console.log(w.location.hash==="#/tasks"?"ok   Routines row opens Routines":"Error: Routines row");
 process.exit(0);})();
