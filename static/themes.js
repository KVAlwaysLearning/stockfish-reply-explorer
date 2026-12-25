// Game-page themes: scenes, moving effects, board looks and piece sets that follow the soundscape.
(() => {
const NS = 'http://www.w3.org/2000/svg';
function tex(kind,seed=3){const f={
 wood:`<feTurbulence type="fractalNoise" baseFrequency="0.006 0.13" numOctaves="4" seed="${seed}"/>`,
 burl:`<feTurbulence type="turbulence" baseFrequency="0.02 0.035" numOctaves="5" seed="${seed}"/>`,
 stone:`<feTurbulence type="fractalNoise" baseFrequency="0.65" numOctaves="4" seed="${seed}"/>`,
 marble:`<feTurbulence type="turbulence" baseFrequency="0.012 0.02" numOctaves="6" seed="${seed}"/>`,
 ice:`<feTurbulence type="turbulence" baseFrequency="0.03" numOctaves="3" seed="${seed}"/>`,
 sand:`<feTurbulence type="fractalNoise" baseFrequency="1.4" numOctaves="2" seed="${seed}"/>`}[kind];
 const s=`<svg xmlns="${NS}" width="500" height="500"><filter id="n">${f}<feColorMatrix values="0 0 0 0 .35 0 0 0 0 .3 0 0 0 0 .28 0 0 0 2.2 -.55"/></filter><rect width="100%" height="100%" filter="url(#n)"/></svg>`;
 return `url("data:image/svg+xml,${encodeURIComponent(s)}")`}
// ---- svg helpers
function el(tag,a,parent){const e=document.createElementNS(NS,tag);for(const k in a)e.setAttribute(k,a[k]);if(parent)parent.append(e);return e}
let gid=0;function grad(svg,stops,lin=1,x2='0',y2='1'){const d=svg.querySelector('defs')||el('defs',{},svg);const id='g'+(gid++);const g=el(lin?'linearGradient':'radialGradient',lin?{id,x1:0,y1:0,x2,y2}:{id},d);stops.forEach(([o,c,op])=>el('stop',{offset:o,'stop-color':c,'stop-opacity':op??1},g));return `url(#${id})`}
function leaf(g,x,y,ang,s,col,col2){const p=el('path',{d:`M0 0 C ${s*.35} ${-s*.35} ${s*.85} ${-s*.3} ${s} 0 C ${s*.85} ${s*.3} ${s*.35} ${s*.35} 0 0Z`,fill:col,transform:`translate(${x} ${y}) rotate(${ang})`},g);el('path',{d:`M0 0 L ${s*.92} 0`,stroke:col2,'stroke-width':1,opacity:.6,transform:`translate(${x} ${y}) rotate(${ang})`},g);return p}
function ivyLeaf(g,x,y,ang,s,col){el('path',{d:`M0 0 C ${-s*.2} ${-s*.4} ${-s*.55} ${-s*.35} ${-s*.5} ${-s*.7} C ${-s*.2} ${-s*.75} ${-s*.1} ${-s*.95} 0 ${-s} C ${s*.1} ${-s*.95} ${s*.2} ${-s*.75} ${s*.5} ${-s*.7} C ${s*.55} ${-s*.35} ${s*.2} ${-s*.4} 0 0Z`,fill:col,stroke:'#0003','stroke-width':.8,transform:`translate(${x} ${y}) rotate(${ang})`},g)}
function vine(svg,d,opts={}){const g=el('g',{class:opts.cls||''},svg);const path=el('path',{d,fill:'none',stroke:opts.stem||'#5b4a2a','stroke-width':opts.w||4,'stroke-linecap':'round'},g);
 const L=path.getTotalLength(),n=Math.floor(L/(opts.gap||26));const cols=opts.cols||['#3f7d2c','#4f9a35','#2e6322','#5aa83c'];
 for(let i=1;i<=n;i++){const t=i*L/(n+1),p=path.getPointAtLength(t),q=path.getPointAtLength(Math.min(L,t+1));const a=Math.atan2(q.y-p.y,q.x-p.x)*180/Math.PI;const side=i%2?1:-1;const s=(opts.size||22)*(0.7+((i*37)%10)/22);
  if(opts.ivy)ivyLeaf(g,p.x,p.y,a+90*side+((i*13)%30-15),s,cols[i%cols.length]);else leaf(g,p.x,p.y,a+70*side,s,cols[i%cols.length],'#1d3a12')}
 return g}
function fern(svg,x,y,ang,len,col){const g=el('g',{class:'swayb'},el('g',{transform:`translate(${x} ${y}) rotate(${ang})`},svg));el('path',{d:`M0 0 Q ${len*.1} ${-len*.5} 0 ${-len}`,stroke:col,'stroke-width':3,fill:'none'},g);for(let i=1;i<14;i++){const t=i/14,yy=-len*t,s=len*.28*(1-t*.8);leaf(g,len*.05*Math.sin(t*3),yy,-35,s,col,'#173')
 ;leaf(g,len*.05*Math.sin(t*3),yy,-145,s,col,'#173')}return g}
function snowCap(svg,x,y,w,h=14){const pts=[];const n=Math.round(w/18);let d=`M${x-6} ${y+4} `;for(let i=0;i<=n;i++){const xx=x+i*w/n;d+=`Q ${xx-w/n/2} ${y-h-(i%2)*5} ${xx} ${y-h*.6} `}d+=`L ${x+w+6} ${y+4} `;for(let i=n;i>=0;i-=1){const xx=x+i*w/n;if(i%3===1)d+=`L ${xx+4} ${y+4} Q ${xx} ${y+14+(i%2)*8} ${xx-4} ${y+4} `}d+='Z';el('path',{d,fill:grad(svg,[[0,'#ffffff'],[1,'#dde9f3']]),stroke:'#c4d6e6','stroke-width':1,filter:'drop-shadow(0 3px 3px rgba(40,70,100,.25))'},svg)}
function icicles(svg,x,y,w){for(let i=0;i<w/16;i++){const xx=x+i*16+(i*7)%6,l=12+(i*23)%30;el('path',{d:`M${xx-5} ${y} L${xx} ${y+l} L${xx+5} ${y}Z`,fill:grad(svg,[[0,'#ffffff',.95],[1,'#bfe0f5',.6]])},svg)}}
function stone(svg,x,y,rx,ry,c1,c2){el('ellipse',{cx:x,cy:y,rx,ry,fill:grad(svg,[[0,c1],[1,c2]],0),filter:'drop-shadow(0 4px 4px rgba(0,0,0,.35))'},svg)}
function reed(svg,x,y,h,ang,col){const g=el('g',{class:'swayb'},el('g',{transform:`translate(${x} ${y}) rotate(${ang})`},svg));el('path',{d:`M0 0 Q 6 ${-h/2} 0 ${-h}`,stroke:col,'stroke-width':3,fill:'none'},g);el('rect',{x:-4,y:-h-22,width:8,height:26,rx:4,fill:'#6b4423'},g);el('path',{d:`M0 0 Q -18 ${-h*.4} -30 ${-h*.7}`,stroke:col,'stroke-width':4,fill:'none',opacity:.9},g)}
function log(svg,x,y,w,ang){const g=el('g',{transform:`translate(${x} ${y}) rotate(${ang})`},svg);el('rect',{x:0,y:-14,width:w,height:28,rx:12,fill:grad(svg,[[0,'#6a4226'],[.5,'#3c2414'],[1,'#22140b']])},g);el('ellipse',{cx:w,cy:0,rx:9,ry:14,fill:'#a9784a',stroke:'#5a3a1f','stroke-width':2},g);el('ellipse',{cx:w,cy:0,rx:4,ry:7,fill:'none',stroke:'#7a522c'},g)}
function flame(svg,x,y,s,cls='flk'){const g=el('g',{transform:`translate(${x} ${y})`},svg);const f=el('path',{d:`M0 0 C ${-s*.55} ${-s*.2} ${-s*.35} ${-s*.8} 0 ${-s*1.5} C ${s*.3} ${-s*.9} ${s*.55} ${-s*.3} 0 0Z`,fill:grad(svg,[[0,'#ff3d00',.15],[.45,'#ff7a1a',.9],[.8,'#ffc040'],[1,'#fff3b0']],1,'0','1'),class:cls},g);f.style.animationDelay=(-Math.random())+'s';return g}
function lotus(svg,x,y,s,c1='#f6a6c1',c2='#fff0f5'){const g=el('g',{transform:`translate(${x} ${y})`},svg);el('ellipse',{cx:0,cy:s*.25,rx:s*1.3,ry:s*.28,fill:'#2f6b3a'},g);[-60,-35,-12,12,35,60].forEach((a,i)=>el('path',{d:`M0 0 C ${-s*.28} ${-s*.4} ${-s*.18} ${-s*.85} 0 ${-s} C ${s*.18} ${-s*.85} ${s*.28} ${-s*.4} 0 0Z`,fill:grad(svg,[[0,c2],[1,c1]],1,'0','1'),stroke:'#c9628a','stroke-width':.8,transform:`rotate(${a})`},g));el('path',{d:`M0 0 C ${-s*.22} ${-s*.4} ${-s*.12} ${-s*.9} 0 ${-s*1.05} C ${s*.12} ${-s*.9} ${s*.22} ${-s*.4} 0 0Z`,fill:c2,stroke:'#d07a9a'},g)}
function bell(svg,x,y,len){const g=el('g',{class:'sway'},el('g',{transform:`translate(${x} ${y})`},svg));el('line',{x1:0,y1:0,x2:0,y2:len,stroke:'#7a1f12','stroke-width':3},g);el('path',{d:`M-26 ${len+62} C -26 ${len+20} -16 ${len+8} 0 ${len+8} C 16 ${len+8} 26 ${len+20} 26 ${len+62} L 32 ${len+70} L -32 ${len+70}Z`,fill:grad(svg,[[0,'#f5d27a'],[.5,'#c8932f'],[1,'#7d5512']],1,'1','0'),stroke:'#5a3a08'},g);el('circle',{cx:0,cy:len+76,r:6,fill:'#7d5512'},g)}
function flags(svg,x1,y1,x2,y2){const d=`M${x1} ${y1} Q ${(x1+x2)/2} ${Math.max(y1,y2)+40} ${x2} ${y2}`;const p=el('path',{d,stroke:'#5a3a1f','stroke-width':1.5,fill:'none'},svg);const L=p.getTotalLength(),C=['#2f6fd6','#f4f1e8','#d63a2f','#2fa45a','#f2c230'];for(let i=0;i<14;i++){const q=p.getPointAtLength((i+.5)*L/14);{const r=el('rect',{x:q.x-12,y:q.y,width:24,height:30,fill:C[i%5],opacity:.92,class:'flut'},svg);r.style.animationDelay=(-i*.23)+'s'}}}
function pillar(svg,x,y,w,h,c){el('rect',{x,y,width:w,height:h,fill:grad(svg,[[0,c],[.5,'#fff5dc',.6],[1,c]],1,'1','0'),opacity:.55},svg);el('rect',{x:x-10,y:y-18,width:w+20,height:20,fill:c,opacity:.6},svg)}
function cloud(svg,x,y,s,c,op=1){const g=el('g',{transform:`translate(${x} ${y}) scale(${s})`,opacity:op},svg);[[0,0,40],[40,-18,46],[88,-6,40],[124,8,30],[50,14,42]].forEach(([cx,cy,r])=>el('circle',{cx,cy,r,fill:c},g))}
function shell(svg,x,y,s,ang){const g=el('g',{transform:`translate(${x} ${y}) rotate(${ang}) scale(${s})`},svg);el('path',{d:'M0 0 L-30 -36 Q0 -52 30 -36Z',fill:grad(svg,[[0,'#fbe3cf'],[1,'#e8a77c']])},g);for(let i=-3;i<=3;i++)el('line',{x1:0,y1:0,x2:i*9,y2:-44+Math.abs(i)*2,stroke:'#c9805a','stroke-width':1.5},g)}
function star(svg,x,y,s,ang,c='#ef7b45'){let d='';for(let i=0;i<10;i++){const r=i%2?s*.42:s,a=i*Math.PI/5-Math.PI/2;d+=(i?'L':'M')+(Math.cos(a)*r)+' '+(Math.sin(a)*r)}el('path',{d:d+'Z',fill:c,stroke:'#b4512a',transform:`translate(${x} ${y}) rotate(${ang})`},svg)}
function tree(svg,x,base,h,c){el('path',{d:`M${x} ${base} L${x} ${base-h*.25} M${x-h*.3} ${base-h*.25} L${x} ${base-h} L${x+h*.3} ${base-h*.25}Z`,fill:c,stroke:c,'stroke-width':6},svg)}
function stalactite(svg,x,y,w,l,c){el('path',{d:`M${x-w} ${y} Q ${x-w*.3} ${y+l*.6} ${x} ${y+l} Q ${x+w*.3} ${y+l*.6} ${x+w} ${y}Z`,fill:c},svg)}
function wave(svg,y,amp,per,fill,op,cls){let d=`M0 ${y} `;for(let x=0;x<=2400;x+=per/2){d+=`Q ${x+per/4} ${y+((x/(per/2))%2?amp:-amp)} ${x+per/2} ${y} `}d+=`L2400 750 L0 750Z`;el('path',{d,fill,opacity:op,class:cls},svg)}
function gcls(svg,cls){return el('g',{class:cls},svg)}

const T={
forest:{name:'Forest',sound:'Forest',bg:'radial-gradient(ellipse at 30% 0%,#6f8f4e 0%,#2b4a25 45%,#13230f 100%)',
 light:'#e7cf9f',dark:'#8a5a30',tex:tex('wood',4),texop:.9,frame:'linear-gradient(135deg,#4a3018,#2a1a0c)',frameShadow:'0 0 0 3px #1c120a,0 18px 40px #0009',
 panel:'background:rgba(30,45,22,.72);border:1px solid #6f8f4e88;color:#f1ecd8;backdrop-filter:blur(4px)',hdr:'background:rgba(20,32,14,.75);color:#eaf2d8',pill:'background:#3f6a2a',bar:'linear-gradient(90deg,#f1ecd8 62%,#2a1a0c 62%)',lm:'#d8e86a66',
 desc:['Oak and walnut wood board with real grain, bark-dark frame.','Ivy vines wrap the board corners and climb the panels; ferns at the bottom.','Falling leaves and soft sun rays.'],sw:['#e7cf9f','#8a5a30','#2b4a25','#6f8f4e'],
 scene(s){const r=gcls(s,'rays');for(let i=0;i<6;i++){const pp=el('polygon',{points:`${120+i*170},0 ${180+i*170},0 ${300+i*150},750 ${180+i*150},750`,fill:'#fff6c8'},r);pp.style.animationDelay=(-i*.8)+'s'}for(let i=0;i<14;i++)tree(s,i*95-20,760,260+(i*53)%160,'#1a3315')},
 back(s){vine(s,'M330 70 C 300 200 340 330 300 520 S 330 700 360 760',{ivy:1,gap:22,size:26});vine(s,'M880 80 C 900 220 860 330 905 470',{ivy:1,gap:24,size:24})},
 front(s){vine(s,'M250 60 C 320 70 336 110 340 150 C 344 190 334 210 338 250',{ivy:1,gap:18,size:22,cls:'sway'});vine(s,'M960 660 C 900 660 870 640 864 600 C 860 570 868 545 862 515',{ivy:1,gap:18,size:22});vine(s,'M40 112 C 120 92 200 100 300 96',{ivy:1,gap:20,size:20});fern(s,30,770,25,190,'#3f7d2c');fern(s,1180,770,-20,170,'#4f9a35');fern(s,880,770,-10,120,'#3f7d2c')},
 particles:'leaves'},
rain:{name:'Rain',sound:'Rain',bg:'linear-gradient(180deg,#5d6b78 0%,#3b4752 60%,#262e36 100%)',
 light:'#a9b4ba',dark:'#4a5761',tex:tex('stone',7),texop:.6,frame:'linear-gradient(135deg,#2e3840,#1a2026)',frameShadow:'0 0 0 3px #11161a,0 18px 40px #000a',
 panel:'background:rgba(210,225,235,.14);border:1px solid rgba(220,235,245,.35);color:#eef4f8;backdrop-filter:blur(8px)',hdr:'background:rgba(30,38,46,.7);color:#eef4f8',pill:'background:#4b6a86',bar:'linear-gradient(90deg,#eef4f8 62%,#1a2026 62%)',lm:'#9fd3ff55',
 sheen:'linear-gradient(160deg,rgba(255,255,255,.18) 0%,rgba(255,255,255,0) 35%,rgba(255,255,255,.08) 60%,rgba(255,255,255,0) 100%)',
 desc:['Slate board, dark and light stone, with a wet sheen across the top.','Frosted-glass panels with water drops; rain clouds over the header; puddle reflection under the board.','Rain falling behind the panels, drops running down the glass.'],sw:['#a9b4ba','#4a5761','#3b4752','#9fd3ff'],
 scene(s){const c=gcls(s,'cmove');cloud(c,-40,40,1.6,'#4a5560');cloud(c,300,20,1.9,'#55616c');cloud(c,700,36,1.7,'#4a5560');cloud(c,1000,18,1.5,'#55616c');el('ellipse',{cx:600,cy:700,rx:420,ry:38,fill:'#9fb8cc',opacity:.18},s)},
 back(s){},front(s){[[60,180],[110,300],[230,420],[950,150],[1060,280],[1120,450],[980,380],[170,500],[280,200],[1010,220]].forEach(([x,y],i)=>{const g=el('g',{class:'slidedrop'},s);g.style.animationDelay=(-i*.7)+'s';g.style.animationDuration=(3.5+i%4)+'s';el('path',{d:`M${x} ${y-40} L${x+1} ${y}`,stroke:'rgba(255,255,255,.28)','stroke-width':3,'stroke-linecap':'round'},g);el('ellipse',{cx:x,cy:y,rx:5+i%3*2,ry:7+i%3*2,fill:'rgba(255,255,255,.35)',stroke:'rgba(255,255,255,.7)'},g)})},
 particles:'rain'},
fire:{name:'Fire crackling',sound:'Fire crackling',bg:'radial-gradient(ellipse at 50% 110%,#7a2c0c 0%,#2a120a 45%,#0e0806 100%)',
 light:'#c9a07a',dark:'#3b2418',tex:tex('burl',11),texop:.85,frame:'linear-gradient(135deg,#1f1a17,#0b0908)',frameShadow:'0 0 0 3px #000,0 0 40px #ff5a1a55,0 18px 40px #000c',
 panel:'background:rgba(30,16,10,.82);border:1px solid #ff7a2f55;color:#f6e3cf;box-shadow:0 0 30px #ff5a1a22',hdr:'background:rgba(18,9,5,.8);color:#ffd9b0',pill:'background:#8a3510',bar:'linear-gradient(90deg,#f6e3cf 62%,#0b0908 62%)',lm:'#ffb02e55',
 sheen:'radial-gradient(ellipse at 50% 120%,rgba(255,120,40,.28),rgba(255,120,40,0) 60%)',
 desc:['Walnut-burl and charcoal board with a warm glow from below; blackened iron frame.','Logs and a small fire at the foot of the board; a lantern on the panel.','Embers rising, a flicker of light across the page.'],sw:['#c9a07a','#3b2418','#0b0908','#ff7a2f'],
 scene(s){},back(s){},
 front(s){log(s,380,680,190,-4);log(s,630,684,190,184);log(s,470,700,250,0);for(let i=0;i<9;i++)flame(s,450+i*34,676-(i%2)*6,30+(i*17)%26);const g=el('g',{class:'sway'},el('g',{transform:'translate(1120 100)'},s));el('line',{x1:0,y1:-60,x2:0,y2:0,stroke:'#333','stroke-width':2},g);el('rect',{x:-18,y:0,width:36,height:50,rx:6,fill:'#1a1410',stroke:'#3a2a1a','stroke-width':3},g);el('circle',{cx:0,cy:26,r:12,fill:'#ffb02e',filter:'drop-shadow(0 0 12px #ff7a2f)',class:'flk'},g)},
 particles:'embers'},
river:{name:'River flowing',sound:'River flowing',bg:'linear-gradient(180deg,#7fb3a8 0%,#3d7d74 50%,#1e4a45 100%)',
 light:'#d3e6d6',dark:'#5e8f7c',tex:tex('marble',5),texop:.6,frame:'linear-gradient(135deg,#55624a,#2f3a2b)',frameShadow:'0 0 0 3px #1f271c,0 18px 40px #0008',
 panel:'background:rgba(20,60,56,.6);border:1px solid #a8d8c888;color:#effaf5;backdrop-filter:blur(6px)',hdr:'background:rgba(16,48,45,.7);color:#effaf5',pill:'background:#2f7d6e',bar:'linear-gradient(90deg,#effaf5 62%,#1e4a45 62%)',lm:'#bff5df66',
 desc:['Jade and pale-green marble board, mossy stone frame.','River stones and reeds at the corners; a stream line along the bottom.','Shimmering water light drifting across the page; a dragonfly now and then.'],sw:['#d3e6d6','#5e8f7c','#3d7d74','#a8d8c8'],
 scene(s){wave(s,650,16,300,'#6fb6c4',.5,'roll');wave(s,680,12,200,'#8fd0da',.45,'roll2');wave(s,705,10,150,'#c8eef2',.35,'roll3')},
 back(s){},front(s){stone(s,330,640,46,26,'#9aa59a','#5b665b');stone(s,370,668,34,20,'#b0b8ad','#6b756a');stone(s,880,632,52,28,'#8f9b8f','#525d52');stone(s,920,664,30,18,'#a8b2a6','#60695f');[300,318,336,900,915,935,950].forEach((x,i)=>reed(s,x,650,120+(i*29)%60,(i%3-1)*8,'#4c7a3a'));stone(s,60,700,60,30,'#8f9b8f','#525d52');reed(s,40,700,160,-6,'#4c7a3a');reed(s,1160,700,150,6,'#4c7a3a')},
 particles:'shimmer'},
drops:{name:'Water dropping',sound:'Water dropping',bg:'radial-gradient(ellipse at 50% 30%,#4a5e66 0%,#22303a 55%,#10181e 100%)',
 light:'#b9c6cc',dark:'#56656e',tex:tex('stone',12),texop:.65,frame:'linear-gradient(135deg,#2a343a,#151b1f)',frameShadow:'0 0 0 3px #0c1013,0 18px 40px #000b',
 panel:'background:rgba(25,35,42,.75);border:1px solid #8fb6c955;color:#e6f2f7',hdr:'background:rgba(10,16,20,.75);color:#e6f2f7',pill:'background:#35606f',bar:'linear-gradient(90deg,#e6f2f7 62%,#151b1f 62%)',lm:'#8fdcff55',
 sheen:'linear-gradient(180deg,rgba(255,255,255,.08),rgba(255,255,255,0) 40%)',
 desc:['Wet cave-stone board, cool grey-blue, glistening.','A rock ledge with stalactites over the header; drops fall onto the panels.','Single drops falling and rippling rings where they land.'],sw:['#b9c6cc','#56656e','#22303a','#8fdcff'],
 scene(s){},back(s){},front(s){el('ellipse',{cx:600,cy:715,rx:520,ry:26,fill:'#7fb0c4',opacity:.18},s);el('path',{d:'M0 0 L1200 0 L1200 46 C 1050 70 900 40 760 62 C 600 84 450 50 300 68 C 180 82 80 60 0 70Z',fill:'#2b343a'},s);[60,170,260,420,530,690,780,930,1040,1150].forEach((x,i)=>stalactite(s,x,58,10+i%3*4,30+(i*17)%40,'#36424a'))},
 particles:'drops'},
snow:{name:'Snowfall',sound:'Snowfall',bg:'linear-gradient(180deg,#b9d3e8 0%,#dfeaf3 55%,#f4f8fb 100%)',
 light:'#f3f8fc',dark:'#9cbfd6',tex:tex('ice',9),texop:.28,blend:'soft-light',frame:'linear-gradient(135deg,#e9eef2,#b8c6d0)',frameShadow:'0 0 0 3px #8aa1b2,0 18px 40px #3a5a7044',
 panel:'background:rgba(255,255,255,.55);border:1px solid #ffffffcc;color:#1f3445;backdrop-filter:blur(8px)',hdr:'background:rgba(255,255,255,.6);color:#1f3445',pill:'background:#5f8fb3;color:#fff',bar:'linear-gradient(90deg,#ffffff 62%,#2a4253 62%)',lm:'#7fc6ff66',
 sheen:'linear-gradient(135deg,rgba(255,255,255,.35),rgba(255,255,255,0) 30%)',
 desc:['Ice-blue and snow-white board with frost texture; birch-white frame.','Snow piled on the top of every panel and the board frame; icicles under the header; pine branches.','Gentle snowfall; frost creeping in at the screen corners.'],sw:['#f3f8fc','#9cbfd6','#b9d3e8','#5f8fb3'],
 scene(s){for(let i=0;i<14;i++)tree(s,i*95-20,770,200+(i*41)%140,'#9fb8c9');el('path',{d:'M0 700 C 300 660 600 720 900 680 S 1200 690 1200 690 L1200 750 L0 750Z',fill:'#fff'},s);wave(s,660,12,500,'#ffffff',.35,'roll3')},
 back(s){},front(s){snowCap(s,40,108,270);snowCap(s,890,108,270);snowCap(s,330,88,540,16);icicles(s,0,54,1200);const g=el('g',{class:'sway'},s);el('path',{d:'M1200 60 C 1120 90 1060 80 1000 120',stroke:'#4a3524','stroke-width':6,fill:'none'},g);for(let i=0;i<22;i++){const x=1190-i*9,y=64+i*2.5;el('line',{x1:x,y1:y,x2:x-14,y2:y+22,stroke:'#2f5a3c','stroke-width':3},g);el('line',{x1:x,y1:y,x2:x+6,y2:y+24,stroke:'#2f5a3c','stroke-width':3},g)}snowCap(s,1010,70,170,8)},
 particles:'snow'},
temple:{name:'Early-morning temple',sound:'Early-morning temple',bg:'linear-gradient(180deg,#f7c58a 0%,#f2a97c 35%,#c97a6a 70%,#6d4a5c 100%)',
 light:'#efd6a8',dark:'#b5793f',tex:tex('sand',6),texop:.55,frame:'linear-gradient(135deg,#8c1d14,#5a0f09)',frameShadow:'0 0 0 4px #d4a43a,0 0 0 7px #5a0f09,0 18px 40px #0008',
 panel:'background:rgba(90,25,18,.72);border:1px solid #d4a43a99;color:#fff1da',hdr:'background:rgba(90,20,14,.8);color:#ffe6b8',pill:'background:#b8862b',bar:'linear-gradient(90deg,#fff1da 62%,#5a0f09 62%)',lm:'#ffd36a66',
 lotusInlay:1,
 desc:['Sandstone board with a lotus inlay in the centre; carved red and gold frame.','A temple bell hanging over the board, prayer flags across the header, lotus flowers at the base, stone pillars in the morning mist.','Incense smoke curling up and a few falling petals.'],sw:['#efd6a8','#b5793f','#8c1d14','#d4a43a'],
 scene(s){el('circle',{cx:600,cy:330,r:160,fill:'#ffe3a8',class:'glow'},s);pillar(s,120,180,70,570,'#c98a5e');pillar(s,1010,180,70,570,'#c98a5e');el('path',{d:'M60 180 L600 70 L1140 180Z',fill:'#8a4a3a',opacity:.35},s);wave(s,610,14,400,'#fff',.16,'roll3');wave(s,650,10,300,'#fff',.12,'roll2')},
 back(s){flags(s,0,62,1200,62)},front(s){const bg=el('g',{transform:'translate(600 24) scale(.62)'},s);bell(bg,0,0,8);lotus(s,330,676,40);lotus(s,870,676,46);lotus(s,600,712,30,'#ffd27a','#fff8e1');const g=el('g',{},s);el('rect',{x:1150,y:600,width:8,height:70,fill:'#6b3a1e'},g)},
 particles:'smoke'},
ocean:{name:'Ocean waves',sound:'Ocean waves',bg:'linear-gradient(180deg,#9fd3ec 0%,#5fb0d6 40%,#2f86b5 65%,#e8d3a6 66%,#d9bd8a 100%)',
 light:'#f2e4c6',dark:'#c09466',tex:tex('wood',21),texop:.7,frame:'linear-gradient(135deg,#d8c3a0,#a88b66)',frameShadow:'0 0 0 3px #7a6248,0 18px 40px #0005',
 panel:'background:rgba(255,250,240,.55);border:1px solid #fff;color:#23455a;backdrop-filter:blur(6px)',hdr:'background:rgba(255,255,255,.5);color:#23455a',pill:'background:#2f86b5;color:#fff',bar:'linear-gradient(90deg,#ffffff 62%,#23455a 62%)',lm:'#7fe0ff66',
 desc:['Bleached driftwood and sand board; light frame like a beach plank.','Shells and starfish on the panels and board corners; a wave line rolling at the bottom.','Sea mist and a few bubbles drifting up.'],sw:['#f2e4c6','#c09466','#2f86b5','#9fd3ec'],
 scene(s){wave(s,470,10,300,'#4aa3cf',.5,'roll');wave(s,505,9,240,'#e9f8ff',.55,'roll2');wave(s,690,14,400,'#ffffff',.5,'roll3');wave(s,712,10,300,'#f3fbff',.45,'roll')},
 back(s){},front(s){shell(s,330,640,1,-20);shell(s,1150,690,.8,15);star(s,870,640,26,12);star(s,60,690,22,-20,'#f2a03d');shell(s,895,130,.7,30);star(s,335,120,18,40,'#f2a03d')},
 particles:'mist'},
storm:{name:'Thunderstorm',sound:'Thunderstorm',bg:'linear-gradient(180deg,#2b2a3a 0%,#1d1d29 60%,#11111a 100%)',
 light:'#9a9ca6',dark:'#3a3c46',tex:tex('marble',14),texop:.75,frame:'linear-gradient(135deg,#25262e,#101116)',frameShadow:'0 0 0 3px #08080b,0 18px 40px #000c',
 panel:'background:rgba(30,30,44,.8);border:1px solid #6d6a9a66;color:#e6e6f2',hdr:'background:rgba(15,15,24,.8);color:#e6e6f2',pill:'background:#4b4a7a',bar:'linear-gradient(90deg,#e6e6f2 62%,#101116 62%)',lm:'#b9a6ff55',
 desc:['Dark granite board with grey veins; heavy iron frame.','Storm clouds rolling over the header; the page lights up with lightning.','Heavy slanted rain and lightning flashes (the whole page flickers).'],sw:['#9a9ca6','#3a3c46','#1d1d29','#b9a6ff'],
 scene(s){const c=gcls(s,'cmove');cloud(c,-60,30,2,'#3a3950');cloud(c,280,10,2.4,'#44435c');cloud(c,700,26,2.1,'#3a3950');cloud(c,1020,6,1.9,'#44435c')},back(s){},front(s){cloud(s,-40,96,1,'#2a2940',.95);cloud(s,1060,150,1,'#2a2940',.95)},
 particles:'storm'},
night:{name:'Night crickets',sound:'Night crickets',bg:'radial-gradient(ellipse at 80% 10%,#3a4a8a 0%,#1a2148 40%,#0a0e24 100%)',
 light:'#c9d2ea',dark:'#2f3c68',tex:tex('marble',2),texop:.25,blend:'soft-light',frame:'linear-gradient(135deg,#1e2544,#0c1022)',frameShadow:'0 0 0 3px #070915,0 0 30px #8fb0ff22,0 18px 40px #000c',
 panel:'background:rgba(16,22,52,.78);border:1px solid #8fb0ff44;color:#e4eaff',hdr:'background:rgba(8,12,32,.8);color:#e4eaff',pill:'background:#36488f',bar:'linear-gradient(90deg,#e4eaff 62%,#070915 62%)',lm:'#ffe58a44',
 sheen:'radial-gradient(ellipse at 85% 0%,rgba(200,215,255,.22),rgba(200,215,255,0) 55%)',
 desc:['Moonlit board in silver-blue and midnight; dark frame with a cool glow.','A crescent moon over the corner and tree silhouettes along the bottom.','Fireflies drifting and stars twinkling.'],sw:['#c9d2ea','#2f3c68','#1a2148','#ffe58a'],
 scene(s){el('circle',{cx:1060,cy:110,r:60,fill:'#f4f0d8',filter:'drop-shadow(0 0 30px #f4f0d8aa)'},s);el('circle',{cx:1085,cy:95,r:56,fill:'#1d2550'},s);const c=gcls(s,'cmove');cloud(c,880,120,.9,'#2a3366',.7);cloud(c,300,60,1.1,'#222b5a',.6);for(let i=0;i<16;i++)tree(s,i*80-10,770,180+(i*47)%150,'#05070f')},back(s){},front(s){for(let i=0;i<6;i++)tree(s,i<3?20+i*40:1080+(i-3)*45,770,230+(i*31)%80,'#03040a')},
 particles:'fireflies'},
};
// ---------------------------------------------------------------------------
// Site theme engine: the soundscape picks a visual theme for game pages.
// Forest uses real video, photo cut-outs and a log-slice board; the other
// themes use the drawn concept scenes for now.
// ---------------------------------------------------------------------------
const THEME_SET = (() => { const d = {scene: true, video: true, pieces: 'auto', dark: 'b', board: 'theme'}; try { return Object.assign(d, JSON.parse(localStorage.getItem('game.theme'))); } catch (e) { return d; } })();
const saveThemeSet = () => { try { localStorage.setItem('game.theme', JSON.stringify(THEME_SET)); } catch (e) {} };
const TH_SITE = {
  forest: {panel: 'rgba(24,34,18,.82)', line: '#7d9a5a66', top: 'rgba(12,20,9,.72)', base: '#13230f'},
  rain: {panel: 'rgba(28,36,44,.82)', line: '#9fb3c466', top: 'rgba(18,24,30,.75)', base: '#262e36'},
  fire: {panel: 'rgba(30,16,10,.86)', line: '#ff7a2f44', top: 'rgba(16,8,4,.8)', base: '#0e0806'},
  river: {panel: 'rgba(16,46,43,.82)', line: '#a8d8c855', top: 'rgba(12,36,34,.75)', base: '#1e4a45'},
  drops: {panel: 'rgba(22,30,36,.84)', line: '#8fb6c955', top: 'rgba(10,16,20,.78)', base: '#10181e'},
  snow: {panel: 'rgba(30,48,66,.82)', line: '#cfe3f266', top: 'rgba(30,48,66,.7)', base: '#9fb8c9'},
  temple: {panel: 'rgba(78,22,16,.84)', line: '#d4a43a77', top: 'rgba(70,18,12,.8)', base: '#6d4a5c'},
  ocean: {panel: 'rgba(18,50,70,.82)', line: '#9fd3ec66', top: 'rgba(16,44,62,.72)', base: '#2f86b5'},
  storm: {panel: 'rgba(26,26,40,.86)', line: '#6d6a9a66', top: 'rgba(14,14,22,.8)', base: '#11111a'},
  night: {panel: 'rgba(14,20,48,.86)', line: '#8fb0ff44', top: 'rgba(8,12,32,.8)', base: '#0a0e24'},
};
const TH_DIR = '/static/theme/';
// Forest: real footage (all clips take turns), photo cut-outs, log-slice board
const FOREST = {
  videos: ['floor-leaves', 'forest-a', 'floor-mushroom', 'ground-squirrel', 'forest-b'],
  back: [['branch-left', 'swl', 'left:-3vw;top:1vh;height:100vh'], ['canopy-tulip', 'swr', 'right:-5vw;top:7vh;width:44vw'], ['canopy-ash', 'swr', 'right:-3vw;top:-14vh;width:29vw']],
  front: [['ivy-climbing', 'growb', 'left:-4vw;bottom:-3vh;width:27vw'], ['branch-rising', 'growl', 'left:-3vw;bottom:-5vh;width:30vw'], ['fir-right', 'growr', 'right:-3vw;bottom:8vh;width:28vw'], ['twig-autumn', 'growt', 'right:-2vw;bottom:-3vh;width:19vw']],
  lt: 'rgba(255,214,110,.50)', dk: 'rgba(70,44,24,.40)',
};
const PIECE_SETS = {classic: 'Classic', animal: 'Animal heads', rain: 'Aztec rain (jade and obsidian)', temple: 'Temple (marble and granite)'};
const THEME_PIECES = {forest: 'animal', rain: 'rain', temple: 'temple'};
// Temple: photo plates in a 2400x1500 space (= 2 x the 1200x750 particle space)
const TEMPLE = {W: 2400, H: 1500, ring: 196 / 1672, frame: 1672 / 1280,
  diyas: [[247.5, 523.3], [333.5, 528.1], [866, 528.1], [952.5, 523.3]],
  bells: [[528, 129], [1743, 129], [330, 105], [1965, 105]]};      // a theme's own default piece set
const ANIMAL_DARK = {b: 'Graphite', bz: 'Ebony and bronze', mh: 'Mahogany and gold'};
const PIECE0 = new Map(); let PIECE_OBJ = null;
const pieceObj = () => PIECE_OBJ || (typeof PIECE !== 'undefined' ? PIECE : null);
const piece0 = () => { const o = pieceObj(); if (o && !PIECE0.has(o)) PIECE0.set(o, Object.assign({}, o)); return o && PIECE0.get(o); };
const TH = {game: null, id: null, raf: 0, P: [], mode: '', flash: 0, fly: null, opts: {}, vq: [], vi: 0, front: 0, brect: null, bt: 0};

function themeId() { return TH.game && typeof MUSIC !== 'undefined' ? (MUSIC[TH.game] in T ? MUSIC[TH.game] : 'forest') : null; }
function themeOn() { return !!TH.game && THEME_SET.scene; }
function pieceSet() { const id = themeId(); return THEME_SET.pieces === 'auto' ? (themeOn() && THEME_PIECES[id]) || 'classic' : THEME_SET.pieces; }
function applyPieces() {
  const base = piece0(), obj = pieceObj(); if (!base) return;
  const set = TH.game ? pieceSet() : 'classic';
  for (const k in base) obj[k] = set === 'classic' || !PIECE_SETS[set] ? base[k] : TH_DIR + 'pieces/' + set + '/' + (k[0] === 'w' || set !== 'animal' ? k[0] : THEME_SET.dark) + k[1] + '.webp';
  document.documentElement.classList.toggle('th-animal', set === 'animal'); document.documentElement.classList.toggle('th-sketch', set !== 'classic' && set !== 'animal');
}
const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const smallScreen = () => Math.min(innerWidth, innerHeight) < 560 || (navigator.connection && navigator.connection.saveData);

function thLayer(id, z) { let e = document.getElementById(id); if (!e) { e = document.createElement('div'); e.id = id; e.className = 'th-layer'; e.setAttribute('aria-hidden', 'true'); e.style.zIndex = z; document.body.prepend(e); } return e; }
function themeClear() {
  cancelAnimationFrame(TH.raf); TH.raf = 0; TH.P = [];
  ['th-bg', 'th-front', 'th-near'].forEach(id => { const e = document.getElementById(id); if (e) { e.querySelectorAll('video').forEach(v => { v.pause(); v.removeAttribute('src'); v.load(); }); e.remove(); } });
  document.querySelectorAll('.th-slice,.th-frame').forEach(e => e.remove());
  const r = document.documentElement; r.classList.remove('themed', 'th-slice-on', 'th-forest', 'th-temple', 'th-stone'); TH.plate = null; TH.burst = []; TH.smoke = []; TH.dust = []; TH.birds = []; r.removeAttribute('data-theme');
  ['--panel', '--panel2', '--line', '--th-top', '--th-base', '--lt', '--dk', '--th-tex', '--th-texop', '--th-blend', '--th-frame'].forEach(v => r.style.removeProperty(v));
}
// one shared "slice" transform so drawings and particles line up like a background image
function sliceFit() { const s = Math.max(innerWidth / 1200, innerHeight / 750); return {s, x: (innerWidth - 1200 * s) / 2, y: (innerHeight - 750 * s) / 2}; }

function themeBuild() {
  themeClear(); applyPieces();
  const id = themeId(); TH.id = id;
  if (!themeOn() || !id) { TH.opts.redraw && TH.opts.redraw(); return; }
  const th = T[id], site = TH_SITE[id], r = document.documentElement;
  r.classList.add('themed'); r.dataset.theme = id;
  r.style.setProperty('--panel', site.panel); r.style.setProperty('--panel2', site.panel.replace(/[\d.]+\)$/, '.92)')); r.style.setProperty('--line', site.line);
  r.style.setProperty('--th-top', site.top); r.style.setProperty('--th-base', site.base);
  const bg = thLayer('th-bg', -2); bg.style.background = th.bg;
  const forest = id === 'forest', temple = id === 'temple';
  if (forest) { r.classList.add('th-forest'); forestBuild(bg); }
  else if (temple) { r.classList.add('th-temple'); templeBuild(bg); }
  else {
    gid = 0; const svg = document.createElementNS(NS, 'svg'); svg.setAttribute('viewBox', '0 0 1200 750'); svg.setAttribute('preserveAspectRatio', 'xMidYMid slice'); svg.classList.add('th-svg');
    bg.append(svg); th.scene(svg); th.back(svg); (TH_FRONT[id] || th.front)(svg);
  }
  // board look
  if (THEME_SET.board === 'theme') {
    if (forest) { r.classList.add('th-slice-on'); r.style.setProperty('--lt', FOREST.lt); r.style.setProperty('--dk', FOREST.dk); }
    else if (temple) r.classList.add('th-stone');
    else {
      r.style.setProperty('--lt', th.light); r.style.setProperty('--dk', th.dark);
      r.style.setProperty('--th-tex', th.tex); r.style.setProperty('--th-texop', th.texop); r.style.setProperty('--th-blend', th.blend || 'multiply');
      r.style.setProperty('--th-frame', (th.frame.match(/#[0-9a-f]{6}/i) || ['#3a2818'])[0]);
    }
  }
  themeBoard();
  // particles: far ones behind the page, near ones in front (faded over the board)
  const far = document.createElement('canvas'); far.className = 'th-canvas'; bg.append(far);
  const near = thLayer('th-near', 60); const nc = document.createElement('canvas'); nc.className = 'th-canvas'; near.append(nc);
  TH.cx = far.getContext('2d'); TH.cx2 = nc.getContext('2d'); TH.cv = [far, nc];
  thResize(); thParticles(temple ? 'petals' : th.particles); if (temple) templeExtras();
  TH.raf = requestAnimationFrame(thTick); thParallax();
  TH.opts.redraw && TH.opts.redraw();
}
const TH_FRONT = {   // drop concept decorations that sat on the concept's fixed panels
  snow: s => { icicles(s, 0, 0, 1200); const g = el('g', {class: 'sway'}, s); el('path', {d: 'M1200 60 C 1120 90 1060 80 1000 120', stroke: '#4a3524', 'stroke-width': 6, fill: 'none'}, g); for (let i = 0; i < 22; i++) { const x = 1190 - i * 9, y = 64 + i * 2.5; el('line', {x1: x, y1: y, x2: x - 14, y2: y + 22, stroke: '#2f5a3c', 'stroke-width': 3}, g); el('line', {x1: x, y1: y, x2: x + 6, y2: y + 24, stroke: '#2f5a3c', 'stroke-width': 3}, g); } },
  ocean: s => { shell(s, 90, 700, 1, -20); shell(s, 1150, 690, .8, 15); star(s, 1060, 720, 26, 12); star(s, 40, 640, 22, -20, '#f2a03d'); },
};
function forestBuild(bg) {
  const useVideo = THEME_SET.video && !smallScreen();
  const wrap = document.createElement('div'); wrap.className = 'th-vid'; bg.append(wrap);
  const mk = () => { const v = document.createElement('video'); v.muted = true; v.playsInline = true; v.setAttribute('playsinline', ''); v.setAttribute('muted', ''); v.preload = 'auto'; wrap.append(v); return v; };
  const A = mk(), B = mk(); B.style.opacity = 0; TH.vids = [A, B]; TH.front = 0; TH.vi = 0; TH.vq = FOREST.videos;
  const first = FOREST.videos[0]; A.poster = TH_DIR + 'forest/' + first + '.jpg';
  if (useVideo) { A.src = TH_DIR + 'forest/' + first + '.mp4'; A.loop = true; A.play().catch(() => {}); thArm(A); }
  else wrap.style.background = `center/cover url(${TH_DIR}forest/${first}.jpg)`;
  const dim = document.createElement('div'); dim.className = 'th-dim'; bg.append(dim);
  const back = document.createElement('div'); back.className = 'th-cuts th-back'; bg.append(back);
  FOREST.back.forEach(([f, c, st]) => { const i = new Image(); i.src = TH_DIR + 'forest/cut/' + f + '.webp'; i.alt = ''; i.className = c; i.style.cssText = st; back.append(i); });
  const front = thLayer('th-front', 50); front.classList.add('th-cuts');
  FOREST.front.forEach(([f, c, st]) => { const i = new Image(); i.src = TH_DIR + 'forest/cut/' + f + '.webp'; i.alt = ''; i.className = c; i.style.cssText = st; front.append(i); });
}
function templeBuild(bg) {
  const pl = document.createElement('div'); pl.className = 'th-plate'; bg.append(pl); TH.plate = pl;
  const img = (f, cls, st, par = pl) => { const i = new Image(); i.src = TH_DIR + 'temple/' + f; i.alt = ''; i.decoding = 'async'; if (cls) i.className = cls; if (st) i.style.cssText = st; par.append(i); return i; };
  TH.far = img('far.webp', 'tp-far'); TH.mid = img('mid.webp', 'tp-mid');
  const rays = document.createElement('div'); rays.className = 'tp-rays'; rays.innerHTML = '<i></i><i></i><i></i><i></i>'; pl.append(rays);
  TH.top = document.createElement('div'); TH.top.className = 'tp-top'; pl.append(TH.top);
  TH.bells = TEMPLE.bells.map(([x, w], i) => img('bell' + i + '.webp', 'tp-bell', `left:${x}px;width:${w}px;animation-delay:${-i * 1.7}s;animation-duration:${3.4 + i * .5}s`, TH.top));
  img('garland.webp', 'tp-gar', '', TH.top);
  const front = thLayer('th-front', 50); front.classList.add('tp-front');
  ['l', 'r'].forEach(sd => img('pillar.webp', 'tp-pillar tp-' + sd, '', front));
}
// carved frame around the board: a 9-slice border image, thinner when there is little room
function templeFrame() {
  const st = document.querySelector('.bstage'), b = document.getElementById('board'); if (!st || !b) return;
  let f = st.querySelector('.th-frame'); if (!f) { f = document.createElement('div'); f.className = 'th-frame'; st.prepend(f); }
  const bw = b.offsetWidth, R = b.getBoundingClientRect(), room = Math.min(R.left, innerWidth - R.right);
  const side = document.querySelector('.side, aside'), SR = side && side.getBoundingClientRect(), gapR = SR && SR.left > R.right ? SR.left - R.right : room;
  const fw = Math.max(10, Math.min(bw * .085, room - 4, gapR + 30));
  f.style.cssText = `left:${b.offsetLeft - fw}px;top:${b.offsetTop - fw}px;width:${bw + 2 * fw}px;height:${b.offsetHeight + 2 * fw}px;border-width:${fw}px`;
  if (!TH.ro && window.ResizeObserver) { TH.ro = new ResizeObserver(() => { if (document.documentElement.classList.contains('th-stone')) templeFrame(); }); }
  if (TH.ro && TH.roEl !== b) { TH.ro.disconnect(); TH.ro.observe(b); TH.roEl = b; }
}
// crossfade to the next clip near the end of a loop, after at least 12 s
function thArm(v) {
  v.loop = true; v._t0 = performance.now(); v._x = 0;
  v.ontimeupdate = () => {
    if (v._x || !v.duration || v.currentTime < v.duration - 1.5 || performance.now() - v._t0 < 12000 || document.hidden) return;
    v._x = 1; const o = TH.vids[1 - TH.front]; TH.vi = (TH.vi + 1) % TH.vq.length;
    o.src = TH_DIR + 'forest/' + TH.vq[TH.vi] + '.mp4'; o.currentTime = 0; o.play().catch(() => {});
    o.style.opacity = 1; v.style.opacity = 0; TH.front = 1 - TH.front; thArm(o);
    setTimeout(() => { v.pause(); v.ontimeupdate = null; }, 1600);
  };
}
// put the log slice under the board (Forest) and tag the board for the theme look
function themeBoard() {
  document.querySelectorAll('.th-slice,.th-frame').forEach(e => e.remove());
  const stage = document.querySelector('.bstage');
  if (stage && document.documentElement.classList.contains('th-stone')) { templeFrame(); return; }
  if (!stage || !document.documentElement.classList.contains('th-slice-on')) return;
  const i = new Image(); i.src = TH_DIR + 'forest/cut/slice2-moss.webp'; i.alt = ''; i.className = 'th-slice'; stage.prepend(i);
}
function placeFront() {
  const f = document.getElementById('th-front'); if (!f) return;
  const m = document.querySelector('main'), r = m && m.getBoundingClientRect();
  const margin = r ? Math.min(r.left, innerWidth - r.right) : 0, over = margin >= 150 && innerWidth >= 1200;
  f.style.zIndex = over ? 50 : -1;
  if (f.classList.contains('tp-front')) {
    const ph = innerHeight * 1.1, pw = ph * 754 / 1912, show = over ? Math.min(pw * .8, margin + 24) : Math.min(pw * .5, innerWidth * .14);
    f.querySelectorAll('img').forEach(i => { i.style.height = ph + 'px'; i.style[i.classList.contains('tp-l') ? 'left' : 'right'] = (show - pw) + 'px'; });
    return;
  }
  f.querySelectorAll('img').forEach(i => { i.style.maxWidth = over ? (margin + 24) + 'px' : ''; });
}
function thResize() {
  if (!TH.cv) return; const dpr = Math.min(2, devicePixelRatio || 1);
  TH.cv.forEach(c => { c.width = innerWidth * dpr; c.height = innerHeight * dpr; });
  TH.fit = sliceFit(); TH.dpr = dpr; placeFront();
  if (TH.plate) { const sc = TH.fit.s * 1.08; TH.fit = {s: sc, x: (innerWidth - 1200 * sc) / 2, y: (innerHeight - 750 * sc) / 2}; }
  if (TH.plate) { const k = TH.fit.s / 2; TH.plate.style.transform = `translate(${TH.fit.x}px,${TH.fit.y}px) scale(${k})`; }
  if (document.documentElement.classList.contains('th-stone')) templeFrame();
}
// ---- particles (virtual 1200x750 space, drawn with the slice transform)
const LEAF_IMG = [0, 1, 2, 3, 4, 5].map(i => { const im = new Image(); im.src = TH_DIR + 'forest/cut/leaf-' + i + '.png'; return im; });
const PETAL_IMG = [0, 1, 2, 3, 4, 5, 6].map(i => { const im = new Image(); im.src = TH_DIR + 'temple/petal-' + i + '.png'; return im; });
const TH_COUNT = {petals: 55, leaves: 70, rain: 240, storm: 380, embers: 90, snow: 200, drops: 14, shimmer: 26, smoke: 70, mist: 50, fireflies: 45};
function thSpawn(m, init) {
  const W = 1200, H = 750, y = init ? Math.random() * H : -20, d = Math.random() ** 1.8;
  switch (m) {
    case 'leaves': return {k: Math.random() * 6 | 0, x: Math.random() * W - 60, y, vx: .2 + d * .9 + Math.random() * .3, vy: .45 + d * 1.3 + Math.random() * .4, r: Math.random() * 6, vr: (Math.random() - .5) * (.03 + d * .06), s: 5 + d * 17, a: .55 + d * .45, near: d > .5, ph: Math.random() * 6};
    case 'petals': return {k: Math.random() < .15 ? -1 : Math.random() * 7 | 0, x: Math.random() * W - 40, y, vx: .1 + Math.random() * .35 + d * .3, vy: .35 + d * .8 + Math.random() * .25, r: Math.random() * 6, vr: (Math.random() - .5) * (.03 + d * .05), s: 4 + d * 9, a: .75 + d * .25, near: d > .55, ph: Math.random() * 6, land: 540 + Math.random() * 205, st: 0};
    case 'snow': return {x: Math.random() * W, y, vx: (Math.random() - .5) * .4, vy: .5 + d * 1.6, s: 1.2 + d * 4, near: d > .6, ph: Math.random() * 6};
    case 'embers': return {x: 200 + Math.random() * 800, y: init ? Math.random() * H : H + 10, vx: (Math.random() - .5) * .6, vy: -(.8 + Math.random() * 1.6), s: 1 + d * 3, near: d > .6, life: 0, max: 200 + Math.random() * 200, ph: Math.random() * 6};
    case 'rain': return {x: Math.random() * W, y, vx: -1, vy: 14 + Math.random() * 6, l: 14 + Math.random() * 10};
    case 'storm': return {x: Math.random() * W * 1.2, y, vx: -4, vy: 20 + Math.random() * 8, l: 20 + Math.random() * 14};
    case 'drops': { const tips = [60, 170, 260, 420, 530, 690, 780, 930, 1040, 1150]; return {x: tips[Math.random() * tips.length | 0], y: 90, vy: 0, s: 2.5, land: 690 + Math.random() * 40, ring: 0, wait: init ? Math.random() * 120 : Math.random() * 80}; }
    case 'shimmer': return {x: Math.random() * W, y: Math.random() * H, s: 20 + Math.random() * 60, ph: Math.random() * 6, v: .2 + Math.random() * .4};
    case 'smoke': return {x: 1154 + (Math.random() - .5) * 6, y: init ? 600 - Math.random() * 500 : 600, vy: -(.5 + Math.random() * .4), s: 4, life: 0, max: 600, ph: Math.random() * 6, petal: Math.random() < .25};
    case 'mist': return {x: Math.random() * W, y: init ? Math.random() * H : H + 20, vy: -(.2 + Math.random() * .5), s: 2 + Math.random() * 4, ph: Math.random() * 6};
    case 'fireflies': return {x: Math.random() * W, y: 200 + Math.random() * 550, ph: Math.random() * 6, v: .4 + Math.random() * .6, a: Math.random() * 6.3, s: 2 + Math.random() * 2};
  }
}
function thParticles(m) { TH.mode = m; TH.P = []; const n = Math.round(TH_COUNT[m] * (smallScreen() ? .5 : 1)); for (let i = 0; i < n; i++) TH.P.push(thSpawn(m, true)); }
function thTick(t) {
  TH.raf = requestAnimationFrame(thTick);
  if (document.hidden || !TH.cx) return;
  const {s, x: ox, y: oy} = TH.fit, dpr = TH.dpr, mode = TH.mode;
  if (++TH.bt % 20 === 1) { const b = document.querySelector('main') || document.getElementById('board'); const R = b && b.getBoundingClientRect(); TH.brect = R && R.width ? [(R.left - ox) / s, (Math.max(0, R.top) - oy) / s, (R.right - ox) / s, (Math.min(innerHeight, R.bottom) - oy) / s] : null; }
  for (const c of [TH.cx, TH.cx2]) { c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, c.canvas.width, c.canvas.height); c.setTransform(s * dpr, 0, 0, s * dpr, ox * dpr, oy * dpr); }
  const B = TH.brect, onB = p => B && p.x > B[0] - 10 && p.x < B[2] + 10 && p.y > B[1] - 10 && p.y < B[3] + 10;
  const P = TH.P;
  for (let i = 0; i < P.length; i++) {
    const p = P[i], cx = p.near ? TH.cx2 : TH.cx, fade = p.near && onB(p) ? .28 : 1;
    switch (mode) {
      case 'leaves': {
        p.ph += .03; p.x += p.vx + Math.sin(p.ph) * .8; p.y += p.vy; p.r += p.vr;
        const im = LEAF_IMG[p.k]; if (im.complete && im.naturalWidth) { cx.save(); cx.translate(p.x, p.y); cx.rotate(p.r); cx.scale(Math.cos(p.ph * 1.3), 1); cx.globalAlpha = p.a * fade; const w = p.s * 3.2, h = w * im.naturalHeight / im.naturalWidth; cx.drawImage(im, -w / 2, -h / 2, w, h); cx.restore(); }
        if (p.y > 780 || p.x > 1280) P[i] = thSpawn(mode); break;
      }
      case 'petals': {
        if (p.st > 0) p.st--; else { p.ph += .025; p.x += p.vx + Math.sin(p.ph) * .7; p.y += p.vy; p.r += p.vr; if (!p.near && p.y >= p.land && !onB(p)) p.st = 900; }
        drawPetal(cx, p, p.a * fade * (p.st > 0 ? Math.min(1, p.st / 180) : 1), p.st > 0);
        if (p.st === 1 || (!p.st && (p.y > 780 || p.x > 1260))) P[i] = thSpawn(mode); break;
      }
      case 'snow': p.ph += .02; p.x += p.vx + Math.sin(p.ph) * .5; p.y += p.vy; cx.globalAlpha = fade; cx.fillStyle = 'rgba(255,255,255,.92)'; cx.beginPath(); cx.arc(p.x, p.y, p.s, 0, 6.3); cx.fill(); cx.globalAlpha = 1; if (p.y > 770) P[i] = thSpawn(mode); break;
      case 'embers': { p.ph += .05; p.x += p.vx + Math.sin(p.ph) * .5; p.y += p.vy; p.life++; const a = Math.max(0, 1 - p.life / p.max) * fade; cx.fillStyle = `rgba(255,${150 + Math.random() * 80 | 0},60,${a})`; cx.shadowColor = '#ff7a2f'; cx.shadowBlur = 8; cx.beginPath(); cx.arc(p.x, p.y, p.s, 0, 6.3); cx.fill(); cx.shadowBlur = 0; if (p.life > p.max || p.y < -10) P[i] = thSpawn(mode); break; }
      case 'rain': case 'storm': p.x += p.vx; p.y += p.vy; cx.strokeStyle = mode === 'rain' ? 'rgba(210,230,245,.45)' : 'rgba(190,190,230,.5)'; cx.lineWidth = 1.2; cx.beginPath(); cx.moveTo(p.x, p.y); cx.lineTo(p.x + p.vx * 1.2, p.y + p.l); cx.stroke(); if (p.y > 760) P[i] = thSpawn(mode); break;
      case 'drops': if (p.wait > 0) { p.wait--; break; } if (!p.ring) { p.vy += .35; p.y += p.vy; cx.fillStyle = 'rgba(190,230,255,.9)'; cx.beginPath(); cx.ellipse(p.x, p.y, p.s, p.s * 1.6, 0, 0, 6.3); cx.fill(); if (p.y >= p.land) p.ring = 1; } else { p.ring += 1.2; cx.strokeStyle = `rgba(190,230,255,${Math.max(0, 1 - p.ring / 40)})`; cx.lineWidth = 1.5; cx.beginPath(); cx.ellipse(p.x, p.land, p.ring, p.ring * .35, 0, 0, 6.3); cx.stroke(); if (p.ring > 40) P[i] = thSpawn(mode); } break;
      case 'shimmer': { p.ph += .02 * p.v; p.x += p.v; const g = cx.createRadialGradient(p.x, p.y, 0, p.x, p.y, p.s); g.addColorStop(0, `rgba(220,255,250,${.08 + .06 * Math.sin(p.ph)})`); g.addColorStop(1, 'rgba(220,255,250,0)'); cx.fillStyle = g; cx.beginPath(); cx.arc(p.x, p.y, p.s, 0, 6.3); cx.fill(); if (p.x > 1260) p.x = -60; break; }
      case 'smoke': p.ph += .02; p.life++; p.y += p.vy; p.x += Math.sin(p.ph) * .6; p.s += .04; if (p.petal) { p.x -= .6; p.y -= p.vy * 2.2; cx.fillStyle = 'rgba(246,166,193,.85)'; cx.beginPath(); cx.ellipse(p.x - (p.life * .5) % 600, p.y, 4, 2.5, p.ph, 0, 6.3); cx.fill(); } else { cx.fillStyle = `rgba(255,250,240,${.12 * (1 - p.life / p.max)})`; cx.beginPath(); cx.arc(p.x, p.y, p.s, 0, 6.3); cx.fill(); } if (p.life > p.max || p.y < -20 || p.y > 770) P[i] = thSpawn(mode); break;
      case 'mist': p.ph += .02; p.y += p.vy; p.x += Math.sin(p.ph) * .4; cx.strokeStyle = 'rgba(255,255,255,.5)'; cx.beginPath(); cx.arc(p.x, p.y, p.s, 0, 6.3); cx.stroke(); if (p.y < -10) P[i] = thSpawn(mode); break;
      case 'fireflies': { p.ph += .04; p.a += (Math.random() - .5) * .2; p.x += Math.cos(p.a) * p.v; p.y += Math.sin(p.a) * p.v; const al = .5 + .5 * Math.sin(p.ph); cx.fillStyle = `rgba(255,240,140,${al})`; cx.shadowColor = '#ffe58a'; cx.shadowBlur = 14; cx.beginPath(); cx.arc(p.x, p.y, p.s, 0, 6.3); cx.fill(); cx.shadowBlur = 0; if (p.x < 0 || p.x > 1200 || p.y < 100 || p.y > 750) p.a += 3.14; break; }
    }
  }
  const cx = TH.cx;
  if (mode === 'fireflies') for (let i = 0; i < 40; i++) { const x = (i * 277) % 1200, y = (i * 131) % 260; cx.fillStyle = `rgba(255,255,255,${.4 + .4 * Math.sin(t / 600 + i)})`; cx.fillRect(x, y, 1.6, 1.6); }
  if (TH.id === 'temple' && TH.plate) templeTick(t);
  if (mode === 'storm' && !reduced()) { if (Math.random() < .004) TH.flash = 1; if (TH.flash > 0) { cx.fillStyle = `rgba(220,220,255,${TH.flash * .45})`; cx.fillRect(-2000, -2000, 6000, 6000); TH.flash -= .06; } }
}
// gentle depth: layers drift with the mouse, and the scene scrolls slower than the page
const PX = {dx: 0, dy: 0};
function thParallax() {
  if (!document.documentElement.classList.contains('themed')) return;
  const red = reduced(), dx = red ? 0 : PX.dx, dy = red ? 0 : PX.dy, sy = red ? 0 : scrollY;
  const v = document.querySelector('#th-bg .th-vid'), b = document.querySelector('#th-bg .th-back'), f = document.getElementById('th-front');
  if (v) v.style.transform = `scale(1.06) translate(${-dx * 10}px,${-dy * 6}px)`;
  if (b) b.style.transform = `translate(${-dx * 16}px,${-dy * 8}px)`;
  if (f) f.style.transform = `translate(${-dx * 28}px,${-dy * 14 - Math.min(sy * .1, 60)}px)`;
  if (TH.plate && TH.fit) {
    const k = 2 / TH.fit.s, cap = innerHeight * .035, mx = -dx * 14, my = -dy * 7 - Math.min(sy * .05, cap);
    TH.far.style.transform = `translate(${-dx * 6 * k}px,${(-dy * 3 - Math.min(sy * .02, cap)) * k}px)`;
    TH.mid.style.transform = `translate(${mx * k}px,${my * k}px)`;
    TH.top.style.transform = `translate(${-dx * 20 * k}px,${(-dy * 10 - Math.min(sy * .08, cap)) * k}px)`;
    if (TH.cv) TH.cv[0].style.transform = `translate(${mx}px,${my}px)`;
  }
}
addEventListener('pointermove', e => { PX.dx = e.clientX / innerWidth - .5; PX.dy = e.clientY / innerHeight - .5; thParallax(); }, {passive: true});
addEventListener('scroll', thParallax, {passive: true});
// ---- Temple: petals, diya glow, incense, dust in the sun rays, birds, bursts, bells
function drawPetal(cx, p, al, flat) {
  cx.save(); cx.translate(p.x, p.y); cx.rotate(p.r); cx.scale(flat ? 1 : Math.cos(p.ph * 1.3), flat ? .5 : 1); cx.globalAlpha = al; const w = p.s * 2.6;
  if (p.k < 0) { const g = cx.createRadialGradient(0, 0, 0, 0, 0, w * .5); g.addColorStop(0, '#fffdf4'); g.addColorStop(1, '#e6dec6'); cx.fillStyle = g; cx.beginPath(); cx.ellipse(0, 0, w * .5, w * .22, 0, 0, 6.3); cx.fill(); }
  else { const im = PETAL_IMG[p.k]; if (im.complete && im.naturalWidth) { const h = w * im.naturalHeight / im.naturalWidth; cx.drawImage(im, -w / 2, -h / 2, w, h); } }
  cx.restore();
}
function templeExtras() {
  TH.smoke = []; TH.birds = []; TH.burst = []; TH.nextBirds = performance.now() + 15000 + Math.random() * 15000;
  TH.dust = Array.from({length: smallScreen() ? 14 : 34}, () => ({x: 80 + Math.random() * 600, y: Math.random() * 500, vx: .08 + Math.random() * .12, vy: .05 + Math.random() * .1, s: .8 + Math.random() * 1.4, ph: Math.random() * 6}));
}
function templeTick(t) {
  const cx = TH.cx, cx2 = TH.cx2, red = reduced();
  cx.save(); cx.globalCompositeOperation = 'lighter';
  TEMPLE.diyas.forEach(([x, y], i) => {
    const f = .78 + .15 * Math.sin(t / 90 + i * 2) + .07 * Math.sin(t / 37 + i * 5), r = 36 * f, g = cx.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, `rgba(255,196,100,${.5 * f})`); g.addColorStop(.45, `rgba(255,140,40,${.18 * f})`); g.addColorStop(1, 'rgba(255,120,30,0)'); cx.fillStyle = g; cx.beginPath(); cx.arc(x, y, r, 0, 6.3); cx.fill();
  });
  cx.restore();
  if (!smallScreen()) {
    if (TH.smoke.length < 70 && Math.random() < .3) { const [x, y] = TEMPLE.diyas[Math.random() * 4 | 0]; TH.smoke.push({x: x + 4, y: y - 8, vy: -(.22 + Math.random() * .18), s: 1.4, life: 0, max: 380 + Math.random() * 220, ph: Math.random() * 6}); }
    for (let i = TH.smoke.length - 1; i >= 0; i--) { const q = TH.smoke[i]; q.life++; q.ph += .015; q.y += q.vy; q.x += Math.sin(q.ph) * .35 + .07; q.s += .035; cx.fillStyle = `rgba(250,244,232,${.09 * Math.sin(Math.PI * q.life / q.max)})`; cx.beginPath(); cx.arc(q.x, q.y, q.s, 0, 6.3); cx.fill(); if (q.life > q.max) TH.smoke.splice(i, 1); }
  }
  TH.dust.forEach(m => { m.ph += .01; m.x += m.vx + Math.sin(m.ph) * .15; m.y += m.vy; if (m.y > 520 || m.x > 760) { m.x = 60 + Math.random() * 480; m.y = -10 + Math.random() * 80; } cx.fillStyle = `rgba(255,236,190,${.2 + .35 * Math.abs(Math.sin(m.ph * 3))})`; cx.fillRect(m.x, m.y, m.s, m.s); });
  if (!red) {
    if (t > TH.nextBirds) { const n = 5 + Math.random() * 5 | 0, y = 45 + Math.random() * 90, dir = Math.random() < .5 ? 1 : -1; for (let i = 0; i < n; i++) TH.birds.push({x: dir > 0 ? -30 - i * 16 - Math.random() * 18 : 1230 + i * 16 + Math.random() * 18, y: y + (i % 2 ? 1 : -1) * Math.ceil(i / 2) * 6 + Math.random() * 5, v: dir * (1.05 + Math.random() * .2), ph: Math.random() * 6, s: 5 + Math.random() * 3}); TH.nextBirds = t + 45000 + Math.random() * 35000; }
    cx.strokeStyle = 'rgba(70,40,30,.55)'; cx.lineWidth = 1.4;
    for (let i = TH.birds.length - 1; i >= 0; i--) { const b = TH.birds[i]; b.x += b.v; b.ph += .25; const w = Math.sin(b.ph) * b.s * .6; cx.beginPath(); cx.moveTo(b.x - b.s, b.y - w); cx.quadraticCurveTo(b.x - b.s * .4, b.y - w * .2, b.x, b.y); cx.quadraticCurveTo(b.x + b.s * .4, b.y - w * .2, b.x + b.s, b.y - w); cx.stroke(); if (b.x < -80 || b.x > 1280) TH.birds.splice(i, 1); }
  }
  for (let i = TH.burst.length - 1; i >= 0; i--) {
    const p = TH.burst[i]; p.life--; p.r += p.vr;
    if (p.fall) { p.ph += .03; p.x += p.vx + Math.sin(p.ph) * .7; p.y += p.vy; } else { p.vy += .05; p.vx *= .99; p.x += p.vx; p.y += p.vy; p.ph += .05; }
    drawPetal(cx2, p, Math.min(1, p.life / 40), false); if (p.life <= 0 || p.y > 790) TH.burst.splice(i, 1);
  }
}
function templeBell(big) {
  if (typeof FX === 'undefined' || !FX.sound || typeof sfxCtx !== 'function') return;
  const a = sfxCtx(); if (!a || !SFX.master) return; const t = a.currentTime, f = big ? 660 : 990, v = big ? .1 : .035, d = big ? 3 : 1.6;
  [[1, 1], [2.01, .5], [2.76, .32], [5.4, .14]].forEach(([m, g]) => { const o = a.createOscillator(), gn = a.createGain(); o.frequency.value = f * m; gn.gain.setValueAtTime(0, t); gn.gain.linearRampToValueAtTime(v * g, t + .006); gn.gain.exponentialRampToValueAtTime(.0001, t + d / Math.pow(m, .4)); o.connect(gn).connect(SFX.master); o.start(t); o.stop(t + d + .1); });
}
function themeMove(o = {}) {
  if (TH.id !== 'temple' || !TH.plate) return;
  const big = !!(o.cap || o.check); templeBell(big);
  (TH.bells || []).forEach((b, i) => { if (big || i < 2) { b.classList.remove('tp-ring'); void b.offsetWidth; b.classList.add('tp-ring'); } });
  if (o.cap && !reduced() && TH.fit) {
    const bd = document.getElementById('board'); if (!bd) return; const R = bd.getBoundingClientRect(), {s, x: ox, y: oy} = TH.fit;
    const X = (R.left + (o.col + .5) * R.width / 8 - ox) / s, Y = (R.top + (o.row + .5) * R.height / 8 - oy) / s;
    for (let i = 0; i < 12; i++) TH.burst.push({k: Math.random() * 7 | 0, x: X, y: Y, vx: (Math.random() - .5) * 3, vy: -1 - Math.random() * 2.2, r: Math.random() * 6, vr: (Math.random() - .5) * .2, s: 4 + Math.random() * 5, ph: Math.random() * 6, life: 90 + Math.random() * 40});
  }
}
function themeGameEnd() {
  if (TH.id !== 'temple' || !TH.plate) return;
  if (!reduced()) for (let i = 0; i < 140; i++) TH.burst.push({fall: 1, k: Math.random() < .15 ? -1 : Math.random() * 7 | 0, x: Math.random() * 1200, y: -20 - Math.random() * 500, vx: (Math.random() - .5) * .8, vy: .7 + Math.random() * 1.1, r: Math.random() * 6, vr: (Math.random() - .5) * .08, s: 5 + Math.random() * 8, ph: Math.random() * 6, life: 700});
  templeBell(true); (TH.bells || []).forEach(b => { b.classList.remove('tp-ring'); void b.offsetWidth; b.classList.add('tp-ring'); });
  const st = document.querySelector('.bstage'); if (st) { st.classList.add('th-reveal'); setTimeout(() => st.classList.remove('th-reveal'), 4500); }
}
addEventListener('resize', () => { if (TH.cv) thResize(); });
document.addEventListener('visibilitychange', () => { (TH.vids || []).forEach((v, i) => { if (document.hidden) v.pause(); else if (i === TH.front && v.src) v.play().catch(() => {}); }); });

// ---- public hooks used by the game pages and the music panel
function themeAttach(game, opts = {}) { TH.game = game; TH.opts = opts; if (opts.pieces) PIECE_OBJ = opts.pieces; themeBuild(); }
function themeDetach() { TH.game = null; TH.opts = {}; themeClear(); applyPieces(); }
function themeChanged() { if (TH.game) themeBuild(); }
function themeRefreshBoard() { if (TH.game) themeBoard(); }
function themePanel(game) {
  const el2 = document.createElement('div'); el2.className = 'tpanel';
  const ps = Object.entries(PIECE_SETS).map(([k, n]) => `<option value="${k}" ${THEME_SET.pieces === k ? 'selected' : ''}>${n}</option>`).join('');
  const dk = Object.entries(ANIMAL_DARK).map(([k, n]) => `<option value="${k}" ${THEME_SET.dark === k ? 'selected' : ''}>${n}</option>`).join('');
  el2.innerHTML = `<b class="ttl">Look</b>
    <label class="mrow"><input type="checkbox" class="tscene" ${THEME_SET.scene ? 'checked' : ''}> Scene follows the sound theme</label>
    <label class="mrow"><input type="checkbox" class="tvideo" ${THEME_SET.video ? 'checked' : ''}> Background video (Forest)</label>
    <label class="mrow">Pieces <select class="tpieces" aria-label="Piece set"><option value="auto" ${THEME_SET.pieces === 'auto' ? 'selected' : ''}>Theme's own</option>${ps}</select></label>
    <label class="mrow">Dark animals <select class="tdark" aria-label="Dark piece colour">${dk}</select></label>
    <label class="mrow">Board <select class="tboard" aria-label="Board design"><option value="theme" ${THEME_SET.board === 'theme' ? 'selected' : ''}>Theme board</option><option value="classic" ${THEME_SET.board === 'classic' ? 'selected' : ''}>Classic board</option></select></label>`;
  const set = (k, v) => { THEME_SET[k] = v; saveThemeSet(); themeChanged(); };
  el2.querySelector('.tscene').onchange = e => set('scene', e.target.checked);
  el2.querySelector('.tvideo').onchange = e => set('video', e.target.checked);
  el2.querySelector('.tpieces').onchange = e => set('pieces', e.target.value);
  el2.querySelector('.tdark').onchange = e => set('dark', e.target.value);
  el2.querySelector('.tboard').onchange = e => set('board', e.target.value);
  return el2;
}

(() => { const st = document.createElement('style'); st.textContent = '@keyframes flick{0%{transform:scaleY(1) translateY(0)}50%{transform:scaleY(1.12) translateY(-2px)}100%{transform:scaleY(.94) translateY(1px)}}\n.flk{transform-box:fill-box;transform-origin:50% 100%;animation:flick .35s ease-in-out infinite alternate}\n@keyframes sway{from{transform:rotate(-2deg)}to{transform:rotate(2deg)}}\n.sway{transform-box:fill-box;transform-origin:50% 0;animation:sway 3s ease-in-out infinite alternate}\n@keyframes swayb{from{transform:rotate(-3deg)}to{transform:rotate(3deg)}}\n.swayb{transform-box:fill-box;transform-origin:50% 100%;animation:swayb 2.6s ease-in-out infinite alternate}\n@keyframes drift{from{transform:translateX(0)}to{transform:translateX(-1200px)}}\n.roll{animation:drift 18s linear infinite}.roll2{animation:drift 11s linear infinite reverse}.roll3{animation:drift 26s linear infinite}\n@keyframes cloudmove{from{transform:translateX(-200px)}to{transform:translateX(200px)}}\n.cmove{animation:cloudmove 22s ease-in-out infinite alternate}\n@keyframes raysh{0%,100%{opacity:.04}50%{opacity:.12}}.rays polygon{animation:raysh 5s ease-in-out infinite}\n@keyframes glow{0%,100%{opacity:.45}50%{opacity:.7}}.glow{animation:glow 6s ease-in-out infinite}\n@keyframes flut{0%,100%{transform:skewY(0)}50%{transform:skewY(8deg)}}.flut{transform-box:fill-box;transform-origin:0 0;animation:flut 1.6s ease-in-out infinite}\n@keyframes slide{0%{transform:translateY(0);opacity:0}10%{opacity:1}90%{opacity:1}100%{transform:translateY(140px);opacity:0}}\n.slidedrop{animation:slide 5s ease-in infinite}\n\nhtml.themed{background:var(--th-base)}html.themed body{background:transparent}\n.th-layer{position:fixed;inset:0;pointer-events:none;overflow:hidden}\n.th-svg,.th-canvas{position:absolute;inset:0;width:100%;height:100%}\n.th-vid{position:absolute;inset:-3%;transition:transform .6s ease-out}\n.th-vid video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;transition:opacity 1.4s}\n.th-dim{position:absolute;inset:0;background:radial-gradient(ellipse at 50% 45%,rgba(10,18,8,.28),rgba(10,18,8,.62))}\n.th-cuts img{position:absolute;pointer-events:none;filter:drop-shadow(0 10px 12px rgba(0,0,0,.45))}\n.th-back{position:absolute;inset:0;transition:transform .6s ease-out}.th-back img{filter:blur(1.2px) brightness(.72)}\n#th-front{transition:transform .6s ease-out}\n\n@media(max-width:700px){#th-front,.th-back{opacity:.7}}\n@keyframes swl{from{transform:rotate(-.8deg)}to{transform:rotate(.8deg)}}.swl{transform-origin:0 100%;animation:swl 7s ease-in-out infinite alternate}\n@keyframes swr{from{transform:rotate(.8deg)}to{transform:rotate(-.8deg)}}.swr{transform-origin:100% 60%;animation:swr 8s ease-in-out infinite alternate}\n@keyframes growl{from{transform:rotate(-2deg)}to{transform:rotate(1.5deg)}}.growl{transform-origin:0 100%;animation:growl 4.5s ease-in-out infinite alternate}\n@keyframes growr{from{transform:rotate(1.5deg)}to{transform:rotate(-2deg)}}.growr{transform-origin:100% 50%;animation:growr 5.5s ease-in-out infinite alternate}\n@keyframes growt{from{transform:rotate(-1.5deg)}to{transform:rotate(1.5deg)}}.growt{transform-origin:25% 100%;animation:growt 4s ease-in-out infinite alternate}.growb{transform-origin:40% 100%;animation:growt 5s ease-in-out infinite alternate}\n@media (prefers-reduced-motion:reduce){.flk,.sway,.swayb,.roll,.roll2,.roll3,.cmove,.glow,.flut,.slidedrop,.swl,.swr,.growl,.growr,.growt,.growb,.rays polygon{animation:none}}\nhtml.themed .top{background:var(--th-top);backdrop-filter:blur(6px);position:relative;z-index:55}\nhtml.themed .status{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:6px 10px}\nhtml.themed #board{box-shadow:0 0 0 6px var(--th-frame,#3a2818),0 18px 40px #0009}\nhtml.themed #board::before{content:"";position:absolute;inset:0;z-index:1;pointer-events:none;background:var(--th-tex,none);opacity:var(--th-texop,0);mix-blend-mode:var(--th-blend,normal);border-radius:inherit}\nhtml.th-slice-on,html.th-slice-on body{overflow-x:clip}\nhtml.th-slice-on .bstage{overflow:visible}\n.th-slice{position:absolute;left:50%;top:50%;width:184%;max-width:none;transform:translate(-50.55%,-49.1%);z-index:-1;pointer-events:none;filter:drop-shadow(0 18px 26px rgba(0,0,0,.6))}\nhtml.th-slice-on #board{box-shadow:none;border-radius:0;background:transparent}\nhtml.th-slice-on #board::before{display:none}\nhtml.th-slice-on .sq .co,html.th-slice-on .sq .cr{color:rgba(255,246,226,.92)!important;text-shadow:0 1px 2px #000b}\nhtml.th-slice-on .pbar,html.th-slice-on .side,html.th-slice-on .review,html.th-slice-on .evbar,html.th-slice-on .card,html.th-slice-on aside{position:relative;z-index:2}\nhtml.th-animal #board{overflow:visible}\nhtml.th-animal .sq img,html.th-sketch .sq img{filter:drop-shadow(1px 3px 2px #0007)}\nhtml.th-animal .sq img[src$="b.webp"]{left:-16%;width:132%;max-width:none}\nhtml.th-animal .sq .pc[src$="b.webp"]{width:122%;max-width:none}\n.tpanel{display:grid;gap:8px;border-top:1px solid #4a3626;padding-top:10px;margin-top:4px}.tpanel .ttl{font-size:13px;color:#f6c21c}\n.tpanel select{background:#1d130c;border:1px solid #4a3626;border-radius:8px;padding:5px 6px;color:inherit}\n.tpanel input[type=checkbox]{accent-color:#3fd57a;width:18px;height:18px}\n\n.th-plate{position:absolute;left:0;top:0;width:2400px;height:1500px;transform-origin:0 0}.th-plate>img,.tp-top{position:absolute;left:0;top:0;width:2400px;height:1500px;max-width:none}\n.tp-bell{position:absolute;top:-6px;height:auto;max-width:none;transform-origin:50% 0;animation:tpsw 3.6s ease-in-out infinite alternate}@keyframes tpsw{from{transform:rotate(-1.6deg)}to{transform:rotate(1.6deg)}}\n.tp-bell.tp-ring{animation:tpring 1.8s ease-out,tpsw 3.6s ease-in-out 1.8s infinite alternate}@keyframes tpring{0%{transform:rotate(0)}12%{transform:rotate(7deg)}32%{transform:rotate(-5deg)}52%{transform:rotate(3deg)}74%{transform:rotate(-1.5deg)}100%{transform:rotate(0)}}\n.tp-gar{position:absolute;left:0;top:-14px;width:2400px;height:auto;max-width:none}\n.tp-rays{position:absolute;left:-120px;top:-260px;width:1600px;height:1500px;mix-blend-mode:screen;pointer-events:none;transform:rotate(-26deg);transform-origin:0 0}.tp-rays i{position:absolute;top:0;height:100%;background:linear-gradient(180deg,rgba(255,228,165,.42),rgba(255,210,140,.14) 55%,transparent);filter:blur(22px);animation:tpray 11s ease-in-out infinite alternate}.tp-rays i:nth-child(1){left:420px;width:140px}.tp-rays i:nth-child(2){left:640px;width:70px;animation-delay:-4s}.tp-rays i:nth-child(3){left:800px;width:190px;animation-delay:-7s}.tp-rays i:nth-child(4){left:1100px;width:90px;animation-delay:-2s}@keyframes tpray{from{opacity:.3}to{opacity:1}}\n.tp-front img{position:absolute;bottom:-3vh;width:auto;max-width:none;filter:drop-shadow(0 10px 14px rgba(0,0,0,.5))}.tp-front .tp-r{transform:scaleX(-1)}\nhtml.th-stone,html.th-stone body{overflow-x:clip}html.th-stone .bstage{overflow:visible}\nhtml.th-stone #board{background:url(/static/theme/temple/board.webp) center/100% 100%;box-shadow:0 0 0 1px #3a1c14,0 14px 30px #0009;border-radius:0;z-index:1}html.th-stone #board::before{display:none}\nhtml.th-stone .sq.l,html.th-stone .sq.d{background-color:transparent}html.th-stone .sq .co,html.th-stone .sq .cr{color:rgba(255,246,226,.95)!important;text-shadow:0 1px 2px #000c}\n.th-frame{position:absolute;z-index:0;pointer-events:none;box-sizing:border-box;border-style:solid;border-color:transparent;border-image:url(/static/theme/temple/frame.webp) 196 stretch;filter:drop-shadow(0 10px 16px rgba(0,0,0,.45))}\nhtml.th-stone #board,html.th-stone .th-frame{transition:transform 1.2s ease,opacity 1.2s ease}.bstage.th-reveal #board,.bstage.th-reveal .th-frame{transform:translateY(5%) scale(.9);opacity:.1}\n@media (prefers-reduced-motion:reduce){.bstage.th-reveal #board,.bstage.th-reveal .th-frame{transform:none}}\nhtml.th-stone .pbar,html.th-stone .side,html.th-stone .review,html.th-stone .evbar,html.th-stone .card,html.th-stone aside{position:relative;z-index:2}'; document.head.append(st); })();
Object.assign(window, {themeAttach, themeDetach, themeChanged, themeRefreshBoard, themePanel, themeMove, themeGameEnd});
})();
