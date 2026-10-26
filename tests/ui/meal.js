// Log a Meal: after the photo you are in a chat with Yolkee (not left on Home).
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message,(e&&e.stack||"").split("\n").slice(1,3).join(" | "));});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(m.slice(0,150));});
const R={"/api/ping":{ok:true,authed:true},"/api/state":{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]},"/api/chats":{chats:[{id:5,title:"Dinner plans",updated_at:Date.now()/1000-600,last_prompt:"Book a table",pending:0,active:0}]},"/api/tabs":{order:[]},"/api/health/meals":{meal:{id:"m1"},task:3,chat:12},"/api/meals/photos":{ok:true,on:true},"/api/chats/12/note":{id:9},"/api/chats/12":{chat:{id:12,title:"Log lunch"},messages:[{id:3,prompt:"Log my lunch…",label:"Log lunch",status:"running",steps:[],approvals:[],files:[],attachments:[],created_at:Date.now()/1000}]},"/api/identity":{fields:{name:"Yolkee",persona:"calm",color:"yellow"}}};
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/main",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){Object.defineProperty(w.navigator,"userAgent",{value:"Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"});
  w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
  w.fetch=async(u,o)=>{if(o&&o.body!==undefined)(w.__p=w.__p||[]).push([String(u),typeof o.body==="string"?o.body:""]);const p=String(u).split("?")[0];return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>JSON.parse(JSON.stringify(R[p]||{}))};};
  w.EventSource=class{close(){}addEventListener(){}};
  w.URL.createObjectURL=()=>"blob:x";w.navigator.canShare=()=>true;w.navigator.share=async()=>{w.__shared=(w.__shared||0)+1;};w.createImageBitmap=async()=>{throw new Error("no")};
  w.HTMLInputElement.prototype.click=function(){if(this.type!=="file")return;Object.defineProperty(this,"files",{value:[new w.File(["x"],"p.jpg",{type:"image/jpeg"})]});setTimeout(()=>this.onchange&&this.onchange(),10);};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
(async()=>{await W(2500);const d=dom.window.document,w=dom.window;
 const t=[...d.querySelectorAll("#askRow .ask-c")].find(b=>/Log a Meal/.test(b.textContent));ok(!!t,"Log a Meal above Chat's field");t.click();await W(150);
 ok(!d.querySelector(".asheet")&&!d.querySelector(".sheet"),"Log a Meal: straight to the camera, no menu");await W(150);
 ok(!d.querySelector("#helloH")||d.querySelector(".me"),"right after the photo: the chat, not Home");
 await W(1200);ok(w.location.hash==="#/chat/12","in that meal's chat");
 ok(/Log lunch/.test(d.querySelector("#v-chat").textContent),"your ask shows as 'Log lunch'");
 ok(!d.querySelector(".toast")||!/Keep the photo/.test(d.querySelector(".toast").textContent),"no pop-up asking to keep the photo");
 const sv=d.querySelector('[data-psave="3"]');ok(sv&&/Save/.test(sv.textContent),"a Save button right under your photo");
 sv.click();await W(700);ok(w.__shared===1&&/Saved/.test(d.querySelector('[data-psave="3"]').textContent),"tap Save: the iPhone's Save Image, then it says Saved");
 ok(/every meal photo in your Photos/.test(d.querySelector("#v-chat").textContent)&&[...d.querySelectorAll(".choice")].some(b=>/Yes, every time/.test(b.textContent)),"Yolkee asks in the chat: keep every photo in Photos?");
 ok((w.__p||[]).some(p=>p[0]==="/api/chats/12/note"&&/photo_ask/.test(p[1])),"the question is kept in the chat");
 [...d.querySelectorAll(".choice")].find(b=>/Yes, every time/.test(b.textContent)).click();await W(500);
 ok((w.__p||[]).some(p=>p[0]==="/api/meals/photos"&&/true/.test(p[1]))&&/iCloud Photos puts it on your iPhone/.test(d.querySelector("#v-chat").textContent),"yes: the Mac asks permission once, Yolkee confirms in the chat");
 ok(!(w.__p||[]).some(p=>p[0]==="/api/tasks"&&/Yes, every time/.test(p[1])),"answered right here (not sent to the AI)");
 console.log(errs.length?"FAILED "+JSON.stringify(errs):"all good");process.exit(0);})();
