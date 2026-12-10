const $=s=>document.querySelector(s);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const S=(h,b)=>`<section><h2>${esc(h)}</h2>${b}</section>`,ul=a=>'<ul>'+a.map(x=>`<li>${x}</li>`).join('')+'</ul>';
const table=(headers,rows)=>`<div class="scroll"><table><tr>${headers.map(x=>`<th>${esc(x)}</th>`).join('')}</tr>${rows.map(row=>`<tr>${row.map(x=>`<td>${x}</td>`).join('')}</tr>`).join('')}</table></div>`;
const bubble=(who,text)=>`<p><b>${esc(who)}:</b> ${esc(text)}</p>`;
const LAB_CONTEXT={};

const V={
  home,
  concepts:()=>'<h1>Six concepts, three subjects</h1>'+Object.entries(CATS).map(([category,description])=>S(category,`<p>${esc(description)}</p>`+CONCEPTS.filter(c=>c[0]===category).map(c=>`<h3>${esc(c[1])}</h3><p>${esc(c[2])} ${c[3]?`<a href="#lab-${c[3]}">Open the lab</a>`:'(Reading only for now.)'}</p>`).join(''))).join(''),
  lab:id=>{const L=LABS[id];return `<h1>${esc(L.t)}</h1>${S('What is it?',esc(L.what))}${S('Why is it useful?',esc(L.why))}${S('How does it work?',esc(L.how))}${S('A real-world example',esc(L.ex))}${S('You will learn to',esc(L.goals))}${S('Predict before you run',L.predict.map(p=>`<label>${esc(p)}<input placeholder="My guess"></label>`).join(''))}${S('Experiment',`<ol>${L.steps.map(s=>`<li>${esc(s)}</li>`).join('')}</ol><div id="sim"></div>`)}${S('What to observe',esc(L.see))}<section><details><summary><h2 style="display:inline">Explain the results</h2></summary><p>${esc(L.explain)}</p></details></section>${S('Lab assistant hints','<p>Try a hint before checking the explanation.</p><button id="hint">Give me a hint</button><div id="hints" aria-live="polite"></div>')}${S('Knowledge check','<div id="quiz"><p>Check your understanding with questions from the server.</p><button id="start-lab-quiz">Start knowledge check</button><p id="quiz-status" role="status"></p></div>')}`},
  assistant:()=>`<h1>Lab assistant</h1><p><span class="tag">Ask for a hint or talk through a result from any lab.</span></p>${S('Try a question','<label>Lab<select id="assistant-lab">'+Object.entries(LABS).map(([id,l])=>`<option value="${id}">${esc(l.t)}</option>`).join('')+'</select></label><div id="chat" aria-live="polite"></div><label>Your question<input id="ask" placeholder="Why did my groups change?"></label><button id="send">Ask the lab assistant</button><p id="assistant-status" role="status"></p>')}`
};

function addQ(){
  const d=document.createElement('fieldset'),n='q'+Math.random().toString(36).slice(2);
  d.innerHTML=`<legend>Question</legend><label>Question text<input class="qt"></label>${[1,2,3,4].map(i=>`<label>Option ${i}<input class="op"></label><label><input type="radio" name="${n}" value="${i-1}"> Option ${i} is correct</label>`).join('')}<label>Marks<input type="number" class="qm" min="1" value="1"></label><label>Explanation shown after answering<input class="qe"></label><button type="button">Remove question</button>`;
  d.querySelector('button').onclick=()=>d.remove();$('#qs').append(d);
}
function gateLab(id){
  const user=AUTH.current(),row=document.createElement('div');row.id='lab-actions';$('#sim').after(row);
  if(user?.role==='teacher')row.innerHTML='<p>Experiment history is for student accounts. The simulation remains available.</p>';
  else {
    row.innerHTML='<button id="save-experiment">Save experiment</button><p id="save-status" role="status"></p>';
    $('#save-experiment').onclick=async()=>{
      const result=$('#out')?.textContent||'';if(!result)return $('#save-status').textContent='Run or change the experiment first, then save it.';
      const prediction=[...document.querySelectorAll('input[placeholder="My guess"]')].map(x=>x.value.trim()).filter(Boolean).join('; ');
      const draft={lab_id:id,result,prediction};
      if(!user){try{sessionStorage.setItem('ba_draft',JSON.stringify(draft))}catch{}ask(`lab-${id}`);return}
      if(user.role!=='student')return $('#save-status').textContent='Only student accounts can save experiment history.';
      const button=$('#save-experiment');button.disabled=true;button.textContent='Saving…';
      try{await Api.post('/experiments',draft);$('#save-status').textContent='Experiment saved to your learning history.';toast('Experiment saved.')}catch(e){$('#save-status').textContent=e.message}finally{button.disabled=false;button.textContent='Save experiment'};
    };
    try{const draft=JSON.parse(sessionStorage.getItem('ba_draft')||'null');if(user?.role==='student'&&draft?.lab_id===id){Api.post('/experiments',draft).then(()=>{sessionStorage.removeItem('ba_draft');toast('Your experiment was saved.');}).catch(e=>toast(e.message))}}catch{}
  }
  const quiz=$('#quiz');
  $('#start-lab-quiz').onclick=()=>{if(!user){ask(`lab-${id}`);return}if(user.role!=='student'){quiz.querySelector('#quiz-status').textContent='Knowledge checks are available to student accounts.';return}startLabQuiz(quiz,id)};
}
async function sendAssistant(){
  const button=$('#send'),message=$('#ask').value.trim(),labId=$('#assistant-lab').value,status=$('#assistant-status');
  if(!message){status.textContent='Enter a question first.';return}
  const context=LAB_CONTEXT[labId]||{};
  button.disabled=true;button.textContent='Thinking…';status.textContent='Waiting for the assistant…';
  $('#chat').insertAdjacentHTML('beforeend',bubble('You',message));
  try{const result=await Api.post('/assistant/chat',{lab_id:labId,message,context});$('#chat').insertAdjacentHTML('beforeend',bubble('Lab assistant',result.answer));status.textContent='';$('#ask').value=''}
  catch(e){status.textContent=e.status===503?'The Gemini assistant is not configured on the backend yet. Your simulations and hints still work.':e.message}
  finally{button.disabled=false;button.textContent='Ask the lab assistant'}
}
function render(){
  const route=location.hash.slice(1)||'home',lab=route.startsWith('lab-')&&LABS[route.slice(4)]?route.slice(4):null,main=$('main');
  document.querySelectorAll('nav a').forEach(a=>a.classList.toggle('on',a.hash==='#'+route));
  if(!guard(route))return;
  header();document.body.classList.toggle('auth',!!AUTHV[route]);
  main.innerHTML=AUTHV[route]?AUTHV[route]():PAGES[route]?PAGES[route]():lab?V.lab(lab):(V[route]&&route!=='lab'?V[route]:V.home)();
  document.body.dataset.page=route;
  const h1=main.querySelector('h1');document.title=(route==='home'||!h1?'':h1.textContent+' | ')+'Beyond Algorithm';
  if(route==='home')animate();
  if(AUTHV[route])bindAuth(route);
  if(PAGES[route])bindPortal(route);
  if(lab){SIM[lab]($('#sim'));gateLab(lab);const capture=()=>{const values={};document.querySelectorAll('#sim input,#sim select').forEach(x=>{if(x.type==='checkbox')values[x.id||x.name]=x.checked;else values[x.id||x.name]=x.value});LAB_CONTEXT[lab]={simulation_result:$('#out')?.textContent||'',controls:values}};capture();new MutationObserver(capture).observe($('#sim'),{subtree:true,childList:true,characterData:true,attributes:true});$('#sim').addEventListener('input',capture);$('#sim').addEventListener('change',capture);let n=0;$('#hint').onclick=()=>{const hint=LABS[lab].hints[n++];if(hint)$('#hints').insertAdjacentHTML('beforeend',bubble('Hint '+n,hint));if(n>=LABS[lab].hints.length)$('#hint').disabled=true}}
  if(route==='assistant')$('#send').onclick=sendAssistant;
}
document.addEventListener('click',e=>{
  const go=e.target.closest('[data-go]'),labLink=e.target.closest('[data-lab]');
  if(go)document.getElementById(go.dataset.go)?.scrollIntoView({behavior:'smooth'});
  if(labLink)location.hash='lab-'+labLink.dataset.lab;
  if(e.target.id==='menu')e.target.setAttribute('aria-expanded',$('nav').classList.toggle('open'));
  else if(e.target.closest('nav a'))$('nav').classList.remove('open');
  if(!e.target.closest('summary'))$('nav details').open=false;
});
window.addEventListener('hashchange',()=>{render();scrollTo(0,0)});
Api.bootstrap().finally(render);
