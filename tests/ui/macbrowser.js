// Mac → Browser (live page): open a site, tap a box and type into it, a sign-in saves the login to Accounts by itself,
// Ask shrinks the page and shows the answer underneath
const fs=require("fs");const {JSDOM}=require("jsdom");const posts=[];let st={open:false,enabled:true};let task={status:"running",steps:[{text:"Reading the page"}]};
const TABS=[{id:"1",url:"https://www.linkedin.com/feed/",title:"LinkedIn",active:true,task:0},{id:"2",url:"https://www.amazon.com/",title:"Amazon",active:false,task:12}];
const dom=new JSDOM(fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8"),{runScripts:"dangerously",pretendToBeVisual:true,url:"http://localhost/",beforeParse(w){w.EventSource=function(){};w.matchMedia=()=>({matches:false,addListener(){},addEventListener(){}});
 w.fetch=async(u,o)=>{const p=new URL(u,"http://localhost/").pathname;const J=x=>({ok:true,status:200,json:async()=>x,headers:{get:()=>null}});
   if(o&&o.method&&o.method!=="GET"){posts.push(p+" "+(o.body||""));if(p==="/api/tasks")return J({id:7,chat_id:3});if(p==="/api/sites/done")return J({ok:true,saved:true,site:"linkedin.com"});if(p==="/api/browser/tabs")return J({tabs:TABS});return J({ok:true});}
   if(p==="/api/browser/state")return J(st);if(p==="/api/tasks/7")return J(task);if(p==="/api/logins")return J({logins:[{id:"a",site:"linkedin.com",username:"me"},{id:"b",site:"starbucks.com",username:"me",used:9}]});
   if(p==="/api/browser/frame"){await new Promise(r=>setTimeout(r,300));return {ok:true,status:200,headers:{get:()=>"1"},blob:async()=>new w.Blob(["x"])};}
   if(p==="/api/setup")return J({items:[]});if(p==="/api/devices")return J({here:false,mac:"MacBook",devices:[]});
   return new Promise(()=>{});};w.URL.createObjectURL=()=>"blob:x";w.URL.revokeObjectURL=()=>{};}});
const W=ms=>new Promise(r=>setTimeout(r,ms));const errs=[];const ok=(c,m)=>{if(!c){errs.push(m);console.log("Error: "+m);}};
(async()=>{await W(2800);const w=dom.window,d=w.document;
 w.location.hash="#/mac";await W(100);w.eval("S.macSeg='browser'");await w.eval("loadMac()");await W(300);
 const v=d.querySelector("#v-mac");ok(!v.querySelector("[data-fav]")&&!/Logins|Favorites/.test(v.textContent),"start page: nothing extra (no Logins)");ok(v.querySelector("#bpScreen").hidden,"no page yet");
 {const u=v.querySelector("#bpUrl");u.value="linkedin.com";u.form.dispatchEvent(new w.Event("submit",{bubbles:true,cancelable:true}));}await W(200);ok(posts.some(p=>p.startsWith("/api/browser/open")&&p.includes("linkedin")),"open site");ok(!v.querySelector("#bpScreen").hidden,"page shows");
 st={open:true,enabled:true,url:"https://www.linkedin.com/login",login_form:true,input_focus:true,password_focus:true};await W(1400);
 st={...st,save_offer:"linkedin.com"};await W(1400);
 const so=v.querySelector(".bp-offer");ok(so&&/Save this login/.test(so.textContent),"offers to save when the form stays");
 so.querySelector('[data-sv="1"]').click();await W(200);ok(posts.some(p=>p.startsWith("/api/browser/save_login")&&p.includes('"save":true')),"Save keeps it");
 st={...st,save_offer:""};await W(1300);
 v.querySelector("#bpShot").click();await W(300);ok(v.querySelector("#bpKeys").type==="password","password field after tapping it");
 const kb=v.querySelector("#bpKeys");const ev=new w.InputEvent("beforeinput",{inputType:"insertText",data:"s",cancelable:true,bubbles:true});kb.dispatchEvent(ev);await W(200);
 ok(posts.some(p=>p.startsWith("/api/browser/keys")&&p.includes('"text":"s"')),"typing goes into the page");
 st={open:true,enabled:true,url:"https://www.linkedin.com/feed/",login_form:false,captured:true,signed_in:true,saved_login:"linkedin.com"};await W(2600);
 ok(/Saved your linkedin.com login/.test(v.textContent),"signed in → saved to Accounts, with a clear note");
 w.eval("S.here=true");st={...st,signed_in:false,saved_login:"",url:"https://accounts.google.com/v3/signin/challenge/pk",passkey:"https://accounts.google.com/v3/signin/challenge/pk"};await W(2600);
 ok(v.querySelector("#pkGo")&&/Use your passkey/.test(v.textContent),"passkey: offers Touch ID on the Mac");v.querySelector("#pkGo").click();await W(100);
 ok(posts.some(p=>p.startsWith("/api/browser/passkey")&&p.includes('"on":true')),"opens the passkey window");
 st={...st,passkey:"",passkey_window:true};await W(2600);ok(/Finish with Touch ID/.test(v.textContent),"tells you to finish in the window");
 st={...st,url:"https://myaccount.google.com/"};await W(4500);ok(posts.some(p=>p.startsWith("/api/browser/passkey")&&p.includes('"on":false')),"back to normal once signed in");
 st={...st,passkey_window:false,url:"https://www.linkedin.com/feed/"};await W(1300);
 ok(v.querySelector(".bp-row .bp-fab")&&!v.querySelector("#bpScreen .bp-fab"),"Yolkee sits after the address bar");ok(!/Click the page/.test(v.textContent),"no typing bar");
 st={...st,tabs:TABS};await W(1400);
 v.querySelector("#bpAsk").click();await W(250);const sh=[...d.querySelectorAll(".sheet")].pop();ok(sh&&/What should I do/.test(sh.textContent),"Yolkee asks what to do");
 {const ta=sh.querySelector("#toJob");ta.value="Book Friday 7pm";ta.dispatchEvent(new w.Event("input"));}ok(!sh.querySelector("#toGo").disabled,"send lights up once you type");sh.querySelector("#toGo").click();await W(500);
 const tp=posts.filter(p=>p.startsWith("/api/tasks")).pop()||"";ok(/Book Friday 7pm/.test(tp)&&/new_chat/.test(tp),"a conversation starts with the job");
 ok(posts.some(p=>p.startsWith("/api/browser/tabs")&&p.includes('"give"')&&p.includes('"task":7')),"the tab is handed to it");
 ok(w.location.hash==="#/chat/3","you land in the conversation");
 w.location.hash="#/mac";await W(100);w.eval("S.macSeg='browser'");await w.eval("loadMac()");await W(300);
 st={...st,ai_task:7,tabs:[{id:"1",url:"https://www.linkedin.com/feed/",title:"LinkedIn",active:false,task:0},{id:"2",url:"https://www.amazon.com/",title:"Amazon",active:true,task:7}]};await W(3200);
 const v2=d.querySelector("#v-mac");console.log("Mac tabs now:",[...v2.querySelectorAll(".bp-tab[data-tab-id]")].map(t=>t.textContent.trim()).join(" | "));
 ok(!v2.querySelector('.bp-tab[data-tab-id="2"]'),"Yolkee's own tab isn't in your Browser (you watch it in the chat)");
 ok(!v2.querySelector("#bpLock").hidden&&/is working on this page/.test(v2.querySelector("#bpLock").textContent),"yellow curtain while Yolkee works");
 const n0=posts.length;v2.querySelector("#bpLock").click();const kb2=v2.querySelector("#bpKeys");kb2.dispatchEvent(new w.KeyboardEvent("keydown",{key:"a",bubbles:true}));await W(300);
 ok(!posts.slice(n0).some(p=>/browser\/(tap|keys)/.test(p)),"taps and keys don't reach the page");
 v2.querySelector("#bpUnlock").click();await W(200);ok(posts.some(p=>p.startsWith("/api/browser/tabs")&&p.includes('"take"')),"Take back unlocks");
 st={...st,ai_task:0};await W(3000);ok(v2.querySelector("#bpLock").hidden,"curtain gone, page is yours");
 console.log(errs.length?"FAILED":"all good");process.exit(0);})();
