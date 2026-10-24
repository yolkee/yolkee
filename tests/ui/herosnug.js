// Each tab opens with a big plain title, like Apple's apps: the text colour on the page's own background, no gradient,
// no emoji, no card. The small title in the bar shows only once the big one has slid under it. On an iPhone there's no
// big title at all: the tab bar already says where you are, and the page gets the room.
const {JSDOM,VirtualConsole}=require("jsdom");const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
const css=(html.match(/<style[^>]*>[\s\S]*?<\/style>/g)||[]).join("");
const big=(css.match(/\.view>\.large\{[^}]*\}/)||[""])[0];
ok(/color:var\(--label\)/.test(big)&&/font:700 (34px|var\(--t-large\))/.test(big),"a big 34px title in the normal text colour");
ok(!/background|box-shadow|border-radius/.test(big),"no colour, card or shadow behind it");
ok(!/\.view>\.large::(after|before)/.test(css),"no emoji or pictures beside it");
ok(/\.large>\.pg-note\{[^}]*color:var\(--label2\)/.test(css),"the line under the title is quiet grey");
const vc=new VirtualConsole();
const dom=new JSDOM(html,{url:"http://127.0.0.1:8787/#/inbox",runScripts:"dangerously",pretendToBeVisual:true,virtualConsole:vc,
 beforeParse(w){w.matchMedia=()=>({matches:false,addEventListener(){},addListener(){}});w.scrollTo=()=>{};w.fetch=async u=>{const p=String(u).split("?")[0],b=p==="/api/ping"?{ok:true,authed:true}:p==="/api/state"?{ais:["claude"],agent:{name:"Yolkee"},start_done:true,onboarded:true,waiting:[]}:{};return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>b};};w.EventSource=class{close(){}addEventListener(){}};}});
setTimeout(()=>{const w=dom.window,d=w.document,v=d.createElement("div");v.className="large";v.textContent="Inbox";
  const view=d.querySelector("#v-inbox");view.prepend(v);   // a tab with a big title (Home and Profile have none)
  let top=60;Object.defineProperty(v,"offsetTop",{get:()=>top});Object.defineProperty(v,"offsetHeight",{value:41});Object.defineProperty(d.querySelector("#nav"),"offsetHeight",{value:56});
  ok(!view.hidden,"Inbox is the open tab");Object.defineProperty(w,"scrollY",{value:0,writable:true});w.heroTop();
  ok(d.body.classList.contains("hero")&&d.body.classList.contains("hero-top"),"at the top the big title speaks for the page");
  w.scrollY=60;w.heroTop();ok(!d.body.classList.contains("hero-top"),"scrolled past it, the small title shows in the bar");
  // iPhone: no big titles (the tab bar says where you are): the page's own things start under the status bar; a line
  // or a quiz under a title stays; a bar with no buttons is only the status bar, so nothing scrolls under the clock
  const phone=(css.match(/@media \(max-width:899px\)\{[\s\S]*?body\.hero-top \.nav\{background:transparent\}/)||[""])[0];
  ok(/\.view>\.large\{--ti:20px;font-size:0!important;line-height:0;margin:0;padding:0 20px;min-height:0\}/.test(phone),"iPhone: no big title text, and no room kept for it");
  ok(/\.lg-quiz\{[^}]*font:400 var\(--t-subhead\)/.test(css)&&/\.large>\.pg-note\{[^}]*font:400 var\(--t-subhead\)/.test(css),"…what sits under a title keeps its own size, so it still shows");
  ok(/body\.nav-bare \.nav\{min-height:0;padding:env\(safe-area-inset-top\) 0 0/.test(phone)&&/body\.nav-bare \.nav>\*\{display:none\}/.test(phone),"…a bar with no buttons shrinks to the status bar");
  ok(d.body.classList.contains("nav-bare")&&/px$/.test(d.documentElement.style.getPropertyValue("--nav-h")),"Inbox has no buttons up top: a bare bar, its height measured");
  ok(/^\.view>\.large\{display:block;[^}]*font:700 var\(--t-large\)/m.test(css),"on a Mac the big title stays (no tab bar there)");
  console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);},1500);
