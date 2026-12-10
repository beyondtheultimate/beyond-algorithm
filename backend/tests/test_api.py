def test_health_and_public_labs(client):
    assert client.get('/health').json()['status']=='ok'
    rows=client.get('/api/v1/labs').json()
    assert {r['id'] for r in rows}=={'astar','gradient','kmeans','mean'}
    assert 'answer_key' not in str(rows)

def test_signup_login_refresh_and_rotation(client,account):
    body,headers=account()
    cookie=client.cookies.get('ba_refresh')
    assert body['user']['role']=='student'
    assert cookie and 'ba_refresh' not in body
    logged=client.post('/api/v1/auth/login',json={'email':body['user']['email'],'password':'correct horse battery'})
    assert logged.status_code==200
    old_cookie=client.cookies.get('ba_refresh')
    rotated=client.post('/api/v1/auth/refresh')
    assert rotated.status_code==200 and 'ba_refresh' not in rotated.json()
    new_cookie=client.cookies.get('ba_refresh')
    assert new_cookie and new_cookie!=cookie
    client.cookies.set('ba_refresh',old_cookie)
    assert client.post('/api/v1/auth/refresh').status_code==401
    client.cookies.set('ba_refresh',new_cookie)
    assert client.get('/api/v1/auth/me',headers={'Authorization':'Bearer '+rotated.json()['access_token']}).status_code==200

def test_teacher_login_and_frontend_cors(client,account):
    body,_=account('teacher')
    logged=client.post('/api/v1/auth/login',json={'email':body['user']['email'],'password':'correct horse battery'})
    assert logged.status_code==200 and logged.json()['user']['role']=='teacher'
    preflight=client.options('/api/v1/auth/login',headers={'Origin':'http://127.0.0.1:5500','Access-Control-Request-Method':'POST','Access-Control-Request-Headers':'content-type'})
    assert preflight.status_code==200 and preflight.headers.get('access-control-allow-origin')=='http://127.0.0.1:5500'

def test_classroom_authorization_quiz_grade(client,account):
    _,th=account('teacher'); _,sh=account('student')
    room=client.post('/api/v1/classrooms',headers=th,json={'name':'Algorithms'}).json()
    assert client.post('/api/v1/classrooms/join',headers=sh,json={'code':room['code']}).status_code==200
    qs=[{'kind':'single_choice','prompt':'Pick the true option','options':['yes','no'],'answer':0,'explanation':'Correct.','points':2}]
    item=client.post('/api/v1/items',headers=th,json={'classroom_id':room['id'],'lab_id':'astar','kind':'quiz','title':'Check','published':True,'questions':qs})
    assert item.status_code==201,item.text
    public=client.get('/api/v1/items',headers=th).json()[0]
    assert 'answer_key' not in str(public) and '"answer"' not in str(public['questions'])
    start=client.post(f"/api/v1/items/{item.json()['id']}/sittings",headers=sh,json={})
    assert start.status_code==201,start.text
    assert client.post(f"/api/v1/items/{item.json()['id']}/sittings",headers=sh,json={}).json()['id']==start.json()['id']
    sid=start.json()['id']; qid=start.json()['questions'][0]['id']
    assert client.post(f'/api/v1/sittings/{sid}/submit',headers=sh,json={'answers':{str(qid):99}}).status_code==422
    done=client.post(f'/api/v1/sittings/{sid}/submit',headers=sh,json={'answers':{str(qid):0}})
    assert done.status_code==200 and done.json()['score']==2
    assert client.patch(f'/api/v1/sittings/{sid}/feedback',headers=th,json={'feedback':'Good work'}).status_code==200
    assert client.get(f"/api/v1/classrooms/{room['id']}/analytics",headers=th).json()['items'][0]['submitted']==1

def test_assignment_requires_and_stores_text(client,account):
    _,th=account('teacher'); _,sh=account('student')
    room=client.post('/api/v1/classrooms',headers=th,json={'name':'Writing'}).json()
    client.post('/api/v1/classrooms/join',headers=sh,json={'code':room['code']})
    item=client.post('/api/v1/items',headers=th,json={'classroom_id':room['id'],'lab_id':'mean','kind':'assignment','title':'Explain','published':True,'instructions':'Explain the median.'}).json()
    sit=client.post(f"/api/v1/items/{item['id']}/sittings",headers=sh,json={}).json()
    assert client.post(f"/api/v1/sittings/{sit['id']}/submit",headers=sh,json={}).status_code==422
    submitted=client.post(f"/api/v1/sittings/{sit['id']}/submit",headers=sh,json={'response_text':'The median is the middle value.'})
    assert submitted.status_code==200 and submitted.json()['score'] is None
    report=client.get(f"/api/v1/classrooms/{room['id']}/submissions",headers=th).json()[0]
    assert report['response_text']=='The median is the middle value.'

def test_public_lab_quiz_does_not_leak_key(client,account):
    _,headers=account()
    result=client.get('/api/v1/labs/astar/quiz',headers=headers)
    assert result.status_code==200 and len(result.json()['questions'])==5
    assert all('answer' not in q and 'explanation' not in q for q in result.json()['questions'])
    sitting=client.post('/api/v1/labs/astar/sittings',headers=headers).json()
    assert sitting['deadline_at'] is None
    answers={str(q['id']):0 for q in sitting['questions']}
    assert client.post(f"/api/v1/sittings/{sitting['id']}/submit",headers=headers,json={'answers':answers}).status_code==200
    next_sitting=client.post('/api/v1/labs/astar/sittings',headers=headers).json()
    assert next_sitting['id']!=sitting['id'] and next_sitting['deadline_at'] is None

def test_assistant_missing_key_is_explicit(client,account,monkeypatch):
    _,headers=account('student')
    from app.config import settings
    monkeypatch.setattr(settings,'gemini_api_key','')
    result=client.post('/api/v1/assistant/chat',headers=headers,json={'lab_id':'astar','message':'Can I get a hint?'})
    assert result.status_code==503 and result.json()['detail']=='Gemini integration is not configured'
