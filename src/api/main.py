from datetime import datetime, timezone
import os
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr, Field
from agent1.repository import TrialRepository
from agent2.schemas import PatientInfo
from integration.pipeline import discover_and_screen
from agent3.agent import PatientCommunicationAgent
from agent3.schemas import ConversationState
from agent4.schemas import CoordinationRequest, CoordinationItem, DocumentRecord, AgentSource, ApprovalStatus
from agent4.workflow_manager import Agent4WorkflowManager
from integration.agent4_integration import Agent4IntegrationController

from database.mongodb import get_database
from .repositories import MongoStore
from .security import hash_password, read_token, sign_token, verify_password
from .agent3_state import encode_state, decode_state

app=FastAPI(title='Clinical-Trial-OS API', version='0.1.0', description='Role-scoped prototype API. Agent 2 results are preliminary and all final clinical decisions remain with authorized human reviewers.')
app.add_middleware(CORSMiddleware, allow_origins=os.getenv('CORS_ORIGINS','http://localhost:5173').split(','), allow_credentials=True, allow_methods=['*'], allow_headers=['*'])
store_factory=lambda: MongoStore(get_database())

class PatientRegistration(BaseModel):
    full_name:str=Field(min_length=2,max_length=120); email:EmailStr; password:str=Field(min_length=10); age:int=Field(gt=0,le=120); gender:str|None=None; phone:str=Field(min_length=5,max_length=30)
class AdminRegistration(BaseModel):
    full_name:str=Field(min_length=2,max_length=120); email:EmailStr; password:str=Field(min_length=10); organization:str=Field(min_length=2); designation:str=Field(min_length=2)
class Login(BaseModel): email:EmailStr; password:str; role:Literal['patient','admin']
class GrantAccess(BaseModel): user_id:str; trials:list[str]=Field(min_length=1)
class ApplicationIn(BaseModel): trial_id:str=Field(min_length=1)
class ConversationIn(BaseModel): trial_id:str=Field(min_length=1)
class MessageIn(BaseModel): message:str=Field(min_length=1,max_length=2000)
class ProfileUpdate(BaseModel): age:int|None=Field(default=None,gt=0,le=120); gender:str|None=None; phone:str|None=None
class ReviewIn(BaseModel): decision:Literal['approved','rejected','information_required']; note:str|None=None
class DocumentStatusIn(BaseModel): status:Literal['requested','received','under_review','verified','rejected']; verified_by:str|None=None
class AdminMessage(BaseModel): message:str=Field(min_length=3,max_length=2000); trial_id:str
class CoordinationIn(BaseModel): application_id:str; items:list[str]=Field(min_length=1)

def trial_repo():
    root=os.path.abspath(os.path.join(os.path.dirname(__file__),'..','..'))
    return TrialRepository.from_csv(os.path.join(root,'data','raw','indian_respiratory_trials_cleaned.csv'),os.path.join(root,'data','raw','trial_sites_cleaned.csv'))

def current_user(authorization:str|None=Header(default=None)):
    if not authorization or not authorization.startswith('Bearer '): raise HTTPException(401,'Authentication required.')
    try: uid,role=read_token(authorization[7:])
    except ValueError as e: raise HTTPException(401,str(e))
    user=store_factory().get('users','user_id',uid)
    if not user or user['role']!=role: raise HTTPException(401,'Invalid session.')
    if role=='admin' and user.get('authorization_status')!='authorized': raise HTTPException(403,'Administrator access is pending authorization.')
    return user

@app.get('/health')
def health():
    try:
        from database.mongodb import check_connection
        check_connection(); return {'status':'ok','database':'connected'}
    except Exception: raise HTTPException(503,'Database unavailable.')

@app.post('/auth/register/patient',status_code=201)
def register_patient(body:PatientRegistration):
    store=store_factory(); patient_id=store.new_id('PAT'); user_id=store.new_id('USR')
    user={'user_id':user_id,'email':str(body.email).lower(),'password_hash':hash_password(body.password),'role':'patient','created_at':store.now()}
    patient={'patient_id':patient_id,'user_id':user_id,'full_name':body.full_name,'email':user['email'],'age':body.age,'gender':body.gender,'phone':body.phone,'synthetic':False,'created_at':store.now()}
    try: store.insert('users',user); store.insert('patients',patient)
    except ValueError as e: raise HTTPException(409,str(e))
    return {'patient_id':patient_id,'message':'Registration complete. Please log in.'}

@app.post('/auth/register/admin',status_code=201)
def register_admin(body:AdminRegistration):
    store=store_factory(); user={'user_id':store.new_id('USR'),'email':str(body.email).lower(),'password_hash':hash_password(body.password),'role':'admin','full_name':body.full_name,'organization':body.organization,'designation':body.designation,'authorization_status':'pending','authorized_trials':[],'created_at':store.now()}
    try: store.insert('users',user)
    except ValueError as e: raise HTTPException(409,str(e))
    return {'user_id':user['user_id'],'authorization_status':'pending','message':'An authorized administrator must grant hospital and trial access.'}

@app.post('/auth/login')
def login(body:Login):
    user=store_factory().get('users','email',str(body.email).lower())
    if not user or user.get('role')!=body.role or not verify_password(body.password,user.get('password_hash','')): raise HTTPException(401,'Email, password, or role is incorrect.')
    if body.role=='admin' and user.get('authorization_status')!='authorized': raise HTTPException(403,'Administrator access is pending authorization.')
    return {'access_token':sign_token(user['user_id'],user['role']),'token_type':'bearer','role':user['role'],'user_id':user['user_id']}

@app.get('/auth/me')
def me(user=Depends(current_user)):
    return {k:v for k,v in user.items() if k not in {'_id','password_hash'}}

@app.post('/admin/authorize',status_code=200)
def authorize_admin(body:GrantAccess,actor=Depends(current_user)):
    if actor['role']!='admin' or not actor.get('can_authorize_admins'): raise HTTPException(403,'Only an explicitly delegated administrator can authorize accounts.')
    store=store_factory(); target=store.get('users','user_id',body.user_id)
    if not target or target.get('role')!='admin': raise HTTPException(404,'Pending administrator not found.')
    return store.update('users',{'user_id':body.user_id,'role':'admin'},{'authorization_status':'authorized','authorized_trials':body.trials,'authorized_by':actor['user_id'],'authorized_at':store.now()})

@app.post('/auth/logout')
def logout(user=Depends(current_user)): return {'message':'Logged out. Discard the bearer token.'}

def patient_for(user, store):
    patient=store.get('patients','user_id',user['user_id'])
    if not patient: raise HTTPException(404,'Patient profile not found.')
    return patient

def admin_can_access(admin, trial_id):
    if admin['role']!='admin' or trial_id not in admin.get('authorized_trials',[]): raise HTTPException(403,'No access to this trial.')

@app.get('/patient/profile')
def patient_profile(user=Depends(current_user)):
    if user['role']!='patient': raise HTTPException(403,'Patient role required.')
    return patient_for(user,store_factory())

@app.patch('/patient/profile')
def update_profile(body:ProfileUpdate,user=Depends(current_user)):
    if user['role']!='patient': raise HTTPException(403,'Patient role required.')
    patient=patient_for(user,store_factory()); changes=body.model_dump(exclude_unset=True)
    return store_factory().update('patients',{'patient_id':patient['patient_id']},changes)

@app.get('/patient/applications')
def patient_applications(user=Depends(current_user)):
    if user['role']!='patient': raise HTTPException(403,'Patient role required.')
    p=patient_for(user,store_factory()); return store_factory().list('applications',{'patient_id':p['patient_id']})

@app.get('/patient/dashboard')
def patient_dashboard(user=Depends(current_user)):
    if user['role']!='patient': raise HTTPException(403,'Patient role required.')
    store=store_factory(); patient=patient_for(user,store); pid=patient['patient_id']
    return {'patient':patient,'applications':store.list('applications',{'patient_id':pid}),'documents':store.list('documents',{'patient_id':pid}),'conversations':store.list('conversations',{'patient_id':pid}),'appointments':store.list('appointments',{'patient_id':pid}),'tasks':store.list('coordination_tasks',{'patient_id':pid})}

@app.get('/admin/dashboard')
def admin_dashboard(user=Depends(current_user)):
    if user['role']!='admin': raise HTTPException(403,'Administrator role required.')
    store=store_factory(); trials=user.get('authorized_trials',[])
    apps=store.list('applications',{'trial_id':{'$in':trials}}) if trials else []
    patient_ids=list(dict.fromkeys(a['patient_id'] for a in apps))
    return {'applications':apps,'patients':[p for p in store.list('patients') if p['patient_id'] in patient_ids],'documents':store.list('documents',{'trial_id':{'$in':trials}}) if trials else [],'tasks':store.list('coordination_tasks',{'trial_id':{'$in':trials}}) if trials else [],'counts':{'patients':len(patient_ids),'applications':len(apps),'pending':sum(a['status'] in ('application_submitted','pending_crc_review') for a in apps),'approved':sum(a['status']=='approved' for a in apps),'rejected':sum(a['status']=='rejected' for a in apps)}}

@app.get('/admin/patients/{patient_id}')
def admin_patient(patient_id:str,user=Depends(current_user)):
    if user['role']!='admin': raise HTTPException(403,'Administrator role required.')
    store=store_factory(); apps=store.list('applications',{'patient_id':patient_id})
    if not apps or any(a['trial_id'] not in user.get('authorized_trials',[]) for a in apps): raise HTTPException(404,'Patient not found in authorized trials.')
    patient=store.get('patients','patient_id',patient_id)
    return {'patient':patient,'applications':apps,'documents':store.list('documents',{'patient_id':patient_id}),'conversations':store.list('conversations',{'patient_id':patient_id}),'appointments':store.list('appointments',{'patient_id':patient_id}),'tasks':store.list('coordination_tasks',{'patient_id':patient_id})}

@app.post('/patient/applications',status_code=201)
def submit_application(body:ApplicationIn,user=Depends(current_user)):
    if user['role']!='patient': raise HTTPException(403,'Patient role required.')
    store=store_factory(); patient=patient_for(user,store); trial=trial_repo().get(body.trial_id)
    if not trial: raise HTTPException(404,'Trial not found.')
    rec={'application_id':store.new_id('APP'),'patient_id':patient['patient_id'],'trial_id':body.trial_id,'status':'application_submitted','screening_status':'not_started','created_at':store.now(),'updated_at':store.now(),'clinical_decision':'pending_human_review','synthetic_trial':trial.data_origin=='synthetic'}
    try: store.insert('applications',rec)
    except ValueError as e: raise HTTPException(409,'Application already exists for this trial.')
    return rec

@app.post('/admin/applications/{application_id}/review')
def review_application(application_id:str,body:ReviewIn,user=Depends(current_user)):
    if user['role']!='admin': raise HTTPException(403,'Administrator role required.')
    store=store_factory(); application=store.get('applications','application_id',application_id)
    if not application or application['trial_id'] not in user.get('authorized_trials',[]): raise HTTPException(404,'Application not found in authorized trials.')
    updated=store.update('applications',{'application_id':application_id,'status':{'$in':['application_submitted','pending_crc_review','information_required']}},{'status':body.decision,'reviewed_by':user['user_id'],'review_note':body.note,'reviewed_at':store.now()})
    if not updated: raise HTTPException(409,'Application is no longer awaiting review.')
    return updated

@app.post('/patient/documents',status_code=201)
async def upload_document(trial_id:str,document_name:str,file:UploadFile=File(...),user=Depends(current_user)):
    if user['role']!='patient': raise HTTPException(403,'Patient role required.')
    if file.content_type not in {'application/pdf','image/jpeg','image/png'}: raise HTTPException(415,'Only PDF, JPEG, and PNG documents are accepted.')
    payload=await file.read(10*1024*1024+1)
    if len(payload)>10*1024*1024: raise HTTPException(413,'Document exceeds 10 MiB.')
    store=store_factory(); patient=patient_for(user,store)
    if not any(a['trial_id']==trial_id for a in store.list('applications',{'patient_id':patient['patient_id']})): raise HTTPException(404,'Application not found.')
    record={'document_id':store.new_id('DOC'),'patient_id':patient['patient_id'],'trial_id':trial_id,'document_name':document_name,'filename':file.filename,'content_type':file.content_type,'size':len(payload),'content':payload,'status':'received','source':'patient_upload','created_at':store.now()}
    store.insert('documents',record)
    # Reassessment uses existing Agent 1/2 pipeline and current structured profile; uploads remain evidence, not verified facts.
    return {k:v for k,v in record.items() if k!='content'}

@app.get('/patient/documents')
def patient_documents(user=Depends(current_user)):
    if user['role']!='patient': raise HTTPException(403,'Patient role required.')
    return store_factory().list('documents',{'patient_id':patient_for(user,store_factory())['patient_id']})

@app.patch('/admin/documents/{document_id}')
def review_document(document_id:str,body:DocumentStatusIn,user=Depends(current_user)):
    if user['role']!='admin': raise HTTPException(403,'Administrator role required.')
    store=store_factory(); document=store.get('documents','document_id',document_id)
    if not document or document['trial_id'] not in user.get('authorized_trials',[]): raise HTTPException(404,'Document not found in authorized trials.')
    if body.status=='verified' and (not body.verified_by or body.verified_by.strip()!=user.get('user_id')): raise HTTPException(403,'Authenticated reviewer identity required.')
    fields={'status':body.status,'reviewed_by':user['user_id'],'updated_at':store.now()}
    return store.update('documents',{'document_id':document_id},fields)

@app.get('/patient/trials')
def discover_trials(disease:str,user=Depends(current_user)):
    if user['role']!='patient': raise HTTPException(403,'Patient role required.')
    patient=patient_for(user,store_factory()); stored=store_factory().get('screening_profiles','patient_id',patient['patient_id']) or {}
    info=PatientInfo(patient_id=patient['patient_id'],age=stored.get('age',patient.get('age')),sex=stored.get('sex',patient.get('gender')),diagnosis=disease,medications=stored.get('medications',[]),lab_values=stored.get('lab_values',{}),lab_units=stored.get('lab_units',{}))
    result=discover_and_screen(trial_repo(),info,disease=disease)
    return result.model_dump(mode='json')

@app.get('/patient/conversations')
def patient_conversations(user=Depends(current_user)):
    if user['role']!='patient': raise HTTPException(403,'Patient role required.')
    p=patient_for(user,store_factory()); return store_factory().list('conversations',{'patient_id':p['patient_id']})

@app.post('/patient/conversations',status_code=201)
def create_conversation(body:ConversationIn,user=Depends(current_user)):
    if user['role']!='patient': raise HTTPException(403,'Patient role required.')
    store=store_factory(); p=patient_for(user,store); apprec=store.get('applications','patient_trial',f"{p['patient_id']}|{body.trial_id}")
    if body.trial_id not in [x['trial_id'] for x in store.list('applications',{'patient_id':p['patient_id']})]: raise HTTPException(404,'Apply to this trial before opening its conversation.')
    conv={'conversation_id':store.new_id('CONV'),'patient_id':p['patient_id'],'trial_id':body.trial_id,'messages':[],'agent3_state':encode_state(ConversationState(patient_id=p['patient_id'])),'created_at':store.now(),'updated_at':store.now()}
    store.insert('conversations',conv); return conv

def conversation_access(conversation_id,user,store):
    conv=store.get('conversations','conversation_id',conversation_id)
    if not conv: raise HTTPException(404,'Conversation not found.')
    if user['role']=='patient':
        p=patient_for(user,store)
        if conv['patient_id']!=p['patient_id']: raise HTTPException(404,'Conversation not found.')
    else: admin_can_access(user,conv['trial_id'])
    return conv

@app.post('/admin/patients/{patient_id}/conversations')
def admin_open_conversation(patient_id:str,body:ConversationIn,user=Depends(current_user)):
    if user['role']!='admin': raise HTTPException(403,'Administrator role required.')
    store=store_factory(); admin_can_access(user,body.trial_id)
    apps=store.list('applications',{'patient_id':patient_id,'trial_id':body.trial_id})
    if not apps: raise HTTPException(404,'Patient is not associated with this authorized trial.')
    existing=store.db.conversations.find_one({'patient_id':patient_id,'trial_id':body.trial_id},{'_id':0})
    if existing: return existing
    conv={'conversation_id':store.new_id('CONV'),'patient_id':patient_id,'trial_id':body.trial_id,'messages':[],'agent3_state':encode_state(ConversationState(patient_id=patient_id)),'created_at':store.now(),'updated_at':store.now()}
    return store.insert('conversations',conv)

@app.get('/conversations/{conversation_id}')
def get_conversation(conversation_id:str,user=Depends(current_user)):
    conv=conversation_access(conversation_id,user,store_factory())
    return {k:v for k,v in conv.items() if k!='agent3_state'}

@app.post('/admin/patients/{patient_id}/documents/request')
def request_document(patient_id:str,body:AdminMessage,user=Depends(current_user)):
    if user['role']!='admin': raise HTTPException(403,'Administrator role required.')
    store=store_factory(); admin_can_access(user,body.trial_id)
    apprec=store.list('applications',{'patient_id':patient_id,'trial_id':body.trial_id})
    if not apprec: raise HTTPException(404,'Patient is not associated with this authorized trial.')
    conversation=admin_open_conversation(patient_id,ConversationIn(trial_id=body.trial_id),user)
    message={'message_id':store.new_id('MSG'),'sender_role':'admin','sender_id':user['user_id'],'patient_id':patient_id,'trial_id':body.trial_id,'conversation_id':conversation['conversation_id'],'text':body.message,'created_at':store.now(),'kind':'information_request'}
    store.append('conversations',{'conversation_id':conversation['conversation_id']},'messages',message)
    doc={'document_id':store.new_id('DOC'),'patient_id':patient_id,'trial_id':body.trial_id,'document_name':body.message,'status':'requested','requested_by':user['user_id'],'conversation_id':conversation['conversation_id'],'created_at':store.now()}
    store.insert('documents',doc); return {'conversation_id':conversation['conversation_id'],'message':message,'document':doc}

@app.post('/admin/applications/{application_id}/coordinate')
def coordinate_application(application_id:str,body:CoordinationIn,user=Depends(current_user)):
    if user['role']!='admin' or not user.get('can_coordinate'): raise HTTPException(403,'Authenticated CRC coordination permission required.')
    store=store_factory(); application=store.get('applications','application_id',application_id)
    if not application or application['trial_id'] not in user.get('authorized_trials',[]): raise HTTPException(404,'Application not found in authorized trials.')
    if application['status']!='approved': raise HTTPException(409,'CRC must approve the application before coordination.')
    request=CoordinationRequest(patient_id=application['patient_id'],trial_id=application['trial_id'],source_agent=AgentSource.CRC,approval_status=ApprovalStatus.APPROVED,approved_by=user['user_id'],pending_items=[CoordinationItem(item_id=store.new_id('ITEM'),description=x,source_agent=AgentSource.CRC) for x in body.items])
    report=Agent4WorkflowManager().start_coordination(request)
    for task in report.tasks: store.insert('coordination_tasks',task.model_dump(mode='json'))
    store.append('applications',{'application_id':application_id},'coordination_runs',{'approved_by':user['user_id'],'timestamp':store.now()})
    return report.model_dump(mode='json')

@app.post('/conversations/{conversation_id}/messages')
def post_message(conversation_id:str,body:MessageIn,user=Depends(current_user)):
    store=store_factory(); conv=conversation_access(conversation_id,user,store)
    sender='patient' if user['role']=='patient' else 'admin'; sender_id=conv['patient_id'] if sender=='patient' else user['user_id']
    if sender=='admin':
        message={'message_id':store.new_id('MSG'),'sender_role':'admin','sender_id':sender_id,'patient_id':conv['patient_id'],'trial_id':conv['trial_id'],'conversation_id':conversation_id,'text':body.message,'created_at':store.now(),'kind':'information_request'}
        store.append('conversations',{'conversation_id':conversation_id},'messages',message)
        return {'message':message,'agent_reply':None}
    # The actual Agent 3 runs against the real bundled trial repository.
    state=decode_state(conv['agent3_state']); agent=PatientCommunicationAgent(trial_repo(),patient_id=conv['patient_id']); agent.state=state
    reply=agent.handle(body.message)
    timestamp=store.now(); user_message={'message_id':store.new_id('MSG'),'sender_role':'patient','sender_id':user['user_id'],'patient_id':conv['patient_id'],'trial_id':conv['trial_id'],'conversation_id':conversation_id,'text':body.message,'created_at':timestamp,'kind':'patient_message'}
    agent_message={'message_id':store.new_id('MSG'),'sender_role':'agent3','sender_id':'agent3','patient_id':conv['patient_id'],'trial_id':conv['trial_id'],'conversation_id':conversation_id,'text':reply.message,'created_at':timestamp,'kind':'agent_response','status':reply.status}
    store.append('conversations',{'conversation_id':conversation_id},'messages',user_message); store.append('conversations',{'conversation_id':conversation_id},'messages',agent_message)
    state_dump=encode_state(agent.state); store.update('conversations',{'conversation_id':conversation_id},{'agent3_state':state_dump,'updated_at':timestamp})
    return {'message':user_message,'agent_reply':agent_message,'report':reply.report.model_dump(mode='json') if reply.report else None}
