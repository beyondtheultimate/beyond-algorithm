const field=(id,label,type,auto)=>`<label class="f">${label}<span><input id="${id}" type="${type}" autocomplete="${auto}">${type==='password'?`<button type="button" class="eye" data-eye="${id}" aria-pressed="false">Show</button>`:''}</span></label>`;
const svg=(d,c='motif')=>`<svg class="${c}" viewBox="0 0 48 48" aria-hidden="true"><path d="${d}"/></svg>`;
const art=`<svg viewBox="0 0 320 240" role="img" aria-label="A path travelling through a network"><path class="edge" d="M30 190L90 120L70 40M90 120L170 150L150 60L70 40M170 150L260 190L290 80L220 40L150 60"/><path class="route" d="M30 190L90 120L170 150L150 60L220 40L290 80"/>${[[30,190,'#72DCC3'],[90,120,'#4263EB'],[70,40,'#FFD166'],[170,150,'#4263EB'],[150,60,'#4263EB'],[260,190,'#FFD166'],[220,40,'#4263EB'],[290,80,'#FF796C']].map((n,i)=>`<circle class="node" style="animation-delay:${i*.25}s" cx="${n[0]}" cy="${n[1]}" r="11" fill="${n[2]}"/>`).join('')}</svg>`;
const shell=(h,sub,body)=>`<div class="split"><div class="side"><a class="brand" href="#home"><i></i>Beyond Algorithm</a>${art}<h2>Guess first. Then run it and see.</h2></div><div class="panel"><a class="link" href="#home">← Back to Home</a><h1>${h}</h1><p>${sub}</p>${body}<p class="dev"><b>Account security:</b> sign-in is verified by the Beyond Algorithm server.</p></div></div>`;
const status='<div id="status" role="status" aria-live="polite"></div>';
const card=(attr,icon,title,text)=>`<button class="role" ${attr} aria-pressed="false">${icon}<b>${title}</b>${text}</button>`;
const AUTHV={
  login:()=>shell('Welcome Back!','Continue your journey of learning, experimenting and discovering.',`${nextPage()?`<p class="why">${esc(why(nextPage()))}</p>`:''}${field('email','Email address','email','email')}${field('pass','Password','password','current-password')}<div class="row"><label><input type="checkbox" id="remember"> Remember me</label><a class="link" href="#forgot-password">Forgot password?</a></div><button class="big" id="go">Sign In</button>${status}<p>Don’t have an account? <a class="link" href="#signup">Sign Up</a></p>`),
  signup:()=>shell('Create Your Account','Start exploring the world of AI, Machine Learning and Data Science.',`<div class="roles">${card('data-role="student"',svg('M4 18l20-10 20 10-20 10zM13 23v12c7 6 15 6 22 0V23','icon2'),'Student','Explore interactive labs, join classrooms, complete assignments and track your learning.')}${card('data-role="teacher"',svg('M6 8h36v24H6zM24 32v10M14 42h20M13 24l7-7 6 5 9-9','icon2'),'Teacher','Create classrooms, assign experiments, build quizzes and guide your students.')}</div><div class="roles" id="paths" hidden>${card('data-path="classroom"','','Join Your Classroom','Have a classroom code from your teacher? Enter it to join your class.')}${card('data-path="independent"','','Start Learning Independently','No classroom code? Explore AI, Machine Learning and Data Science at your own pace.')}</div><div id="form" hidden>${field('name','Full name','text','name')}${field('email','Email','email','email')}${field('pass','Password (at least 8 characters)','password','new-password')}${field('confirm','Confirm password','password','new-password')}<div id="codebox" hidden>${field('code','Classroom code','text','off')}<p class="why">Your account will join the classroom when the server verifies this code.</p></div><div id="inst" hidden>${field('school','Institution name (optional)','text','organization')}</div><button class="big" id="go"></button></div>${status}<p>Already have an account? <a class="link" href="#login">Sign In</a></p>`),
  'forgot-password':()=>shell('Reset your password','Request an email, then enter the reset token from that message.',`${field('email','Email address','email','email')}<button class="big" id="send-reset">Send reset link</button><div id="reset-fields" hidden>${field('reset-token','Reset token','text','one-time-code')}${field('new-pass','New password','password','new-password')}<button class="big" id="complete-reset">Set new password</button></div>${status}<p><a class="link" href="#login">Back to Sign In</a></p>`)
};

function bindAuth(page){
  let role=null,path=null;
  const value=id=>($('#'+id)?.value||'').trim();
  const say=(message,kind='bad')=>{const box=$('#status');box.className=kind;box.textContent=message};
  document.querySelectorAll('[data-eye]').forEach(button=>button.onclick=()=>{const input=$('#'+button.dataset.eye),show=input.type==='password';input.type=show?'text':'password';button.textContent=show?'Hide':'Show';button.setAttribute('aria-pressed',show)});
  const choose=(selector,selected)=>document.querySelectorAll(selector).forEach(node=>node.setAttribute('aria-pressed',String(node===selected)));
  const showForm=()=>{if($('#paths'))$('#paths').hidden=role!=='student';if($('#form'))$('#form').hidden=!role||(role==='student'&&!path);if($('#codebox'))$('#codebox').hidden=path!=='classroom';if($('#inst'))$('#inst').hidden=role!=='teacher';if($('#go'))$('#go').textContent=role==='teacher'?'Create Teacher Account':path==='classroom'?'Create Account & Join Classroom':'Create Independent Account';say('')};
  document.querySelectorAll('[data-role]').forEach(button=>button.onclick=()=>{role=button.dataset.role;path=null;choose('[data-role]',button);choose('[data-path]',null);showForm()});
  document.querySelectorAll('[data-path]').forEach(button=>button.onclick=()=>{path=button.dataset.path;choose('[data-path]',button);showForm()});
  if(page==='forgot-password'){
    $('#send-reset').onclick=async()=>{const button=$('#send-reset');if(!/^\S+@\S+\.\S+$/.test(value('email')))return say('Enter a valid email address.');button.disabled=true;button.textContent='Sending…';try{await Api.forgotPassword(value('email'));$('#reset-fields').hidden=false;say('If that account exists and email is configured, reset instructions have been sent.','ok')}catch(error){say(error.message)}finally{button.disabled=false;button.textContent='Send reset link'}};
    $('#complete-reset').onclick=async()=>{const button=$('#complete-reset'),password=$('#new-pass').value;if(!value('reset-token')||password.length<8)return say('Enter the reset token and a password with at least 8 characters.');button.disabled=true;try{await Api.resetPassword(value('reset-token'),password);say('Password updated. You can now sign in.','ok')}catch(error){say(error.message)}finally{button.disabled=false}};
    return;
  }
  const submit=async()=>{
    const button=$('#go');if(!button||button.disabled)return;
    if(page==='signup'&&!value('name'))return say('Enter your full name.');
    if(!/^\S+@\S+\.\S+$/.test(value('email')))return say('Enter a valid email address, like name@example.com.');
    const password=$('#pass').value;
    if(!password)return say('Enter your password.');
    if(page==='signup'&&(!role||(role==='student'&&!path)))return say('Choose an account type and learning path.');
    if(page==='signup'&&password.length<8)return say('Use at least 8 characters for your password.');
    if(page==='signup'&&password!==$('#confirm').value)return say('The two passwords don’t match.');
    if(page==='signup'&&path==='classroom'&&!value('code'))return say('Enter your classroom code, or choose independent learning.');
    const label=button.textContent;button.disabled=true;button.textContent=page==='login'?'Signing in…':'Creating account…';
    try{
      const user=page==='login'?await AUTH.signIn({email:value('email'),password}):await AUTH.signUp({name:value('name'),email:value('email'),password,role,mode:path,code:path==='classroom'?value('code').toUpperCase():'',school:role==='teacher'?value('school'):''});
      toast(page==='login'?`Signed in as ${user.name}.`:path==='classroom'?'Account created and classroom joined.':'Account created.');arrive(user);
    }catch(error){say(error.message);button.disabled=false;button.textContent=label}
  };
  $('#go').onclick=submit;
  $('.panel').onkeydown=event=>{if(event.key==='Enter'&&event.target.tagName==='INPUT')submit()};
}
