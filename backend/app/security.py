import hashlib, secrets
from datetime import datetime, timedelta, timezone
import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from app.config import settings
from app.db import get_db
from app.models import User

hasher=PasswordHasher(); bearer=HTTPBearer(auto_error=False)
def hash_password(password:str)->str: return hasher.hash(password)
def verify_password(encoded:str,password:str)->bool:
    try: return hasher.verify(encoded,password)
    except (VerifyMismatchError,InvalidHashError): return False
def token_hash(token:str)->str: return hashlib.sha256(token.encode()).hexdigest()
def _secret():
    if not settings.jwt_secret: raise HTTPException(503,"Authentication is not configured: set JWT_SECRET.")
    return settings.jwt_secret
def access_token(user:User)->str:
    now=datetime.now(timezone.utc)
    return jwt.encode({'sub':str(user.id),'role':user.role,'iat':now,'exp':now+timedelta(minutes=settings.access_token_minutes),'type':'access'},_secret(),algorithm='HS256')
def new_refresh(): return secrets.token_urlsafe(48)
def current_user(creds:HTTPAuthorizationCredentials|None=Depends(bearer),db:Session=Depends(get_db)):
    if not creds: raise HTTPException(401,'Authentication required',headers={'WWW-Authenticate':'Bearer'})
    secret=_secret()
    try:
        claims=jwt.decode(creds.credentials,secret,algorithms=['HS256'])
        if claims.get('type')!='access': raise ValueError()
        user=db.get(User,int(claims['sub']))
    except Exception: user=None
    if not user: raise HTTPException(401,'Invalid or expired access token',headers={'WWW-Authenticate':'Bearer'})
    return user
def require_role(*roles):
    def dep(user:User=Depends(current_user)):
        if user.role not in roles: raise HTTPException(403,'Insufficient permissions')
        return user
    return dep
