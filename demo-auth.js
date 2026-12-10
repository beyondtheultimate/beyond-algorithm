// DEMO ONLY. NOT SECURE: anyone can edit browser storage to change role or data. Replace this file with a real auth service and server-side checks before production.
const mem={},read=(s,k)=>{try{return window[s].getItem(k)}catch{return mem[s+k]??null}},write=(s,k,v)=>{try{v==null?window[s].removeItem(k):window[s].setItem(k,v)}catch{mem[s+k]=v}};
const data=()=>{try{return JSON.parse(read('localStorage','ba_demo'))||{users:{},rooms:[]}}catch{return {users:{},rooms:[]}}},put=d=>write('localStorage','ba_demo',JSON.stringify(d));
const hex=b=>[...new Uint8Array(b)].map(x=>x.toString(16).padStart(2,'0')).join('');
const hashPass=async(p,salt)=>hex(await crypto.subtle.deriveBits({name:'PBKDF2',hash:'SHA-256',salt:new TextEncoder().encode(salt),iterations:100000},await crypto.subtle.importKey('raw',new TextEncoder().encode(p),'PBKDF2',false,['deriveBits']),256));
const session=(email,keep)=>{write('localStorage','ba_session',keep?email:null);write('sessionStorage','ba_session',keep?null:email)};
const AUTH={
current(){return data().users[read('sessionStorage','ba_session')||read('localStorage','ba_session')]||null},
async signUp({password,...f}){f.email=f.email.toLowerCase();const salt=hex(crypto.getRandomValues(new Uint8Array(16))),h=await hashPass(password,salt),d=data();if(d.users[f.email])throw Error('An account with this email already exists in this browser. Sign in instead.');d.users[f.email]={...f,salt,hash:h,experiments:[],attempts:[]};put(d);session(f.email,true);return d.users[f.email]},
async signIn({email,password,remember}){const u=data().users[email.toLowerCase()];if(!u||await hashPass(password,u.salt)!==u.hash)throw Error('Email or password is incorrect. Demo accounts only exist in the browser where they were created.');session(u.email,remember);return u},
signOut(){session(null)},
update(fn){const d=data(),u=this.current();if(u){fn(d.users[u.email],d);put(d)}},
remove(){this.update((u,d)=>{delete d.users[u.email];d.rooms=d.rooms.filter(r=>r.owner!=u.email)});session(null)}};
