const $=s=>document.querySelector(s);
const SIM={
astar(el){let walls=new Set([16,28,40,52,53,54]),vis=new Set(),path=new Set();const start=36,goal=47;
el.innerHTML='<label><input type="checkbox" id="h" checked> Use the distance estimate</label><button id="run">Run</button><button id="clr">Clear walls</button><div class="cells" id="g"></div><p id="out">S is the start, G is the goal. Click a square to add or remove a wall.</p>';
const draw=()=>{$('#g').innerHTML=[...Array(96)].map((_,i)=>`<button aria-label="square ${i+1}" data-i="${i}" class="${walls.has(i)?'w':path.has(i)?'p':vis.has(i)?'v':''}">${i==start?'S':i==goal?'G':''}</button>`).join('')};
$('#g').onclick=e=>{const raw=e.target.dataset.i,i=+raw;if(raw!==undefined&&i!=start&&i!=goal){walls.has(i)?walls.delete(i):walls.add(i);vis.clear();path.clear();draw()}};
$('#clr').onclick=()=>{walls.clear();vis.clear();path.clear();draw()};
$('#run').onclick=()=>{vis=new Set();path=new Set();const h=i=>$('#h').checked?Math.abs((i%12)-(goal%12))+Math.abs((i/12|0)-(goal/12|0)):0,g={[start]:0},from={},open=[start];
while(open.length){open.sort((a,b)=>g[a]+h(a)-g[b]-h(b)||h(a)-h(b));const c=open.shift();if(vis.has(c))continue;vis.add(c);if(c==goal)break;
for(const n of [c-12,c+12,c%12?c-1:-1,c%12<11?c+1:-1])if(n>=0&&n<96&&!walls.has(n)&&(g[n]==null||g[c]+1<g[n])){g[n]=g[c]+1;from[n]=c;open.push(n)}}
const found=vis.has(goal);if(found)for(let c=goal;c!=null;c=from[c])path.add(c);draw();
$('#out').textContent=found?`Explored ${vis.size} squares. Path length: ${g[goal]} steps.`:`No path. Explored ${vis.size} reachable squares.`};draw()},
gradient(el){let x=-2,n=0;el.innerHTML='<label>Learning rate: <b id="rv">0.1</b><input type="range" id="r" min="0.01" max="1.1" step="0.01" value="0.1"></label><button id="st">Step</button><button id="rs">Reset</button><svg viewBox="-5 -5 170 110" id="s"></svg><p id="out"></p>';
const px=v=>(v+5)*10,py=v=>100-Math.min((v-3)**2,64)*1.5;
const draw=()=>{$('#s').innerHTML=`<polyline fill="none" stroke="currentColor" points="${[...Array(65)].map((_,i)=>{const v=-5+i/4;return px(v)+','+py(v)}).join(' ')}"/><circle cx="${px(Math.max(-5,Math.min(11,x)))}" cy="${py(x)}" r="4" fill="#e2a600"/>`;$('#out').textContent=`Step ${n}: x = ${x.toFixed(3)}, error = ${((x-3)**2).toFixed(3)}`+(Math.abs(x-3)>8?'. x is off the chart: the steps are diverging.':'')};
$('#r').oninput=e=>$('#rv').textContent=e.target.value;$('#st').onclick=()=>{x-=+$('#r').value*2*(x-3);n++;draw()};$('#rs').onclick=()=>{x=-2;n=0;draw()};draw()},
kmeans(el){const pts=[[20,20],[28,30],[15,35],[32,18],[75,25],[85,35],[70,38],[82,18],[45,75],[55,85],[60,70],[40,88]],col=['#2747d8','#d9480f','#08775c','#9c36b5'];let c,a,move;
el.innerHTML='<label>Groups (k) <select id="k"><option>2<option selected>3<option>4</select></label><button id="st">Step</button><button id="rs">New start</button><svg viewBox="0 0 100 100" id="s"></svg><p id="out"></p>';
const d=(p,q)=>(p[0]-q[0])**2+(p[1]-q[1])**2;
const draw=m=>{$('#s').innerHTML=pts.map((p,i)=>`<circle cx="${p[0]}" cy="${p[1]}" r="2.2" fill="${a[i]<0?'gray':col[a[i]]}"/>`).join('')+c.map((p,i)=>`<rect x="${p[0]-3}" y="${p[1]-3}" width="6" height="6" fill="${col[i]}" stroke="currentColor"/>`).join('');$('#out').textContent=m};
const reset=()=>{c=[...pts].sort(()=>Math.random()-.5).slice(0,+$('#k').value).map(p=>[...p]);a=pts.map(()=>-1);move=false;draw('Starting centres chosen. Press Step to assign points.')};
$('#st').onclick=()=>{let m;if(!move){const old=''+a;a=pts.map(p=>c.reduce((b,q,i)=>d(p,q)<d(p,c[b])?i:b,0));m=old==''+a?'Settled: no point changed group.':'Points assigned to the nearest centre.'}else{c=c.map((q,i)=>{const g=pts.filter((_,j)=>a[j]==i);return g.length?[0,1].map(k=>g.reduce((s,p)=>s+p[k],0)/g.length):q});m='Centres moved to their group averages.'}move=!move;draw(m+' Score: '+Math.round(pts.reduce((s,p,i)=>s+d(p,c[a[i]]),0)))};
$('#rs').onclick=$('#k').onchange=reset;reset()},
mean(el){el.innerHTML='<label>Numbers, separated by commas<input id="n" value="20, 22, 25, 27, 31"></label><button id="add">Add outlier (200)</button><button id="rs">Reset</button><p id="out"></p>';
const calc=()=>{const parts=$('#n').value.split(',').map(s=>s.trim()).filter(Boolean),v=parts.map(Number).sort((a,b)=>a-b);if(!v.length||v.some(x=>!Number.isFinite(x))){$('#out').textContent='Enter finite numbers separated by commas, such as 4, 8, 15.';return}const m=v.reduce((a,b)=>a+b)/v.length,i=v.length>>1,md=v.length%2?v[i]:(v[i-1]+v[i])/2;$('#out').textContent=`Sorted: ${v.join(', ')}. Mean = ${+m.toFixed(2)}. Median = ${md}. Gap = ${+Math.abs(m-md).toFixed(2)}.`};
$('#n').oninput=calc;$('#add').onclick=()=>{$('#n').value+=', 200';calc()};$('#rs').onclick=()=>{$('#n').value='20, 22, 25, 27, 31';calc()};calc()}};
