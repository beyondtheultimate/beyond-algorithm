from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
import secrets, smtplib
from email.message import EmailMessage
import httpx
from fastapi import FastAPI, Depends, HTTPException, Query, Response, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.config import settings
from app.db import Base, engine, get_db
from app.models import *
from app.schemas import *
from app.security import *
from app.seed import seed_labs

def aware(d): return d.replace(tzinfo=timezone.utc) if d and d.tzinfo is None else d
def refresh_cookie_policy(request):
    forwarded=request.headers.get('x-forwarded-proto','').split(',')[0].strip().lower()
    secure=request.url.scheme=='https' or forwarded=='https'
    return secure,('none' if secure else 'lax')

def issue_refresh(db,user):
    token=new_refresh(); db.add(RefreshToken(user_id=user.id,token_hash=token_hash(token),expires_at=datetime.now(timezone.utc)+timedelta(days=settings.refresh_token_days))); return token
def auth_response(db,user,response,request):
    access=access_token(user)
    token=issue_refresh(db,user); db.commit()
    secure,samesite=refresh_cookie_policy(request)
    response.set_cookie('ba_refresh',token,httponly=True,secure=secure,samesite=samesite,path='/api/v1/auth',max_age=settings.refresh_token_days*86400)
    return {'access_token':access,'token_type':'bearer','user':UserOut.model_validate(user)}
def room_for_teacher(db,room_id,user):
    r=db.get(Classroom,room_id)
    if not r: raise HTTPException(404,'Classroom not found')
    if r.teacher_id!=user.id: raise HTTPException(403,'You do not own this classroom')
    return r
def membership(db,room_id,user_id): return db.scalar(select(Membership).where(Membership.classroom_id==room_id,Membership.student_id==user_id))
def public_question(q): return {'id':q.id,'kind':q.kind,'prompt':q.prompt,'options':q.options,'points':q.points}
def question_rows(db,item_id=None,lab_id=None):
    stmt=select(Question).where(Question.item_id==item_id) if item_id is not None else select(Question).where(Question.lab_id==lab_id)
    return list(db.scalars(stmt.order_by(Question.position)))
def validate_item_questions(qs,lab_id,kind):
    if lab_id not in {x[0] for x in __import__('app.seed',fromlist=['LABS']).LABS.items()}: raise HTTPException(422,'Unknown lab_id')
    if kind=='quiz' and not qs: raise HTTPException(422,'Quiz requires at least one question')
    for q in qs:
        if q.kind in ('single_choice','multi_choice'):
            if not q.options or len(q.options)<2 or len(q.options)>12 or any(not x.strip() for x in q.options): raise HTTPException(422,'Choice questions need 2 to 12 non-empty options')
            vals=q.answer if q.kind=='multi_choice' else [q.answer]
            if not isinstance(vals,list) or not vals or any(type(x)!=int or x<0 or x>=len(q.options) for x in vals): raise HTTPException(422,'Answer key option index is invalid')
            if len(set(vals))!=len(vals): raise HTTPException(422,'Answer indices must be unique')
        elif not isinstance(q.answer,str) or not q.answer.strip(): raise HTTPException(422,'Short answer requires an expected answer')

@asynccontextmanager
async def lifespan(app):
    with Session(engine) as db: seed_labs(db)
    yield

app=FastAPI(title='Beyond Algorithm API',version='1.0.0',lifespan=lifespan)
dev_origins=['http://localhost:5500','http://127.0.0.1:5500']
configured_origins=[x.strip() for x in settings.frontend_origins.split(',') if x.strip()]
production_origins=['https://beyond-algorithm.vercel.app']
app.add_middleware(CORSMiddleware,allow_origins=list(dict.fromkeys(configured_origins+dev_origins+production_origins)),allow_credentials=True,allow_methods=['*'],allow_headers=['*'])

@app.get('/health')
def health(db:Session=Depends(get_db)):
    try: db.execute(select(1))
    except Exception: raise HTTPException(503,'Database unavailable')
    return {'status':'ok','database':'ok'}

@app.post('/api/v1/auth/signup',status_code=201)
def signup(data:Signup,response:Response,request:Request,db:Session=Depends(get_db)):
    email=str(data.email).lower()
    if db.scalar(select(User).where(User.email==email)): raise HTTPException(409,'An account with this email already exists')
    user=User(name=data.name.strip(),email=email,password_hash=hash_password(data.password),role=data.role,institution=data.institution)
    db.add(user)
    try: db.flush()
    except IntegrityError:
        db.rollback()
        if db.scalar(select(User).where(User.email==email)): raise HTTPException(409,'An account with this email already exists')
        raise
    if data.classroom_code:
        if data.role!='student': raise HTTPException(422,'Only students can join a classroom')
        room=db.scalar(select(Classroom).where(Classroom.code==data.classroom_code.upper()))
        if not room: raise HTTPException(404,'Classroom code not found')
        db.add(Membership(classroom_id=room.id,student_id=user.id))
    return auth_response(db,user,response,request)

@app.post('/api/v1/auth/login')
def login(data:Login,response:Response,request:Request,db:Session=Depends(get_db)):
    user=db.scalar(select(User).where(User.email==str(data.email).lower()))
    if not user or not verify_password(user.password_hash,data.password): raise HTTPException(401,'Email or password is incorrect')
    return auth_response(db,user,response,request)

@app.post('/api/v1/auth/refresh')
def refresh(request:Request,response:Response,db:Session=Depends(get_db)):
    raw=request.cookies.get('ba_refresh')
    if not raw: raise HTTPException(401,'Refresh session is missing')
    now=datetime.now(timezone.utc); h=token_hash(raw)
    row=db.scalar(select(RefreshToken).where(RefreshToken.token_hash==h).with_for_update())
    if not row or row.revoked_at or aware(row.expires_at)<=now: raise HTTPException(401,'Refresh token is invalid or expired')
    user=db.get(User,row.user_id)
    access=access_token(user)
    row.revoked_at=now; nxt=issue_refresh(db,user); row.replaced_by=token_hash(nxt)
    db.commit()
    secure,samesite=refresh_cookie_policy(request)
    response.set_cookie('ba_refresh',nxt,httponly=True,secure=secure,samesite=samesite,path='/api/v1/auth',max_age=settings.refresh_token_days*86400)
    return {'access_token':access,'token_type':'bearer','user':UserOut.model_validate(user)}

@app.post('/api/v1/auth/logout',status_code=204)
def logout(request:Request,response:Response,db:Session=Depends(get_db)):
    raw=request.cookies.get('ba_refresh')
    row=db.scalar(select(RefreshToken).where(RefreshToken.token_hash==token_hash(raw))) if raw else None
    if row and not row.revoked_at: row.revoked_at=datetime.now(timezone.utc); db.commit()
    secure,samesite=refresh_cookie_policy(request)
    response.delete_cookie('ba_refresh',path='/api/v1/auth',httponly=True,secure=secure,samesite=samesite)

@app.get('/api/v1/auth/me',response_model=UserOut)
def me(user:User=Depends(current_user)): return user

@app.patch('/api/v1/auth/me',response_model=UserOut)
def update_me(data:ProfilePatch,db:Session=Depends(get_db),user:User=Depends(current_user)):
    user.name=data.name.strip(); db.commit(); db.refresh(user); return user

@app.post('/api/v1/auth/password-reset/request')
def reset_request(data:ResetRequest,db:Session=Depends(get_db)):
    # Enumeration-safe. A token is emailed only when SMTP is explicitly configured.
    user=db.scalar(select(User).where(User.email==str(data.email).lower()))
    if user:
        token=secrets.token_urlsafe(32); expires=datetime.now(timezone.utc)+timedelta(minutes=settings.password_reset_minutes)
        db.add(PasswordReset(user_id=user.id,token_hash=token_hash(token),expires_at=expires)); db.commit()
        if settings.smtp_host and settings.smtp_from:
            msg=EmailMessage(); msg['Subject']='Beyond Algorithm password reset'; msg['From']=settings.smtp_from; msg['To']=user.email
            msg.set_content(f"Use this password reset token: {token}\nIt expires in {settings.password_reset_minutes} minutes.")
            with smtplib.SMTP(settings.smtp_host,settings.smtp_port,timeout=10) as smtp:
                smtp.starttls()
                if settings.smtp_user: smtp.login(settings.smtp_user,settings.smtp_password)
                smtp.send_message(msg)
    return {'message':'If the account exists and email is configured, reset instructions will be sent.'}

@app.post('/api/v1/auth/password-reset/complete')
def reset_complete(data:ResetComplete,db:Session=Depends(get_db)):
    r=db.scalar(select(PasswordReset).where(PasswordReset.token_hash==token_hash(data.token)).with_for_update())
    if not r or r.used_at or aware(r.expires_at)<=datetime.now(timezone.utc): raise HTTPException(400,'Reset token is invalid or expired')
    r.used_at=datetime.now(timezone.utc); user=db.get(User,r.user_id); user.password_hash=hash_password(data.password)
    for t in db.scalars(select(RefreshToken).where(RefreshToken.user_id==user.id,RefreshToken.revoked_at.is_(None))): t.revoked_at=datetime.now(timezone.utc)
    db.commit(); return {'message':'Password updated'}

@app.get('/api/v1/labs')
def labs(db:Session=Depends(get_db)):
    return [{'id':x.id,'title':x.title,'description':x.description,'content':x.content} for x in db.scalars(select(Lab).where(Lab.active.is_(True)).order_by(Lab.id))]

@app.get('/api/v1/labs/{lab_id}/quiz')
def lab_quiz(lab_id:str,db:Session=Depends(get_db),user:User=Depends(current_user)):
    if not db.get(Lab,lab_id): raise HTTPException(404,'Lab not found')
    return {'lab_id':lab_id,'questions':[public_question(q) for q in question_rows(db,lab_id=lab_id)]}

@app.post('/api/v1/classrooms',status_code=201)
def create_room(data:RoomCreate,db:Session=Depends(get_db),user:User=Depends(require_role('teacher'))):
    for _ in range(5):
        code=secrets.token_hex(3).upper()
        if not db.scalar(select(Classroom.id).where(Classroom.code==code)): break
    room=Classroom(teacher_id=user.id,name=data.name.strip(),code=code); db.add(room); db.commit(); db.refresh(room)
    return {'id':room.id,'name':room.name,'code':room.code,'created_at':room.created_at}

@app.get('/api/v1/classrooms')
def list_rooms(db:Session=Depends(get_db),user:User=Depends(current_user)):
    if user.role=='teacher': rows=list(db.scalars(select(Classroom).where(Classroom.teacher_id==user.id)))
    else: rows=list(db.scalars(select(Classroom).join(Membership).where(Membership.student_id==user.id)))
    return [{'id':r.id,'name':r.name,'code':r.code if user.role=='teacher' else None,'teacher_id':r.teacher_id,'created_at':r.created_at} for r in rows]

@app.post('/api/v1/classrooms/join')
def join_room(data:JoinRoom,db:Session=Depends(get_db),user:User=Depends(require_role('student'))):
    room=db.scalar(select(Classroom).where(Classroom.code==data.code.upper()))
    if not room: raise HTTPException(404,'Classroom code not found')
    if membership(db,room.id,user.id): raise HTTPException(409,'Already a member')
    db.add(Membership(classroom_id=room.id,student_id=user.id)); db.commit(); return {'classroom_id':room.id,'name':room.name,'joined':True}

@app.delete('/api/v1/classrooms/{room_id}/members/me',status_code=204)
def leave_room(room_id:int,db:Session=Depends(get_db),user:User=Depends(require_role('student'))):
    m=membership(db,room_id,user.id)
    if not m: raise HTTPException(404,'Membership not found')
    db.delete(m); db.commit()

@app.get('/api/v1/classrooms/{room_id}/members')
def members(room_id:int,db:Session=Depends(get_db),user:User=Depends(current_user)):
    if user.role=='teacher': room_for_teacher(db,room_id,user)
    elif not membership(db,room_id,user.id): raise HTTPException(403,'Classroom membership required')
    rows=db.execute(select(User,Membership.joined_at).join(Membership,Membership.student_id==User.id).where(Membership.classroom_id==room_id))
    return [{'id':u.id,'name':u.name,'email':u.email,'joined_at':joined} for u,joined in rows]

@app.post('/api/v1/classrooms/{room_id}/announcements',status_code=201)
def announcement(room_id:int,data:AnnouncementIn,db:Session=Depends(get_db),user:User=Depends(require_role('teacher'))):
    room_for_teacher(db,room_id,user); a=Announcement(classroom_id=room_id,teacher_id=user.id,title=data.title,body=data.body); db.add(a); db.commit(); db.refresh(a)
    return {'id':a.id,'title':a.title,'body':a.body,'created_at':a.created_at}

@app.get('/api/v1/classrooms/{room_id}/announcements')
def announcements(room_id:int,db:Session=Depends(get_db),user:User=Depends(current_user)):
    if user.role=='teacher': room_for_teacher(db,room_id,user)
    elif not membership(db,room_id,user.id): raise HTTPException(403,'Classroom membership required')
    return [{'id':a.id,'title':a.title,'body':a.body,'created_at':a.created_at} for a in db.scalars(select(Announcement).where(Announcement.classroom_id==room_id).order_by(Announcement.created_at.desc()))]

@app.post('/api/v1/items',status_code=201)
def create_item(data:ItemCreate,db:Session=Depends(get_db),user:User=Depends(require_role('teacher'))):
    room_for_teacher(db,data.classroom_id,user); validate_item_questions(data.questions,data.lab_id,data.kind)
    if data.due_at and aware(data.due_at)<=datetime.now(timezone.utc): raise HTTPException(422,'Deadline must be in the future')
    item=LearningItem(classroom_id=data.classroom_id,teacher_id=user.id,lab_id=data.lab_id,kind=data.kind,title=data.title.strip(),instructions=data.instructions,due_at=data.due_at,published=data.published,duration_minutes=data.duration_minutes)
    db.add(item); db.flush()
    for pos,q in enumerate(data.questions):
        key={'value':q.answer}
        db.add(Question(item_id=item.id,position=pos,kind=q.kind,prompt=q.prompt,options=q.options,answer_key=key,explanation=q.explanation,points=q.points))
    db.commit(); db.refresh(item); return {'id':item.id,'classroom_id':item.classroom_id,'lab_id':item.lab_id,'kind':item.kind,'title':item.title,'instructions':item.instructions,'due_at':item.due_at,'published':item.published,'duration_minutes':item.duration_minutes}

@app.get('/api/v1/items')
def items(classroom_id:int|None=None,db:Session=Depends(get_db),user:User=Depends(current_user)):
    stmt=select(LearningItem)
    if user.role=='teacher': stmt=stmt.where(LearningItem.teacher_id==user.id)
    else:
        stmt=stmt.join(Membership,Membership.classroom_id==LearningItem.classroom_id).where(Membership.student_id==user.id,LearningItem.published.is_(True))
    if classroom_id: stmt=stmt.where(LearningItem.classroom_id==classroom_id)
    return [{'id':i.id,'classroom_id':i.classroom_id,'lab_id':i.lab_id,'kind':i.kind,'title':i.title,'instructions':i.instructions,'due_at':i.due_at,'published':i.published,'duration_minutes':i.duration_minutes,'questions':[public_question(q) for q in question_rows(db,item_id=i.id)]} for i in db.scalars(stmt.order_by(LearningItem.created_at.desc()))]

@app.patch('/api/v1/items/{item_id}/publish')
def publish(item_id:int,data:PublishIn,db:Session=Depends(get_db),user:User=Depends(require_role('teacher'))):
    item=db.get(LearningItem,item_id)
    if not item: raise HTTPException(404,'Item not found')
    if item.teacher_id!=user.id: raise HTTPException(403,'You do not own this item')
    if data.published and item.kind=='quiz' and not question_rows(db,item_id=item.id): raise HTTPException(422,'A quiz needs at least one question')
    item.published=data.published; db.commit(); return {'id':item.id,'published':item.published}

@app.post('/api/v1/items/{item_id}/sittings',status_code=201)
def start_sitting(item_id:int,data:SittingStart,db:Session=Depends(get_db),user:User=Depends(require_role('student'))):
    item=db.get(LearningItem,item_id)
    if not item or not item.published: raise HTTPException(404,'Published item not found')
    if not membership(db,item.classroom_id,user.id): raise HTTPException(403,'Classroom membership required')
    now=datetime.now(timezone.utc)
    if item.due_at and aware(item.due_at)<=now: raise HTTPException(410,'Item deadline has passed')
    key=f'item:{item_id}'
    active=db.scalar(select(QuizSitting).where(QuizSitting.student_id==user.id,QuizSitting.item_key==key,QuizSitting.status=='active').with_for_update())
    if active: return {'id':active.id,'started_at':active.started_at,'deadline_at':active.deadline_at,'questions':[public_question(q) for q in question_rows(db,item_id=item_id)]}
    dur=item.duration_minutes
    end=now+timedelta(minutes=dur)
    if item.due_at: end=min(end,aware(item.due_at))
    sit=QuizSitting(student_id=user.id,item_key=key,item_id=item_id,status='active',started_at=now,deadline_at=end); db.add(sit)
    try: db.commit()
    except IntegrityError:
        db.rollback(); sit=db.scalar(select(QuizSitting).where(QuizSitting.student_id==user.id,QuizSitting.item_key==key,QuizSitting.status=='active'))
        if not sit: raise HTTPException(409,'Could not start sitting')
    return {'id':sit.id,'started_at':sit.started_at,'deadline_at':sit.deadline_at,'questions':[public_question(q) for q in question_rows(db,item_id=item_id)]}

def grade_answer(q,answer):
    key=q.answer_key.get('value') if q.item_id else q.answer_key.get('index')
    if q.kind=='single_choice': return type(answer)==int and answer==key
    if q.kind=='multi_choice': return isinstance(answer,list) and sorted(set(answer))==sorted(set(key)) and all(type(x)==int for x in answer)
    if q.kind=='short_answer': return isinstance(answer,str) and answer.strip().casefold()==str(key).strip().casefold()
    return False

@app.post('/api/v1/sittings/{sitting_id}/submit')
def submit(sitting_id:int,data:SubmissionIn,db:Session=Depends(get_db),user:User=Depends(require_role('student'))):
    sit=db.scalar(select(QuizSitting).where(QuizSitting.id==sitting_id).with_for_update())
    if not sit or sit.student_id!=user.id: raise HTTPException(404,'Sitting not found')
    if sit.status!='active': raise HTTPException(409,'Sitting already submitted')
    qs=question_rows(db,item_id=sit.item_id) if sit.item_id else question_rows(db,lab_id=sit.lab_id)
    assignment=bool(sit.item_id and db.get(LearningItem,sit.item_id).kind=='assignment')
    if assignment and (not data.response_text or not data.response_text.strip()): raise HTTPException(422,'Assignment response is required')
    valid={str(q.id) for q in qs}
    if set(data.answers)!=valid: raise HTTPException(422,'Submission must include each question exactly once')
    for q in qs:
        a=data.answers[str(q.id)]
        if q.kind=='single_choice' and (type(a)!=int or a<0 or a>=len(q.options or [])): raise HTTPException(422,'Selected option is invalid')
        if q.kind=='multi_choice' and (not isinstance(a,list) or not a or any(type(x)!=int or x<0 or x>=len(q.options or []) for x in a) or len(set(a))!=len(a)): raise HTTPException(422,'Selected options are invalid')
        if q.kind=='short_answer' and (not isinstance(a,str) or len(a)>3000): raise HTTPException(422,'Short answer is invalid')
    if sit.deadline_at and aware(sit.deadline_at)<datetime.now(timezone.utc):
        sit.status='expired'; db.commit(); raise HTTPException(410,'Sitting deadline has passed')
    score=sum(q.points for q in qs if grade_answer(q,data.answers[str(q.id)])) if not assignment else None
    maximum=sum(q.points for q in qs) if not assignment else None
    sit.status='submitted'; sit.submitted_at=datetime.now(timezone.utc); sit.answers=data.answers; sit.submission_text=data.response_text; sit.score=score; sit.max_score=maximum
    db.commit()
    return {'id':sit.id,'status':sit.status,'score':score,'max_score':maximum,'submitted_at':sit.submitted_at,'feedback':None}

@app.post('/api/v1/labs/{lab_id}/sittings',status_code=201)
def start_lab_sitting(lab_id:str,db:Session=Depends(get_db),user:User=Depends(require_role('student'))):
    if not db.get(Lab,lab_id): raise HTTPException(404,'Lab not found')
    return _start_lab(db,user,lab_id)
def _start_lab(db,user,lab_id):
    key='lab:'+lab_id; now=datetime.now(timezone.utc)
    active=db.scalar(select(QuizSitting).where(QuizSitting.student_id==user.id,QuizSitting.item_key==key,QuizSitting.status=='active').with_for_update())
    if active: return {'id':active.id,'started_at':active.started_at,'deadline_at':active.deadline_at,'questions':[public_question(q) for q in question_rows(db,lab_id=lab_id)]}
    sit=QuizSitting(student_id=user.id,item_key=key,lab_id=lab_id,status='active',started_at=now,deadline_at=None); db.add(sit)
    try: db.commit()
    except IntegrityError:
        db.rollback(); sit=db.scalar(select(QuizSitting).where(QuizSitting.student_id==user.id,QuizSitting.item_key==key,QuizSitting.status=='active'))
    return {'id':sit.id,'started_at':sit.started_at,'deadline_at':sit.deadline_at,'questions':[public_question(q) for q in question_rows(db,lab_id=lab_id)]}

@app.get('/api/v1/sittings')
def my_sittings(db:Session=Depends(get_db),user:User=Depends(current_user)):
    return [{'id':s.id,'item_id':s.item_id,'lab_id':s.lab_id,'status':s.status,'started_at':s.started_at,'submitted_at':s.submitted_at,'score':s.score,'max_score':s.max_score,'feedback':s.feedback,'response_text':s.submission_text} for s in db.scalars(select(QuizSitting).where(QuizSitting.student_id==user.id).order_by(QuizSitting.started_at.desc()))]

@app.patch('/api/v1/sittings/{sitting_id}/feedback')
def give_feedback(sitting_id:int,data:FeedbackIn,db:Session=Depends(get_db),user:User=Depends(require_role('teacher'))):
    sit=db.get(QuizSitting,sitting_id)
    if not sit or not sit.item_id: raise HTTPException(404,'Submission not found')
    item=db.get(LearningItem,sit.item_id)
    if item.teacher_id!=user.id: raise HTTPException(403,'You do not own this submission')
    if sit.status!='submitted': raise HTTPException(409,'Submission is not complete')
    sit.feedback=data.feedback; db.commit(); return {'id':sit.id,'feedback':sit.feedback}

@app.post('/api/v1/experiments',status_code=201)
def save_experiment(data:ExperimentIn,db:Session=Depends(get_db),user:User=Depends(require_role('student'))):
    if not db.get(Lab,data.lab_id): raise HTTPException(404,'Lab not found')
    x=Experiment(student_id=user.id,lab_id=data.lab_id,result=data.result,prediction=data.prediction); db.add(x); db.commit(); db.refresh(x)
    return {'id':x.id,'lab_id':x.lab_id,'result':x.result,'prediction':x.prediction,'created_at':x.created_at}

@app.get('/api/v1/progress')
def progress(db:Session=Depends(get_db),user:User=Depends(require_role('student'))):
    labs_list=list(db.scalars(select(Lab).where(Lab.active.is_(True))))
    exp_counts=dict(db.execute(select(Experiment.lab_id,func.count()).where(Experiment.student_id==user.id).group_by(Experiment.lab_id)).all())
    lab_scores={}
    for sitting in db.scalars(select(QuizSitting).where(QuizSitting.student_id==user.id,QuizSitting.lab_id.is_not(None),QuizSitting.status=='submitted').order_by(QuizSitting.submitted_at.desc())):
        lab_scores.setdefault(sitting.lab_id,{'score':sitting.score,'max_score':sitting.max_score})
    return {'labs':[{'lab_id':l.id,'title':l.title,'experiments':exp_counts.get(l.id,0),'latest_quiz_score':lab_scores.get(l.id,{}).get('score'),'latest_quiz_max_score':lab_scores.get(l.id,{}).get('max_score')} for l in labs_list],'submissions':len(list(db.scalars(select(QuizSitting).where(QuizSitting.student_id==user.id,QuizSitting.status=='submitted'))))}

@app.get('/api/v1/experiments')
def experiments(db:Session=Depends(get_db),user:User=Depends(require_role('student'))):
    return [{'id':x.id,'lab_id':x.lab_id,'result':x.result,'prediction':x.prediction,'created_at':x.created_at} for x in db.scalars(select(Experiment).where(Experiment.student_id==user.id).order_by(Experiment.created_at.desc()))]

@app.get('/api/v1/classrooms/{room_id}/analytics')
def analytics(room_id:int,db:Session=Depends(get_db),user:User=Depends(require_role('teacher'))):
    room_for_teacher(db,room_id,user)
    count=db.scalar(select(func.count()).select_from(Membership).where(Membership.classroom_id==room_id)) or 0
    items_list=list(db.scalars(select(LearningItem).where(LearningItem.classroom_id==room_id)))
    submissions=[]
    for item in items_list:
        rows=list(db.scalars(select(QuizSitting).where(QuizSitting.item_id==item.id,QuizSitting.status=='submitted')))
        graded=[x.score for x in rows if x.score is not None]
        max_score=sum(q.points for q in question_rows(db,item_id=item.id))
        submissions.append({'item_id':item.id,'title':item.title,'submitted':len(rows),'average_score':round(sum(graded)/len(graded),2) if graded else None,'max_score':max_score if max_score else None})
    return {'classroom_id':room_id,'member_count':count,'items':submissions}

@app.get('/api/v1/classrooms/{room_id}/submissions')
def submissions(room_id:int,db:Session=Depends(get_db),user:User=Depends(require_role('teacher'))):
    room_for_teacher(db,room_id,user)
    rows=db.execute(select(QuizSitting,User,LearningItem).join(User,User.id==QuizSitting.student_id).join(LearningItem,LearningItem.id==QuizSitting.item_id).where(LearningItem.classroom_id==room_id).order_by(QuizSitting.started_at.desc()))
    return [{'id':s.id,'student_id':u.id,'student_name':u.name,'item_id':i.id,'title':i.title,'status':s.status,'score':s.score,'max_score':s.max_score,'submitted_at':s.submitted_at,'response_text':s.submission_text,'feedback':s.feedback} for s,u,i in rows]

@app.post('/api/v1/assistant/chat')
async def assistant(data:ChatIn,db:Session=Depends(get_db),user:User=Depends(current_user)):
    lab=db.get(Lab,data.lab_id)
    if not lab: raise HTTPException(404,'Lab not found')
    if not settings.gemini_api_key: raise HTTPException(503,'Gemini integration is not configured')
    prompt=f"You are a patient beginner tutor. Give hints, not answer keys. Lab: {lab.title}. Learning material: {lab.description} {lab.content}. Student context: {data.context}. Student question: {data.message}"
    url=f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response=await client.post(url,headers={'x-goog-api-key':settings.gemini_api_key},json={'contents':[{'parts':[{'text':prompt}]}]})
            response.raise_for_status(); body=response.json(); answer=body['candidates'][0]['content']['parts'][0]['text']
    except (httpx.HTTPError,KeyError,IndexError,ValueError): raise HTTPException(502,'Gemini request failed')
    return {'lab_id':data.lab_id,'answer':answer}
