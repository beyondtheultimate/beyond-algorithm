from datetime import datetime
from typing import Literal,Any
from pydantic import BaseModel,EmailStr,Field,ConfigDict
class UserOut(BaseModel):
    id:int; name:str; email:EmailStr; role:str; institution:str|None; created_at:datetime
    model_config=ConfigDict(from_attributes=True)
class Signup(BaseModel):
    name:str=Field(min_length=1,max_length=120); email:EmailStr; password:str=Field(min_length=8,max_length=256)
    role:Literal['student','teacher']; institution:str|None=Field(default=None,max_length=180); classroom_code:str|None=None
class Login(BaseModel): email:EmailStr; password:str
class ProfilePatch(BaseModel): name:str=Field(min_length=1,max_length=120)
class ResetRequest(BaseModel): email:EmailStr
class ResetComplete(BaseModel): token:str; password:str=Field(min_length=8,max_length=256)
class RoomCreate(BaseModel): name:str=Field(min_length=1,max_length=120)
class JoinRoom(BaseModel): code:str=Field(min_length=4,max_length=12)
class AnnouncementIn(BaseModel): title:str=Field(min_length=1,max_length=180); body:str=Field(min_length=1,max_length=10000)
class QuestionIn(BaseModel):
    kind:Literal['single_choice','multi_choice','short_answer']; prompt:str=Field(min_length=1,max_length=3000)
    options:list[str]|None=None; answer:Any; explanation:str=''; points:float=Field(default=1,gt=0,le=100)
class ItemCreate(BaseModel):
    classroom_id:int; lab_id:str; kind:Literal['assignment','quiz']; title:str=Field(min_length=1,max_length=180)
    instructions:str=''; due_at:datetime|None=None; published:bool=False; duration_minutes:int=Field(default=30,ge=1,le=240)
    questions:list[QuestionIn]=Field(default_factory=list)
class PublishIn(BaseModel): published:bool
class SittingStart(BaseModel): pass
class SubmissionIn(BaseModel): answers:dict[str,Any]=Field(default_factory=dict); response_text:str|None=Field(default=None,max_length=20000)
class FeedbackIn(BaseModel): feedback:str=Field(min_length=1,max_length=10000)
class ExperimentIn(BaseModel): lab_id:str; result:str=Field(min_length=1,max_length=5000); prediction:str=''
class ChatIn(BaseModel): lab_id:str; message:str=Field(min_length=1,max_length=4000); context:dict[str,Any]=Field(default_factory=dict)
