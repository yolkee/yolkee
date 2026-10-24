// Static check: no reference to an undefined name in the page scripts (needs: npm i acorn eslint-scope). Usage: node tests/ui/undef.js yolkee/static/index.html
const fs=require("fs"),acorn=require("acorn"),scope=require("eslint-scope");
const {JSDOM}=require("jsdom");
const html=fs.readFileSync(process.argv[2],"utf8");
const scripts=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m=>m[1]);
const code=scripts.join("\n;\n");
const ast=acorn.parse(code,{ecmaVersion:2023,sourceType:"script",locations:true,ranges:true});
const sm=scope.analyze(ast,{ecmaVersion:2022,sourceType:"script"});
const g=sm.globalScope;
const declared=new Set([...g.variables.map(v=>v.name)]);
const w=new JSDOM("").window;const known=new Set(Object.getOwnPropertyNames(w).concat(Object.getOwnPropertyNames(globalThis)));
["webkitSpeechRecognition","SpeechRecognition","SpeechSynthesisUtterance","speechSynthesis","PublicKeyCredential","ResizeObserver","MediaRecorder","Notification","visualViewport","IntersectionObserver","structuredClone","AbortController","ClipboardItem","PaymentRequest","ApplePaySession","caches","indexedDB","requestIdleCallback","queueMicrotask","CSS","Intl","WeakRef","matchMedia","addEventListener","requestAnimationFrame","cancelAnimationFrame","createImageBitmap","EventSource","MediaStream"].forEach(x=>known.add(x));
const bad=new Map();
for(const r of g.through){const n=r.identifier.name;if(declared.has(n)||known.has(n))continue;
  const line=r.identifier.loc.start.line;if(!bad.has(n))bad.set(n,line);}
for(const [n,l] of bad)console.log(n,"(script line",l+")");
