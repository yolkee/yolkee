/* ---------- what's going on ----------
   Each thing has one home. Chat is where things happen (what Yolkee is working on shows under its name, approvals
   sit in the conversation); Profile is who Yolkee is, what it knows about you, and its settings. Nothing is listed
   twice: other places point there. */
const TK={rows:[],at:0,busy:false};
const TK_WORK=new Set(["queued","running"]), TK_WAIT=new Set(["awaiting_approval","waiting"]);
async function tasksFetch(){if(TK.busy)return TK.rows;TK.busy=true;
  try{const j=await api("/api/tasks?limit=60");TK.rows=(j.tasks||[]).filter(x=>x.source!=="yolkee"||TK_WORK.has(x.status)||TK_WAIT.has(x.status));TK.at=Date.now();}
  finally{TK.busy=false;}
  needBadge();return TK.rows;}
// the badge on Chat: what's waiting for your OK (it's in the conversation, where you answer it)
function needBadge(){const n=TK.rows.filter(x=>TK_WAIT.has(x.status)).length;
  const b=$("#navChatBadge");if(b){b.hidden=!n;b.textContent=n;}}   // the iPhone's Chat tab counts unread answers (home.js)
const tkTitle=x=>x.label||String(x.prompt||"").replace(/^\((Texted from Messages|Asked by voice through Siri)\.[^)]*\)\s*/,"").split("\n")[0].slice(0,120)||"Task";
setInterval(()=>{if(S.authed&&!document.hidden)tasksFetch().then(()=>{if(inChat())paint();}).catch(()=>{});},20000);

