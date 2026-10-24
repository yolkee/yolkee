// The message field is the place you use most: it stands out from the rest of the screen (its own bright pill with a
// tinted edge, even inside the dock), is roomy enough to tap, and lights up while you type.
const fs=require("fs");
const html=fs.readFileSync(process.argv[2]||"yolkee/static/index.html","utf8");const errs=[];
const ok=(c,m)=>{console.log((c?"ok   ":"Error: ")+m);if(!c)errs.push(m);};
const css=(html.match(/<style[^>]*>[\s\S]*?<\/style>/g)||[]).join("");
const field=(css.match(/\n\.field\{[^}]*\}/)||[""])[0];
ok(/background:var\(--cell\)/.test(field)&&/border:1px solid color-mix\(in srgb,var\(--tint\)/.test(field),"the field has its own surface and a tinted edge");
ok(+(field.match(/min-height:(\d+)px/)||[])[1]>=44,"the field is at least 44px tall, easy to tap");
ok(/\.field:focus-within\{border-color:var\(--tint\)/.test(css),"the field lights up while you type");
ok(!/#composer \.field\{[^}]*background:none/.test(css),"inside the dock the field keeps its own pill");
// with a photo added, Send sits to the right of it (its own lane), not on a line underneath
ok(/display:grid/.test(field)&&!/flex-basis:100%/.test((css.match(/\n\.atts\{[^}]*\}/)||[""])[0]),"photos don't take the whole width of the field");
ok(/\.field>\.roundbtn\{grid-area:1\/2\/3\/3\}/.test(css),"Send and the mic keep their own lane on the right");
ok(/\.field:has\(\.atts:not\(\[hidden\]\)\)>\.roundbtn\{align-self:center\}/.test(css),"with a photo, Send sits beside it");
console.log(errs.length?"\nFAILED: "+errs.join(" | "):"\nall good");process.exit(0);
