// Taps every button on every approval card in a simulated browser; prints DEAD for any that does nothing.
process.on("unhandledRejection",e=>{console.log("REJ",e&&e.message);process.exit(1);});
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2],"utf8");
const H="a".repeat(64);const now=Date.now()/1000;
const ev={title:"Team sync",start:"2099-01-02T10:00",end:"2099-01-02T11:00",location:"Room 2",calendar:"Work",id:"e1"};
const K={app_action:{app:"github",app_name:"GitHub",tool:"create_issue",action:"Create issue",rows:[["Title","Fix login"],["Repo","me/app"]],arguments:{title:"Fix login"}},send_email:{to:["a@example.org"],cc:[],subject:"Hi",body:"Hello"},send_message:{to:"Sam",number:"+15555550100",text:"On my way"},
 call:{name:"Sam",number:"+15555550100",tel:"tel:+15555550100"},files_change:{changes:[{op:"move",src:"~/Desktop/a.pdf",dst:"~/Documents/a.pdf"}],summary:"Move 1 file"},
 calendar_change:{changes:[{op:"delete",id:"e1",title:"Team sync",start:"2099-01-02T10:00"},{op:"move",id:"e2",title:"Lunch",start:"2099-01-03T12:00",new_start:"2099-01-03T13:00"}]},
 add_event:{...ev,source:"Email from Sam"},calendar_tidy:{remove:[{...ev,also:["Home"]}],move:[{...ev,to:"Home"}]},
 card:{site:"shop.example"},signin:{site:"shop.example",reason:"Sign in to see orders"},purchase:{site:"shop.example",summary:"1 × Mug",total:"$12.00",page_total:"$14.90",quoted:"$12.00"},
 private_info:{label:"Passport number",reason:"Booking a flight",site:"air.example"},private_notes:{category:"health",label:"health notes",reason:"Booking dinner: any food allergies?",ai:"claude"},shortcut:{name:"Lights Off"},takeover:{reason:"A captcha needs you"},
 money_check:{merchant:"Cafe",amount:4.5,date:"2026-10-14",account:"Card",mask:"1234",reason:"New merchant"},
 friend_pair:{name:"Sam",code:"1234"},friend_free:{name:"Sam",req:{what:"Dinner",start:"Fri",end:"Sun"}},
 friend_slots:{name:"Sam",what:"Dinner",slots:[{start:"2099-01-02T19:00"},{start:"2099-01-03T19:00"}]},
 friend_invite:{name:"Sam",invite:{title:"Dinner",start:"2099-01-02T19:00",place:"Cafe"}},friend_place:{name:"Sam",place:{name:"Cafe",address:"1 Main St",note:"Great coffee"}}};
const msgs=Object.entries(K).map(([k,p],i)=>({id:100+i,prompt:"Test "+k,status:"awaiting_approval",source:"web",backend:"claude",thread_id:5,attachments:[],created_at:now-60,updated_at:now,error_code:null,error_text:"",result:"Ready.",error_detail:"",can_continue:false,steps:[],files:[],mail_from:"",approvals:[{id:200+i,kind:k,status:"pending",hash:H,payload:p,result:null}]}));
const errs=[],posts=[];let ctx="load";
const vc=new VirtualConsole();vc.on("jsdomError",e=>{const m=e.detail?.message||e.message;if(/Not implemented|navigation/.test(m))return;errs.push(ctx+" → "+m.slice(0,150));});
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/chat/5",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};w.open=()=>null;
  w.fetch=async(u,o)=>{const p=String(u);if(o&&o.method==="POST")posts.push(p);let body={};
    if(p.startsWith("/api/ping"))body={ok:true,authed:true};else if(p.startsWith("/api/state"))body={ais:["claude"],agent:{},start_done:true,onboarded:true,waiting:[]};
    else if(p.startsWith("/api/chats/5"))body={chat:{id:5,title:"T"},messages:msgs};else if(p.startsWith("/api/chats"))body={chats:[]};
    else body={ok:true,message:"Done."};return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>body,blob:async()=>new w.Blob([])};};
  w.EventSource=class{close(){}addEventListener(){}};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{await W(2500);const d=dom.window.document,rows=[];
  for(const k of Object.keys(K)){
    const nb=()=>[...(d.querySelector(`.card[data-kind="${k}"]`)?.querySelectorAll("[data-act],[data-callgo]")||[])];
    const n=nb().length; if(!n){rows.push(`${k}: CARD MISSING`);continue;}
    const res=[];
    for(let j=0;j<n;j++){d.getElementById("layer").innerHTML="";await W(100);nb().forEach(x=>x.disabled=false);const b=nb()[j];   /* as if the card were redrawn after the last tap */if(!b)continue;const act=b.dataset.act||"call";ctx=`${k}/${act}`;
      const p0=posts.length,e0=errs.length;
      try{b.click();}catch(e){errs.push(ctx+" → "+e.message);}await W(200);
      const sb=[...d.querySelectorAll("#layer .asheet button:not(.cancel)")][0]; let via="";
      if(sb){via="sheet›";sb.click();await W(200);}
      const sh=d.querySelector("#layer .sheet");if(sh&&posts.length===p0)via+="opens sheet";
      const ed=d.querySelector(`.card[data-kind="${k}"] .ed-txt`);
      if(ed){d.querySelector(`.card[data-kind="${k}"] [data-ed="cancel"]`).click();await W(100);via+=nb().length===n?"edits inline":"CANCEL BROKE";}
      const ok=errs.length===e0&&(posts.length>p0||via.includes("opens sheet")||via==="edits inline"||/view|takeover|signin|card|pick/.test(act));
      res.push(`${act}:${ok?"ok":"DEAD"}${posts.length>p0?"("+posts[posts.length-1].split("/").pop()+")":""}${via?" "+via:""}`);}
    if(res.some(r=>r.includes("edits inline"))){await W(2000);const p0=posts.length;nb().forEach(x=>x.disabled=false);nb().find(x=>x.dataset.act==="revise").click();await W(100);
      const c=d.querySelector(`.card[data-kind="${k}"]`);c.querySelector(".ed-txt").value="My words";c.querySelector('[data-ed="send"]').click();await W(300);
      res.push("save:"+(posts.length>p0?posts[posts.length-1].split("/").pop():"DEAD"));}
    rows.push(`${k}: ${res.join(" | ")}`);}
  console.log(rows.join("\n"));console.log("\nERRORS:",errs.length);[...new Set(errs)].forEach(e=>console.log(" - "+e));process.exit(0);})();
