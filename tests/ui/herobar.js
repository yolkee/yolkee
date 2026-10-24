// The top of each tab looks like Apple's own apps: the bar is clear at the top, so the clock, the bar and the page are
// one piece, and once you scroll it turns into the usual frosted bar with a thin line. No tab colours anywhere up there.
const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
const css=(html.match(/<style[^>]*>[\s\S]*?<\/style>/g)||[]).join("");
ok(/body\.hero \.nav:not\(\.line\)\{background:transparent;[^}]*backdrop-filter:none\}/.test(css),"at the very top the bar is clear, over the page's own background");
ok(/\.nav\{[^}]*background:var\(--bar\);backdrop-filter:saturate\(180%\) blur\(20px\)/.test(css)&&/\.nav\.line\{border-bottom-color:var\(--sep\)\}/.test(css),"as you scroll it's the usual frosted bar with a thin line");
ok(!/--hero/.test(html),"no tab colours left to paint the top with");
ok(!/body\.hero \.nav \.center b[^{]*\{color:#fff\}/.test(css),"the small title keeps the normal text colour");
const fn=(html.match(/function heroTop\(\)\{[\s\S]*?\n[^\n]*hero-top[^\n]*/)||[""])[0];
ok(fn&&!/backgroundColor|theme-color/.test(fn),"nothing changes the colour behind the clock or when you pull down");
console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);
