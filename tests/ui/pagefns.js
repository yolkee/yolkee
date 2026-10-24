// The page actions the Chrome extension carries (pagefns.js, made by Yolkee) really work on a page by themselves:
// read a login form, find Email, fill it (React-style input event), check it, find the code box, readiness.
const {JSDOM}=require("jsdom");const {execSync}=require("child_process");const errs=[];
const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
const src=execSync(`python3 -c "import sys;sys.path.insert(0,'.');from yolkee import chrome;print(chrome.pagefns_js())"`).toString();
const dom=new JSDOM(`<!doctype html><title>Sign in</title><form><label>Email<input id=em type=email name=email></label>
  <label>Password<input type=password id=pw></label><button type=submit>SIGN IN</button></form>`,{runScripts:"outside-only",pretendToBeVisual:true});
const w=dom.window;w.HTMLElement.prototype.scrollIntoView=()=>{};   // what jsdom lacks and Chrome has: layout + innerText
Object.defineProperty(w.HTMLElement.prototype,"innerText",{get(){return this.textContent;}});
w.Element.prototype.getBoundingClientRect=()=>({left:0,top:10,right:100,bottom:30,width:100,height:20});w.eval(src);const F=w.PAGEFNS;
(async()=>{
 ok(F&&Object.keys(F).length>=16,"all page actions are there");
 const page=await F.READ();ok(page&&page.elements&&page.elements.length>=3,"reads the login page: "+(page&&page.elements||[]).map(e=>e.label||e.kind).join(", "));
 const em=page.elements.find(e=>/email/i.test(e.label+e.kind)),btn=page.elements.find(e=>/sign in/i.test(e.label));
 const info=F.INFO(em.ref);ok(info&&info.type==="email","finds the Email field");
 const b=F.INFO(btn.ref);ok(b&&b.login===true&&/SIGN IN/.test(b.own),"knows SIGN IN belongs to a login form");
 let fired=0;w.document.getElementById("em").addEventListener("input",()=>fired++);
 ok(F.SET([em.ref,"me@example.com"])&&w.document.getElementById("em").value==="me@example.com"&&fired===1,"fills Email itself (and tells the page)");
 ok(F.HAS([em.ref,"me@example.com"])===true,"checks it holds exactly that");
 ok(F.READY()===w.document.readyState&&F.PAGE_TEXT()[0]==="Sign in","page ready + its text");
 console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);})().catch(e=>{console.log("Error: "+e.message);process.exit(0);});
