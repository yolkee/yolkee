// Settings → Devices: one Add a Device… (the same on the Mac and the phone) with three choices that each open their flow;
// computers that share files are listed with the other devices (no separate Computers row); nothing to add before the private link.
process.on("unhandledRejection",e=>{console.log("Error: "+(e?.message||e));process.exit(1);});
const fs=require("fs");const FILE=process.argv[2]||"yolkee/static/index.html";const {JSDOM,VirtualConsole}=require("jsdom");
const it=(i,t,st="ok")=>({id:i,title:t,detail:st==="ok"?"":"Off",status:st,actions:st==="ok"?[]:[{action:"x",label:"Turn On",primary:true}],listed:i==="claude"});
const W=ms=>new Promise(r=>setTimeout(r,ms));const errs=[];const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
function page({here,link}){
  const posts=[],dels=[];
  const MOCK={"/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"},memory:[]},"/api/identity/knowledge":{percent:40,topics:[]},"/api/profile":{phone:"",email:"",address_fields:{},addresses:{}},
   "/api/setup":{items:[it("claude","Claude"),it("tailscale","Private link",link?"ok":"off"),it("mail","Mail")],ai_off:[]},
   "/api/ai":{providers:[]},"/api/devices":{here,mac:"Mac Studio",devices:[{id:1,name:"iPhone · Safari",last_seen:1,current:!here}]},"/api/perms":{files:true},
   "/api/macs":{mains:[]},"/api/voice/settings":{voices:[]},"/api/update":{configured:false},
   "/api/nodes":{nodes:[{id:"office-pc",name:"Office PC",online:true,os:"Linux 6.8",can:["info","fs.list","fs.read"],shares:["/home/sam/Documents"]}]},
   "/api/nodes/invite":{code:"AbC123xyz",minutes:10},
   "/api/setup/qr":{svg:"<svg></svg>",url:"https://studio.tail1.ts.net/login?code=QrC0de",expires_in:600}};
  const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
  const dom=new JSDOM(fs.readFileSync(FILE,"utf8"),{runScripts:"dangerously",pretendToBeVisual:true,url:"http://localhost/",virtualConsole:vc,beforeParse(w){
    w.EventSource=function(){};w.matchMedia=()=>({matches:false,addListener(){},addEventListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
    w.fetch=async(u,o)=>{const p=new URL(u,"http://localhost/").pathname;if(o?.method==="POST")posts.push([p,JSON.parse(o.body||"{}")]);if(o?.method==="DELETE")dels.push(p);
      if(o?.method==="DELETE")return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>({ok:true})};
      if(p in MOCK)return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(MOCK[p]))};return new Promise(()=>{});};}});
  return {dom,posts,dels};
}
async function open(o){const P=page(o),w=P.dom.window;await W(1500);w.eval("S.online=true;S.st=S.st||{};S.st.ais=['claude']");w.location.hash="#/yolkee";await W(200);await w.eval("loadYolkee()");await W(1500);return P;}
(async()=>{
 for(const here of [true,false]){const who=here?"on the Mac":"on the phone";
  const {dom,posts,dels}=await open({here,link:true});const w=dom.window,d=w.document;
  const top=()=>[...d.querySelectorAll(".sheet")].pop(),closeAll=async()=>{while(d.querySelector(".sheet")){d.querySelector(".scrim")?.click();await W(80);}};
  const box=d.querySelector('[data-pf="devices"]');
  ok(box&&!d.querySelector("#nodeRow")&&!d.querySelector("#showQr")&&!d.querySelector("#addMac"),who+": no Computers row, no separate Add a Mac / QR rows");
  const nr=box.querySelector('[data-node="office-pc"]');ok(nr&&/Office PC/.test(nr.textContent)&&/Shares Documents · Online/.test(nr.textContent),who+": a computer that shares files sits with the devices, in a few words");
  ok(!/node/i.test(box.textContent),who+": never says node");
  const add=d.querySelectorAll("#addDevice");ok(add.length===1&&/^Add a Device…$/.test(add[0].textContent.trim()),who+": one Add a Device…");
  add[0].click();await W(200);
  ok(top()&&/Add a Device/.test(top().querySelector(".sheet-nav b").textContent),who+": it opens one sheet");
  const ch=[...top().querySelectorAll(".row b")].map(b=>b.textContent);
  ok(JSON.stringify(ch)===JSON.stringify(["iPhone or iPad","Another Mac","Share a computer's files"]),who+": three choices, in order");
  ok([...top().querySelectorAll(".row")].every(r=>r.textContent.replace(/\s+/g," ").trim().split(" ").length<=9),who+": no choice over nine words");
  top().querySelector("#adPhone").click();await W(300);
  ok(d.querySelectorAll(".sheet").length===1&&top().querySelector(".qr")&&/Camera on your iPhone/.test(top().textContent),who+": iPhone or iPad shows the QR code");
  await closeAll();d.querySelector("#addDevice").click();await W(200);top().querySelector("#adMac").click();await W(300);
  ok(/Add a Mac/.test(top().querySelector(".sheet-nav b").textContent)&&/QrC0de/.test(top().textContent),who+": Another Mac shows the sign-in code");
  await closeAll();d.querySelector("#addDevice").click();await W(200);top().querySelector("#adShare").click();await W(300);
  ok(top().querySelector("#ndName"),who+": Share a computer's files asks for a name");
  top().querySelector("#ndName").value="Lab box";top().querySelector(".navbtn.r").click();await W(400);
  ok(posts.some(([p,b])=>p==="/api/nodes/invite"&&b.name==="Lab box")&&/AbC123xyz/.test(top().textContent),"…then gives the one-time code and command");
  await closeAll();
  d.querySelector('[data-node="office-pc"]').click();await W(200);
  const rm=[...d.querySelectorAll(".asheet button")].find(b=>b.textContent.trim()==="Remove");ok(rm,who+": tapping a computer offers Remove");
  rm.click();await W(300);ok(dels.includes("/api/nodes/office-pc")&&!d.querySelector('[data-node="office-pc"]'),who+": Remove takes it off the list");
  dom.window.close();}
 {const {dom}=await open({here:true,link:false});const d=dom.window.document;
  ok(!d.querySelector("#addDevice"),"before the private link is on, nothing to add");dom.window.close();}
 console.log(errs.length?`FAIL (${errs.length}): ${errs.join(" | ")}`:"PASS");process.exit(errs.length?1:0);})();
