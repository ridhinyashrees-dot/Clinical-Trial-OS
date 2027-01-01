from datetime import datetime, timezone
import os
from pathlib import Path
from typing import Literal
from fastapi.responses import Response
from urllib.parse import quote
from fastapi import Depends, FastAPI, Header, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr, Field
from dotenv import load_dotenv
from agent1.repository import TrialRepository
from agent2.schemas import PatientInfo
from integration.pipeline import discover_and_screen
from agent3.agent import PatientCommunicationAgent
from agent3.llm import GeminiBackend
from agent3.schemas import ConversationState
from agent4.schemas import CoordinationRequest, CoordinationItem, DocumentRecord, AgentSource, ApprovalStatus
from agent4.workflow_manager import Agent4WorkflowManager
from integration.agent4_integration import Agent4IntegrationController
from agent4.request_manager import PatientRequestManager
from agent4.request_interpreter import (
    RequestInterpreter,
    RequestInterpreterError,
)
from agent3.request_responder import PatientRequestResponder
from database.mongodb import get_database
from .repositories import MongoStore
from .security import hash_password, read_token, sign_token, verify_password
from .agent3_state import encode_state, decode_state
from .medical_context import get_patient_medical_context
from agent3.schemas import Language

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(dotenv_path=PROJECT_ROOT / '.env')

from .screening_sync import (
    save_screening_profile,
    screen_application,
    rescreen_patient_applications
)

app=FastAPI(title='Clinical-Trial-OS API', version='0.1.0', description='Role-scoped prototype API. Agent 2 results are preliminary and all final clinical decisions remain with authorized human reviewers.')
app.add_middleware(CORSMiddleware, allow_origins=os.getenv('CORS_ORIGINS','http://localhost:5173').split(','), allow_credentials=True, allow_methods=['*'], allow_headers=['*'])
store_factory=lambda: MongoStore(get_database())

class PatientRegistration(BaseModel):
    full_name:str=Field(min_length=2,max_length=120); email:EmailStr; password:str=Field(min_length=10); age:int=Field(gt=0,le=120); gender:str|None=None; phone:str=Field(min_length=5,max_length=30)
class AdminRegistration(BaseModel):
    full_name:str=Field(min_length=2,max_length=120); email:EmailStr; password:str=Field(min_length=10); organization:str=Field(min_length=2); designation:str=Field(min_length=2)
class Login(BaseModel): email:EmailStr; password:str; role:Literal['patient','admin']
class GoogleLogin(BaseModel):
    credential: str = Field(min_length=20, max_length=8192)
    role: Literal['patient', 'admin'] = 'patient'
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    age: int | None = Field(default=None, gt=0, le=120)
    gender: str | None = Field(default=None, max_length=80)
    phone: str | None = Field(default=None, min_length=5, max_length=30)
class GrantAccess(BaseModel): user_id:str; trials:list[str]=Field(min_length=1)
class ApplicationIn(BaseModel): trial_id:str=Field(min_length=1)
class ConversationIn(BaseModel): trial_id:str=Field(min_length=1)
class MessageIn(BaseModel): message:str=Field(min_length=1,max_length=2000)
class ProfileUpdate(BaseModel): age:int|None=Field(default=None,gt=0,le=120); gender:str|None=None; phone:str|None=None
class ReviewIn(BaseModel):
    decision: Literal[
        "approved",
        "rejected",
        "information_required"
    ]

    note: str | None = Field(
        default=None,
        max_length=2000
    )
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

@app.post('/auth/google')
def google_login(body: GoogleLogin):
    """Verify a Google ID token and sign in or register a patient."""
    from google.auth.exceptions import GoogleAuthError
    from google.auth.transport.requests import Request
    from google.oauth2 import id_token

    client_id = os.getenv('GOOGLE_CLIENT_ID', '').strip()
    if not client_id:
        raise HTTPException(503, 'Backend Google sign-in is not configured: GOOGLE_CLIENT_ID is missing from the project .env file.')
    try:
        claims = id_token.verify_oauth2_token(body.credential, Request(), client_id)
    except (ValueError, GoogleAuthError):
        raise HTTPException(401, 'Invalid Google credentials. Please try again.')
    except Exception:
        raise HTTPException(503, 'Google authentication could not be verified. Please try again.')

    email = str(claims.get('email', '')).strip().lower()
    subject = claims.get('sub')
    if not email or not subject or claims.get('email_verified') is not True:
        raise HTTPException(401, 'Google did not provide a verified email address.')

    store = store_factory()
    user = store.get('users', 'email', email)
    if body.role == 'admin':
        if not user or user.get('role') != 'admin':
            raise HTTPException(403, 'No registered administrator account was found for this Google email. Register or sign in with an administrator account using email and password.')
        if user.get('authorization_status') != 'authorized':
            raise HTTPException(403, 'Administrator account is not authorized yet. Google sign-in cannot approve administrators.')
        raise HTTPException(403, 'Role mismatch. Administrators must use the existing email and password sign-in.')
    if user:
        if user.get('role') != 'patient':
            raise HTTPException(403, 'Role mismatch. Google sign-in is available for patient accounts only.')
        return {'access_token': sign_token(user['user_id'], user['role']), 'token_type': 'bearer', 'role': user['role'], 'user_id': user['user_id']}

    age = body.age
    phone = (body.phone or '').strip()
    if age is None or len(phone) < 5 or len(str(claims.get('name') or '').strip()) < 2:
        return {'needs_profile': True, 'email': email, 'full_name': str(claims.get('name') or '').strip()}

    patient_id = store.new_id('PAT')
    user_id = store.new_id('USR')
    full_name = (body.full_name or str(claims.get('name') or '')).strip()
    if len(full_name) < 2:
        raise HTTPException(422, 'Please provide your full name to complete patient registration.')
    user_record = {'user_id': user_id, 'email': email, 'password_hash': '', 'role': 'patient', 'auth_provider': 'google', 'google_sub': subject, 'created_at': store.now()}
    patient_record = {'patient_id': patient_id, 'user_id': user_id, 'full_name': full_name, 'email': email, 'age': age, 'gender': body.gender, 'phone': phone, 'synthetic': False, 'created_at': store.now()}
    try:
        store.insert('users', user_record)
        store.insert('patients', patient_record)
    except ValueError:
        # Concurrent requests can race on the unique email index. Never create a duplicate.
        existing = store.get('users', 'email', email)
        if existing and existing.get('role') == 'patient':
            return {'access_token': sign_token(existing['user_id'], existing['role']), 'token_type': 'bearer', 'role': existing['role'], 'user_id': existing['user_id']}
        raise HTTPException(409, 'An account with this email already exists. Please sign in.')
    return {'access_token': sign_token(user_id, 'patient'), 'token_type': 'bearer', 'role': 'patient', 'user_id': user_id}

@app.get('/auth/me')
def me(user=Depends(current_user)):
    return {k:v for k,v in user.items() if k not in {'_id','password_hash'}}

@app.post('/admin/authorize',status_code=200)
def authorize_admin(body:GrantAccess,actor=Depends(current_user)):
    if actor['role']!='admin' or not actor.get('can_authorize_admins'): raise HTTPException(403,'Only an explicitly delegated administrator can authorize accounts.')
    store=store_factory(); target=store.get('users','user_id',body.user_id)
    if not target or target.get('role')!='admin': raise HTTPException(404,'Pending administrator not found.')
    updated = store.update(
        "users",
        {
            "user_id": body.user_id,
            "role": "admin"
        },
        {
            "authorization_status": "authorized",
            "authorized_trials": body.trials,
            "authorized_by": actor["user_id"],
            "authorized_at": store.now()
        }
    )

    if not updated:
        raise HTTPException(
            404,
            "Administrator not found."
        )

    return {
        key: value
        for key, value in updated.items()
        if key not in ("_id", "password_hash")
    }
@app.post('/auth/logout')
def logout(user=Depends(current_user)): return {'message':'Logged out. Discard the bearer token.'}

def patient_for(user, store):
    patient=store.get('patients','user_id',user['user_id'])
    if not patient: raise HTTPException(404,'Patient profile not found.')
    return patient

def medical_record_context(user):
    if user["role"] != "patient":
        raise HTTPException(
            status_code=403,
            detail="Patient access required."
        )

    store = store_factory()
    patient = patient_for(user, store)

    return store, patient["patient_id"]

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
def admin_patient(
    patient_id: str,
    user=Depends(current_user)
):
    if user["role"] != "admin":
        raise HTTPException(
            403,
            "Administrator role required."
        )

    if user.get("authorization_status") != "authorized":
        raise HTTPException(
            403,
            "Administrator authorization required."
        )

    store = store_factory()

    authorized_trials = user.get(
        "authorized_trials",
        []
    )

    applications = store.list(
        "applications",
        {
            "patient_id": patient_id,
            "trial_id": {
                "$in": authorized_trials
            }
        }
    )

    if not applications:
        raise HTTPException(
            404,
            "Patient not found in authorized trials."
        )

    patient = store.get(
        "patients",
        "patient_id",
        patient_id
    )

    if not patient:
        raise HTTPException(
            404,
            "Patient profile not found."
        )

    permitted_trials = list({
        application["trial_id"]
        for application in applications
        if application["trial_id"] != "GENERAL"
    })

    scope = {
        "patient_id": patient_id,
        "trial_id": {
            "$in": permitted_trials
        }
    }

    safe_patient = {
        key: patient.get(key)
        for key in (
            "patient_id",
            "full_name",
            "age",
            "gender"
        )
    }

    conversations = list(
        store.db.conversations.find(
            scope,
            {
                "_id": 0,
                "conversation_id": 1,
                "trial_id": 1,
                "patient_id": 1,
                "created_at": 1,
                "updated_at": 1
            }
        ).sort("created_at", -1)
    )

    documents = list(
        store.db.documents.find(
            scope,
            {
                "_id": 0,
                "content": 0
            }
        ).sort("created_at", -1)
    )

    requests = store.list(
        "patient_requests",
        {
            **scope,
            "requested_by": user["user_id"],
            "status": {
                "$ne": "draft"
            }
        }
    )

    return {
        "patient": safe_patient,
        "applications": applications,
        "documents": documents,
        "conversations": conversations,
        "appointments": store.list(
            "appointments",
            scope
        ),
        "tasks": store.list(
            "coordination_tasks",
            scope
        ),
        "requests": requests
    }

@app.post('/patient/applications',status_code=201)

def submit_application(
    body: ApplicationIn,
    user=Depends(current_user)
):
    if user["role"] != "patient":
        raise HTTPException(
            403,
            "Patient role required."
        )

    store = store_factory()
    patient = patient_for(user, store)
    repo = trial_repo()

    trial = repo.get(body.trial_id)

    if not trial:
        raise HTTPException(
            404,
            "Trial not found."
        )

    rec = {
        "application_id": store.new_id("APP"),
        "patient_id": patient["patient_id"],
        "trial_id": body.trial_id,
        "status": "application_submitted",
        "screening_status": "not_started",
        "created_at": store.now(),
        "updated_at": store.now(),
        "clinical_decision": "pending_human_review",
        "synthetic_trial": "synthetic" in str(
    trial.data_origin or ""
).strip().lower()
    }

    try:
        store.insert("applications", rec)

    except ValueError:
        raise HTTPException(
            409,
            "Application already exists for this trial."
        )

    try:
        screen_application(store, repo, rec)

    except Exception:
        # Application remains submitted.
        # Screening can be retried separately.
        store.db.applications.update_one(
            {
                "application_id": rec["application_id"],
                "screening_status": "not_started"
            },
            {
                "$set": {
                    "screening_status": "screening_error"
                }
            }
        )

    return store.get(
        "applications",
        "application_id",
        rec["application_id"]
    )



@app.post('/admin/applications/{application_id}/review')
def review_application(
    application_id: str,
    body: ReviewIn,
    user=Depends(current_user)
):
    if user["role"] != "admin":
        raise HTTPException(
            403,
            "Administrator role required."
        )

    if user.get("authorization_status") != "authorized":
        raise HTTPException(
            403,
            "Administrator authorization required."
        )

    store = store_factory()

    application = store.get(
        "applications",
        "application_id",
        application_id
    )

    if (
        not application
        or application["trial_id"] not in
        user.get("authorized_trials", [])
    ):
        raise HTTPException(
            404,
            "Application not found in authorized trials."
        )

    allowed_statuses = [
        "application_submitted",
        "pending_crc_review",
        "information_required"
    ]

    if application["status"] not in allowed_statuses:
        raise HTTPException(
            409,
            "Application is no longer awaiting review."
        )

    note = (body.note or "").strip()

    if body.decision in (
        "rejected",
        "information_required"
    ) and not note:
        raise HTTPException(
            422,
            "Provide a reason for this decision."
        )

    clinical_decisions = {
        "approved": "approved",
        "rejected": "rejected",
        "information_required": "pending_human_review"
    }

    now = store.now()

    changes = {
        "status": body.decision,
        "clinical_decision":
            clinical_decisions[body.decision],
        "reviewed_by": user["user_id"],
        "review_note": note,
        "reviewed_at": now,
        "updated_at": now
    }

    updated = store.update(
        "applications",
        {
            "application_id": application_id,
            "trial_id": {
                "$in": user.get("authorized_trials", [])
            },
            "status": application["status"],
            "updated_at": application["updated_at"]
        },
        changes
    )

    if not updated:
        raise HTTPException(
            409,
            "Application changed. Refresh and try again."
        )

    return updated


@app.post('/patient/documents',status_code=201)
async def upload_document(trial_id:str,document_name:str,file:UploadFile=File(...),user=Depends(current_user)):
    if user['role']!='patient': raise HTTPException(403,'Patient role required.')
    if file.content_type not in {'application/pdf','image/jpeg','image/png'}: raise HTTPException(415,'Only PDF, JPEG, and PNG documents are accepted.')
    try:
        payload = await file.read(10 * 1024 * 1024 + 1)
    finally:
        await file.close()

    if not payload:
        raise HTTPException(
            422,
            "Uploaded document is empty."
        )

    if len(payload) > 10 * 1024 * 1024:
        raise HTTPException(
            413,
            "Document exceeds 10 MiB."
        )

    if not valid_report_signature(
        payload,
        file.content_type
    ):
        raise HTTPException(
            415,
            "File content does not match its declared type."
        )

    document_name = document_name.strip()

    if not 2 <= len(document_name) <= 200:
        raise HTTPException(
            422,
            "Document name must contain 2 to 200 characters."
        )
    store=store_factory(); patient=patient_for(user,store)
    if not any(a['trial_id']==trial_id for a in store.list('applications',{'patient_id':patient['patient_id']})): raise HTTPException(404,'Application not found.')
    record={'document_id':store.new_id('DOC'),'patient_id':patient['patient_id'],'trial_id':trial_id,'document_name':document_name,'filename':file.filename,'content_type':file.content_type,'size':len(payload),'content':payload,'status':'received','source':'patient_upload','created_at':store.now()}
    store.insert('documents',record)
    # Reassessment uses existing Agent 1/2 pipeline and current structured profile; uploads remain evidence, not verified facts.
    return {
    k: v for k, v in record.items()
    if k not in ('_id', 'content')
}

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
    updated = store.update(
        'documents',
        {'document_id': document_id},
        fields
    )

    if updated is None:
        raise HTTPException(404, 'Document not found.')

    return {
        k: v for k, v in updated.items()
        if k not in ('_id', 'content')
    }
@app.get('/patient/trials')
def discover_trials(disease:str,user=Depends(current_user)):
    if user['role']!='patient': raise HTTPException(403,'Patient role required.')
    patient=patient_for(user,store_factory()); stored=store_factory().get('screening_profiles','patient_id',patient['patient_id']) or {}
    info = PatientInfo(
        patient_id=patient["patient_id"],
        age=stored.get("age", patient.get("age")),
        sex=stored.get("sex", patient.get("gender")),
        diagnosis=disease,
        medications=stored.get("medications", []),
        medication_history_complete=stored.get(
            "medication_history_complete"
        ),
        lab_values=stored.get("lab_values", {}),
        lab_units=stored.get("lab_units", {})
    )
    result=discover_and_screen(trial_repo(),info,disease=disease)
    return result.model_dump(mode='json')

@app.get('/patient/conversations')
def patient_conversations(
    user=Depends(current_user)
):

    if user["role"] != "patient":

        raise HTTPException(
            403,
            "Patient role required."
        )

    store = store_factory()

    patient = patient_for(
        user,
        store
    )

    return list(
        store.db.conversations.find(
            {
                "patient_id":
                    patient["patient_id"]
            },
            {
                "_id": 0,
                "agent3_state": 0
            }
        ).sort("created_at", -1)
    )
@app.post('/patient/conversations', status_code=201)
def create_conversation(
    body: ConversationIn,
    user=Depends(current_user)
):
    if user['role'] != 'patient':
        raise HTTPException(403, 'Patient role required.')

    store = store_factory()
    patient = patient_for(user, store)

    patient_id = patient['patient_id']
    trial_id = body.trial_id.strip()

    if not trial_id:
        raise HTTPException(422, 'Trial ID is required.')

    is_general = trial_id == 'GENERAL'

    # Trial-specific conversations require an application.
    if not is_general:
        applications = store.list(
            'applications',
            {
                'patient_id': patient_id,
                'trial_id': trial_id
            }
        )

        if not applications:
            raise HTTPException(
                404,
                'Apply to this trial before opening its conversation.'
            )

    # Reuse the existing conversation.
    existing = store.list(
        'conversations',
        {
            'patient_id': patient_id,
            'trial_id': trial_id
        }
    )

    if existing:
        return {
            k: v
            for k, v in existing[0].items()
            if k != 'agent3_state'
        }

    # Initialize Agent 3 conversation state.
    timestamp = store.now()

    conversation = {
        'conversation_id': store.new_id('CONV'),
        'patient_id': patient_id,
        'trial_id': trial_id,
        'conversation_type': (
            'general' if is_general else 'trial_specific'
        ),
        'messages': [],
        'agent3_state': encode_state(
            ConversationState(patient_id=patient_id)
        ),
        'created_at': timestamp,
        'updated_at': timestamp
    }

    store.insert('conversations', conversation)

    return {
        k: v
        for k, v in conversation.items()
        if k not in ('_id', 'agent3_state')
    }

def conversation_access(conversation_id, user, store):
    conv = store.get(
        'conversations',
        'conversation_id',
        conversation_id
    )

    if not conv:
        raise HTTPException(404, 'Conversation not found.')

    if user['role'] == 'patient':
        patient = patient_for(user, store)

        if conv['patient_id'] != patient['patient_id']:
            raise HTTPException(
                404,
                'Conversation not found.'
            )

    elif user['role'] == 'admin':

        if conv['trial_id'] == 'GENERAL':
            raise HTTPException(
                403,
                'Private AI Assistant conversation.'
            )

        admin_can_access(user, conv['trial_id'])

    else:
        raise HTTPException(403, 'Access denied.')

    return conv

@app.post('/admin/patients/{patient_id}/conversations')
def admin_open_conversation(
    patient_id: str,
    body: ConversationIn,
    user=Depends(current_user)
):

    authorized_trials = admin_trial_scope(user)

    trial_id = body.trial_id.strip()

    if (
        trial_id == "GENERAL"
        or trial_id not in authorized_trials
    ):

        raise HTTPException(
            404,
            "Authorized trial not found."
        )

    store = store_factory()

    application = store.db.applications.find_one(
        {
            "patient_id": patient_id,
            "trial_id": trial_id
        }
    )

    if not application:

        raise HTTPException(
            404,
            "Patient is not associated with this trial."
        )

    existing = store.db.conversations.find_one(
        {
            "patient_id": patient_id,
            "trial_id": trial_id
        },
        {
            "_id": 0,
            "agent3_state": 0
        }
    )

    if existing:
        return existing

    now = store.now()

    conversation = {

        "conversation_id":
            store.new_id("CONV"),

        "patient_id":
            patient_id,

        "trial_id":
            trial_id,

        "messages": [],

        "agent3_state":
            encode_state(
                ConversationState(
                    patient_id=patient_id
                )
            ),

        "created_at": now,

        "updated_at": now

    }

    store.insert(
        "conversations",
        conversation
    )

    return {
        key: value
        for key, value in conversation.items()
        if key not in (
            "_id",
            "agent3_state"
        )
    }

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
    store.insert('documents', doc)

    return {
        'conversation_id': conversation['conversation_id'],
        'message': message,
        'document': {
            k: v for k, v in doc.items()
            if k not in ('_id', 'content')
        }
    }
@app.post('/admin/applications/{application_id}/coordinate')
def coordinate_application(application_id:str,body:CoordinationIn,user=Depends(current_user)):
    if user['role']!='admin' or not user.get('can_coordinate'): raise HTTPException(403,'Authenticated CRC coordination permission required.')
    store=store_factory(); application=store.get('applications','application_id',application_id)
    if not application or application['trial_id'] not in user.get('authorized_trials',[]): raise HTTPException(404,'Application not found in authorized trials.')
    if application['status']!='approved': raise HTTPException(409,'CRC must approve the application before coordination.')
    if application.get(
        "participation_status",
        "consent_pending"
    ) in ("withdrawn", "completed"):
        raise HTTPException(
            409,
            "Participation has ended. "
            "New coordination cannot be started."
        )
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
    state = decode_state(conv['agent3_state'])
    preferred_language = {
        "english": Language.EN,
        "tamil": Language.TA,
        "tanglish": Language.TANGLISH
    }.get(user.get("language"))

    if preferred_language is not None:
        state.language = preferred_language

    backend = (
        GeminiBackend()
        if (
            os.getenv("AGENT3_USE_GEMINI", "0") == "1"
            and os.getenv("AGENT3_SYNTHETIC_DEMO", "0") == "1"
        )
        else None
    )

    medical_context = None

    patient = patient_for(user, store)

    if (
        patient["patient_id"] != conv["patient_id"]
        or state.patient_id != patient["patient_id"]
    ):
        raise HTTPException(
            status_code=403,
            detail="Patient context mismatch."
        )

    if conv["trial_id"] == "GENERAL":
        medical_context = get_patient_medical_context(
            store,
            patient["patient_id"]
        )

    agent = PatientCommunicationAgent(
        repo=trial_repo(),
        backend=backend,
        patient_id=conv["patient_id"],
        medical_context=medical_context,
    )

    agent.state = state
    reply = agent.handle(body.message)
    timestamp=store.now(); user_message={'message_id':store.new_id('MSG'),'sender_role':'patient','sender_id':user['user_id'],'patient_id':conv['patient_id'],'trial_id':conv['trial_id'],'conversation_id':conversation_id,'text':body.message,'created_at':timestamp,'kind':'patient_message'}
    agent_message={'message_id':store.new_id('MSG'),'sender_role':'agent3','sender_id':'agent3','patient_id':conv['patient_id'],'trial_id':conv['trial_id'],'conversation_id':conversation_id,'text':reply.message,'created_at':timestamp,'kind':'agent_response','status':reply.status}
    store.append('conversations',{'conversation_id':conversation_id},'messages',user_message); store.append('conversations',{'conversation_id':conversation_id},'messages',agent_message)
    state_dump=encode_state(agent.state); store.update('conversations',{'conversation_id':conversation_id},{'agent3_state':state_dump,'updated_at':timestamp})
    return {'message':user_message,'agent_reply':agent_message,'report':reply.report.model_dump(mode='json') if reply.report else None}



# ==========================================
# AI-ASSISTED PATIENT REQUEST WORKFLOW
# ==========================================


class RequestInstructionIn(BaseModel):
    instruction: str = Field(
        min_length=1,
        max_length=2000,
    )


class PatientRequestResponseIn(BaseModel):
    response: str | None = Field(
        default=None,
        max_length=2000,
    )
    document_id: str | None = None


def request_manager():
    return PatientRequestManager(store_factory())


def authorized_request_application(
    application_id,
    user,
    store,
):
    if user["role"] != "admin":
        raise HTTPException(
            403,
            "Administrator role required.",
        )

    if user.get("authorization_status") != "authorized":
        raise HTTPException(
            403,
            "Administrator authorization required.",
        )

    application = store.get(
        "applications",
        "application_id",
        application_id,
    )

    if (
        not application
        or application["trial_id"]
        not in user.get("authorized_trials", [])
    ):
        raise HTTPException(
            404,
            "Application not found in authorized trials.",
        )

    return application


def get_authorized_admin_request(
    request_id,
    user,
    manager,
):
    try:
        request = manager.get_request(request_id)

    except KeyError:
        raise HTTPException(404, "Request not found.")

    authorized_request_application(
        request["application_id"],
        user,
        manager.store,
    )

    if request["requested_by"] != user["user_id"]:
        raise HTTPException(404, "Request not found.")

    return request


# ------------------------------------------
# ADMIN: AI INTERPRETATION AND DRAFT CREATION
# ------------------------------------------


@app.post(
    "/admin/applications/{application_id}/requests/interpret"
)
def interpret_patient_request(
    application_id: str,
    body: RequestInstructionIn,
    user=Depends(current_user),
):
    store = store_factory()

    application = authorized_request_application(
        application_id,
        user,
        store,
    )

    if application["status"] in {
        "rejected",
        "withdrawn",
        "completed",
    }:
        raise HTTPException(
            409,
            "Application is no longer active.",
        )

    try:
        interpretation = RequestInterpreter().interpret(
            body.instruction
        )

    except RequestInterpreterError as exc:
        raise HTTPException(503, str(exc))

    except ValueError as exc:
        raise HTTPException(422, str(exc))

    manager = PatientRequestManager(store)

    drafts = manager.create_drafts(
        application,
        user["user_id"],
        interpretation.items,
    )

    return {
        "summary": interpretation.summary,
        "clarification": interpretation.clarification,
        "application_id": application_id,
        "patient_id": application["patient_id"],
        "trial_id": application["trial_id"],
        "requests": drafts,
        "confirmation_required": bool(drafts),
    }


# ------------------------------------------
# ADMIN: CONFIRM AND SEND REQUEST
# ------------------------------------------


@app.post("/admin/requests/{request_id}/confirm")
def confirm_patient_request(
    request_id: str,
    user=Depends(current_user),
):
    manager = request_manager()

    request = get_authorized_admin_request(
        request_id,
        user,
        manager,
    )

    application = authorized_request_application(
        request["application_id"],
        user,
        manager.store,
    )

    if application["status"] in {
        "rejected",
        "withdrawn",
        "completed",
    }:
        raise HTTPException(
            409,
            "Application is no longer active.",
        )

    patient = manager.store.get(
        "patients",
        "patient_id",
        request["patient_id"],
    )

    if not patient:
        raise HTTPException(404, "Patient not found.")

    try:
        return manager.confirm(
            request_id,
            user["user_id"],
            patient["user_id"],
        )

    except PermissionError as exc:
        raise HTTPException(403, str(exc))

    except ValueError as exc:
        raise HTTPException(409, str(exc))


# ------------------------------------------
# ADMIN: LIST REQUESTS
# ------------------------------------------


@app.get("/admin/requests")
def list_admin_requests(
    user=Depends(current_user),
):
    if (
        user["role"] != "admin"
        or user.get("authorization_status") != "authorized"
    ):
        raise HTTPException(
            403,
            "Authorized administrator required.",
        )

    return request_manager().admin_requests(
        user["user_id"],
        user.get("authorized_trials", []),
    )


# ------------------------------------------
# PATIENT: VIEW REQUESTS
# ------------------------------------------


@app.get("/patient/requests")
def list_patient_requests(
    user=Depends(current_user),
):
    if user["role"] != "patient":
        raise HTTPException(
            403,
            "Patient role required.",
        )

    manager = request_manager()

    patient = patient_for(
        user,
        manager.store,
    )

    return manager.patient_requests(
        patient["patient_id"]
    )


# ------------------------------------------
# PATIENT: SUBMIT RESPONSE
# ------------------------------------------


@app.post("/patient/requests/{request_id}/respond")
def respond_to_patient_request(
    request_id: str,
    body: PatientRequestResponseIn,
    user=Depends(current_user),
):
    if user["role"] != "patient":
        raise HTTPException(
            403,
            "Patient role required.",
        )

    manager = request_manager()

    patient = patient_for(
        user,
        manager.store,
    )

    try:
        return manager.respond(
            request_id=request_id,
            patient_id=patient["patient_id"],
            response=body.response,
            document_id=body.document_id,
        )

    except KeyError:
        raise HTTPException(404, "Request not found.")

    except PermissionError:
        raise HTTPException(404, "Request not found.")

    except ValueError as exc:
        raise HTTPException(409, str(exc))


# ------------------------------------------
# ADMIN: REVIEW PATIENT RESPONSE
# ------------------------------------------


@app.post("/admin/requests/{request_id}/review")
def review_patient_request(
    request_id: str,
    user=Depends(current_user),
):
    manager = request_manager()

    get_authorized_admin_request(
        request_id,
        user,
        manager,
    )

    try:
        return manager.review(
            request_id,
            user["user_id"],
        )

    except PermissionError as exc:
        raise HTTPException(403, str(exc))

    except ValueError as exc:
        raise HTTPException(409, str(exc))


# ------------------------------------------
# NOTIFICATIONS: CURRENT USER ONLY
# ------------------------------------------


@app.get("/notifications")
def list_notifications(
    user=Depends(current_user),
):
    manager = request_manager()

    result = manager.notifications(
        user["user_id"]
    )

    if user["role"] == "admin":
        if user.get("authorization_status") != "authorized":
            raise HTTPException(403, "Authorization required.")

        allowed_trials = user.get("authorized_trials", [])

        result["notifications"] = [
            notification
            for notification in result["notifications"]
            if notification["trial_id"] in allowed_trials
        ]

        result["unread_count"] = sum(
            not notification["is_read"]
            for notification in result["notifications"]
        )

    return result


@app.patch("/notifications/{notification_id}/read")
def read_notification(
    notification_id: str,
    user=Depends(current_user),
):
    manager = request_manager()

    notification = manager.store.get(
        "notifications",
        "notification_id",
        notification_id,
    )

    if (
        not notification
        or notification["recipient_user_id"] != user["user_id"]
    ):
        raise HTTPException(404, "Notification not found.")

    if user["role"] == "admin":
        if (
            user.get("authorization_status") != "authorized"
            or notification["trial_id"]
            not in user.get("authorized_trials", [])
        ):
            raise HTTPException(404, "Notification not found.")

    try:
        return manager.mark_read(
            notification_id,
            user["user_id"],
        )

    except KeyError:
        raise HTTPException(404, "Notification not found.")




class RequestChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


@app.post("/patient/requests/{request_id}/chat")
def patient_request_chat(
    request_id: str,
    body: RequestChatIn,
    user=Depends(current_user),
):
    if user["role"] != "patient":
        raise HTTPException(403, "Patient role required.")

    manager = request_manager()
    patient = patient_for(user, manager.store)
    patient_id = patient["patient_id"]

    try:
        request = manager.get_request(request_id)
    except KeyError:
        raise HTTPException(404, "Request not found.")

    if (
        request["patient_id"] != patient_id
        or request["status"] == "draft"
    ):
        raise HTTPException(404, "Request not found.")

    if request["status"] != "awaiting_response":
        return {
            "reply": "This request has already been answered.",
            "proposed_answers": [],
            "confirmation_required": False,
        }

    try:
        result = PatientRequestResponder().interpret(
            body.message,
            [request],
        )
    except Exception:
        raise HTTPException(
            503,
            "The AI assistant is temporarily unavailable. "
            "You can still respond directly to the request.",
        )

    proposed_answers = [
        answer.model_dump()
        for answer in result.answers
        if answer.request_id == request_id
        and request["kind"] == "medical_query"
    ]

    return {
        "reply": result.reply,
        "request_id": request_id,
        "proposed_answers": proposed_answers,
        "confirmation_required": bool(proposed_answers),
        "document_upload_required": (
            request["kind"] == "document"
        ),
    }


# ==========================================
# PATIENT SCANS AND PERSONAL REPORTS
# ==========================================

ReportCategory = Literal[
    "blood_test",
    "xray",
    "ct_scan",
    "pft",
    "mri",
    "prescription",
    "other"
]

REPORT_MAX_SIZE = 10 * 1024 * 1024

REPORT_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png"
}


def valid_report_signature(payload, content_type):
    if content_type == "application/pdf":
        return payload.startswith(b"%PDF-")

    if content_type == "image/jpeg":
        return payload.startswith(b"\xff\xd8\xff")

    if content_type == "image/png":
        return payload.startswith(
            b"\x89PNG\r\n\x1a\n"
        )

    return False


@app.get("/patient/reports")
def list_personal_reports(
    user=Depends(current_user)
):
    store, patient_id = medical_record_context(user)

    return list(
        store.db.personal_reports.find(
            {"patient_id": patient_id},
            {
                "_id": 0,
                "content": 0
            }
        ).sort("created_at", -1)
    )


@app.post("/patient/reports", status_code=201)
async def upload_personal_report(
    report_name: str,
    category: ReportCategory,
    file: UploadFile = File(...),
    report_date: str | None = None,
    user=Depends(current_user)
):
    store, patient_id = medical_record_context(user)

    report_name = report_name.strip()

    if not 2 <= len(report_name) <= 200:
        raise HTTPException(
            422,
            "Report name must contain 2 to 200 characters."
        )

    if report_date:
        try:
            parsed_date = datetime.strptime(
                report_date,
                "%Y-%m-%d"
            ).date()

            if parsed_date > datetime.now(timezone.utc).date():
                raise ValueError("Future date")

        except ValueError:
            raise HTTPException(
                422,
                "Enter a valid past or current report date."
            )

    if file.content_type not in REPORT_TYPES:
        raise HTTPException(
            415,
            "Only PDF, JPEG and PNG files are supported."
        )

    try:
        payload = await file.read(
            REPORT_MAX_SIZE + 1
        )
    finally:
        await file.close()

    if not payload:
        raise HTTPException(
            422,
            "Uploaded file is empty."
        )

    if len(payload) > REPORT_MAX_SIZE:
        raise HTTPException(
            413,
            "File exceeds the 10 MiB limit."
        )

    if not valid_report_signature(
        payload,
        file.content_type
    ):
        raise HTTPException(
            415,
            "File content does not match the declared format."
        )

    filename = (
        file.filename or "report"
    ).replace("\\", "/").split("/")[-1][:200]

    record = {
        "report_id": store.new_id("RPT"),
        "patient_id": patient_id,
        "report_name": report_name,
        "category": category,
        "report_date": report_date or None,
        "filename": filename,
        "content_type": file.content_type,
        "size": len(payload),
        "content": payload,
        "source": "patient_upload",
        "verification_status": "unverified",
        "created_at": store.now(),
        "updated_at": store.now()
    }

    store.insert(
        "personal_reports",
        record
    )

    return {
        key: value
        for key, value in record.items()
        if key not in ("_id", "content")
    }


@app.get("/patient/reports/{report_id}/file")
def get_personal_report_file(
    report_id: str,
    user=Depends(current_user)
):
    store, patient_id = medical_record_context(user)

    report = store.db.personal_reports.find_one({
        "report_id": report_id,
        "patient_id": patient_id
    })

    if not report:
        raise HTTPException(
            404,
            "Report not found."
        )

    filename = quote(
        report["filename"],
        safe=""
    )

    return Response(
        content=bytes(report["content"]),
        media_type=report["content_type"],
        headers={
            "Content-Disposition":
                f"attachment; filename*=UTF-8''{filename}",
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff"
        }
    )


@app.delete("/patient/reports/{report_id}")
def delete_personal_report(
    report_id: str,
    user=Depends(current_user)
):
    store, patient_id = medical_record_context(user)

    result = store.db.personal_reports.delete_one({
        "report_id": report_id,
        "patient_id": patient_id
    })

    if result.deleted_count == 0:
        raise HTTPException(
            404,
            "Report not found."
        )

    return {
        "message": "Report deleted successfully."
    }


# ==========================================
# PATIENT MEDICATION MANAGEMENT
# ==========================================

class MedicationIn(BaseModel):

    medicine_name: str = Field(
        min_length=2,
        max_length=200
    )

    dosage: str = Field(
        default="",
        max_length=100
    )

    frequency: str = Field(
        default="",
        max_length=200
    )

    route: Literal[
        "oral",
        "inhalation",
        "injection",
        "topical",
        "other",
        "unknown"
    ] = "unknown"

    start_date: str | None = Field(
        default=None,
        max_length=10
    )

    end_date: str | None = Field(
        default=None,
        max_length=10
    )

    prescribed_by: str = Field(
        default="",
        max_length=200
    )

    reason: str = Field(
        default="",
        max_length=500
    )

    status: Literal[
        "current",
        "completed",
        "discontinued",
        "unknown"
    ] = "unknown"

    notes: str = Field(
        default="",
        max_length=2000
    )


def validate_medication(body):

    if len(body.medicine_name.strip()) < 2:
        raise HTTPException(
            422,
            "Enter a valid medicine name."
        )

    def parse_date(value):
        if not value:
            return None

        try:
            parsed = datetime.strptime(
                value,
                "%Y-%m-%d"
            ).date()

            if parsed.isoformat() != value:
                raise ValueError("Invalid format")

            return parsed

        except ValueError:
            raise HTTPException(
                422,
                "Dates must use YYYY-MM-DD format."
            )

    start = parse_date(body.start_date)
    end = parse_date(body.end_date)

    today = datetime.now(timezone.utc).date()

    if start and start > today:
        raise HTTPException(
            422,
            "Start date cannot be in the future."
        )

    if start and end and end < start:
        raise HTTPException(
            422,
            "End date cannot be before start date."
        )

    if (
        body.status in ("completed", "discontinued")
        and end
        and end > today
    ):
        raise HTTPException(
            422,
            "Past medication cannot have a future end date."
        )


@app.get("/patient/medications")
def list_medications(
    user=Depends(current_user)
):
    store, patient_id = medical_record_context(user)

    return store.list(
        "medications",
        {"patient_id": patient_id}
    )


@app.post("/patient/medications", status_code=201)
def create_medication(
    body: MedicationIn,
    user=Depends(current_user)
):
    store, patient_id = medical_record_context(user)

    validate_medication(body)

    record = {
        **body.model_dump(),
        "medication_id": store.new_id("MEDRX"),
        "patient_id": patient_id,
        "medicine_name": body.medicine_name.strip(),
        "source": "patient_reported",
        "verification_status": "unverified",
        "created_at": store.now(),
        "updated_at": store.now()
    }

    store.insert(
        "medications",
        record
    )

    return {
        key: value
        for key, value in record.items()
        if key != "_id"
    }


@app.put("/patient/medications/{medication_id}")
def update_medication(
    medication_id: str,
    body: MedicationIn,
    user=Depends(current_user)
):
    store, patient_id = medical_record_context(user)

    validate_medication(body)

    changes = body.model_dump()

    changes.update({
        "medicine_name": body.medicine_name.strip(),
        "verification_status": "unverified",
        "updated_at": store.now()
    })

    updated = store.update(
        "medications",
        {
            "medication_id": medication_id,
            "patient_id": patient_id
        },
        changes
    )

    if updated is None:
        raise HTTPException(
            404,
            "Medication not found."
        )

    return updated


@app.delete("/patient/medications/{medication_id}")
def delete_medication(
    medication_id: str,
    user=Depends(current_user)
):
    store, patient_id = medical_record_context(user)

    result = store.db.medications.delete_one({
        "medication_id": medication_id,
        "patient_id": patient_id
    })

    if result.deleted_count == 0:
        raise HTTPException(
            404,
            "Medication not found."
        )

    return {
        "message": "Medication record deleted successfully."
    }

# ==========================================
# PATIENT AND ADMIN APPOINTMENT MANAGEMENT
# ==========================================

class AppointmentIn(BaseModel):
    application_id: str = Field(min_length=1)

    appointment_type: Literal[
        "initial_consultation",
        "screening",
        "document_verification",
        "follow_up",
        "other"
    ]

    preferred_at: datetime

    reason: str = Field(
        min_length=3,
        max_length=1000
    )


class AppointmentReviewIn(BaseModel):
    decision: Literal[
        "confirmed",
        "rescheduled",
        "declined",
        "completed"
    ]

    scheduled_at: datetime | None = None

    location: str = Field(
        default="",
        max_length=500
    )

    note: str = Field(
        default="",
        max_length=1000
    )


def validate_appointment_time(value):
    if value.tzinfo is None or value.utcoffset() is None:
        raise HTTPException(
            422,
            "Appointment time must include a timezone."
        )

    value = value.astimezone(timezone.utc)

    if value <= datetime.now(timezone.utc):
        raise HTTPException(
            422,
            "Appointment must be scheduled in the future."
        )

    return value.isoformat()


def active_appointment_application(application):
    return application and application.get("status") not in (
        "rejected",
        "withdrawn",
        "completed"
    )


@app.get("/patient/appointments")
def list_patient_appointments(
    user=Depends(current_user)
):
    store, patient_id = medical_record_context(user)

    return store.list(
        "appointments",
        {
            "patient_id": patient_id,
            "source": "appointment_portal"
        }
    )


@app.post("/patient/appointments", status_code=201)
def request_appointment(
    body: AppointmentIn,
    user=Depends(current_user)
):
    store, patient_id = medical_record_context(user)

    application = store.get(
        "applications",
        "application_id",
        body.application_id
    )

    if (
        not application
        or application["patient_id"] != patient_id
    ):
        raise HTTPException(
            404,
            "Application not found."
        )

    if not active_appointment_application(application):
        raise HTTPException(
            409,
            "This application is no longer active."
        )

    preferred_at = validate_appointment_time(
        body.preferred_at
    )

    if len(body.reason.strip()) < 3:
        raise HTTPException(
            422,
            "Enter a valid appointment reason."
        )

    record = {
        "appointment_id": store.new_id("APT"),
        "application_id": application["application_id"],
        "patient_id": patient_id,
        "trial_id": application["trial_id"],
        "appointment_type": body.appointment_type,
        "preferred_at": preferred_at,
        "scheduled_at": None,
        "reason": body.reason.strip(),
        "status": "requested",
        "location": "",
        "review_note": "",
        "reviewed_by": None,
        "source": "appointment_portal",
        "created_at": store.now(),
        "updated_at": store.now()
    }

    store.insert("appointments", record)

    return {
        key: value
        for key, value in record.items()
        if key != "_id"
    }


@app.patch(
    "/patient/appointments/{appointment_id}/cancel"
)
def cancel_patient_appointment(
    appointment_id: str,
    user=Depends(current_user)
):
    store, patient_id = medical_record_context(user)

    query = {
        "appointment_id": appointment_id,
        "patient_id": patient_id,
        "source": "appointment_portal"
    }

    existing = store.db.appointments.find_one(query)

    if not existing:
        raise HTTPException(
            404,
            "Appointment not found."
        )

    updated = store.update(
        "appointments",
        {
            **query,
            "status": {
                "$in": [
                    "requested",
                    "confirmed",
                    "rescheduled"
                ]
            }
        },
        {
            "status": "cancelled",
            "cancelled_by": user["user_id"],
            "cancelled_at": store.now(),
            "updated_at": store.now()
        }
    )

    if not updated:
        raise HTTPException(
            409,
            "Appointment cannot be cancelled."
        )

    return updated


@app.get("/admin/appointments")
def list_admin_appointments(
    user=Depends(current_user)
):
    if user["role"] != "admin":
        raise HTTPException(
            403,
            "Administrator role required."
        )

    store = store_factory()

    return store.list(
        "appointments",
        {
            "trial_id": {
                "$in": user.get("authorized_trials", [])
            },
            "source": "appointment_portal"
        }
    )


@app.patch(
    "/admin/appointments/{appointment_id}/review"
)
def review_appointment(
    appointment_id: str,
    body: AppointmentReviewIn,
    user=Depends(current_user)
):
    if user["role"] != "admin":
        raise HTTPException(
            403,
            "Administrator role required."
        )

    store = store_factory()

    query = {
        "appointment_id": appointment_id,
        "trial_id": {
            "$in": user.get("authorized_trials", [])
        },
        "source": "appointment_portal"
    }

    appointment = store.db.appointments.find_one(
        query,
        {"_id": 0}
    )

    if not appointment:
        raise HTTPException(
            404,
            "Appointment not found in authorized trials."
        )

    application = store.get(
        "applications",
        "application_id",
        appointment["application_id"]
    )

    if (
        body.decision in ("confirmed", "rescheduled")
        and not active_appointment_application(application)
    ):
        raise HTTPException(
            409,
            "Application is no longer active."
        )

    allowed_transitions = {
        "requested": [
            "confirmed",
            "rescheduled",
            "declined"
        ],
        "confirmed": [
            "rescheduled",
            "declined",
            "completed"
        ],
        "rescheduled": [
            "confirmed",
            "rescheduled",
            "declined",
            "completed"
        ]
    }

    current_status = appointment["status"]

    if body.decision not in allowed_transitions.get(
        current_status,
        []
    ):
        raise HTTPException(
            409,
            "Invalid appointment status transition."
        )

    changes = {
        "status": body.decision,
        "review_note": body.note.strip(),
        "reviewed_by": user["user_id"],
        "reviewed_at": store.now(),
        "updated_at": store.now()
    }

    if body.decision in ("confirmed", "rescheduled"):

        if body.scheduled_at is None:
            raise HTTPException(
                422,
                "Scheduled date and time are required."
            )

        if not body.location.strip():
            raise HTTPException(
                422,
                "Appointment location is required."
            )

        changes["scheduled_at"] = (
            validate_appointment_time(body.scheduled_at)
        )

        changes["location"] = body.location.strip()

    if body.decision == "completed":
        scheduled_at = appointment.get("scheduled_at")

        if not scheduled_at:
            raise HTTPException(
                409,
                "Appointment has not been scheduled."
            )

        scheduled_time = datetime.fromisoformat(
            scheduled_at
        )

        if scheduled_time > datetime.now(timezone.utc):
            raise HTTPException(
                409,
                "A future appointment cannot be completed."
            )

        changes["completed_at"] = store.now()

    updated = store.update(
        "appointments",
        {
            **query,
            "status": current_status,
            "updated_at": appointment["updated_at"]
        },
        changes
    )

    if not updated:
        raise HTTPException(
            409,
            "Appointment changed. Refresh and try again."
        )

    return updated


# ==========================================
# SECURE CLINICAL TRIAL DOCUMENT DOWNLOAD
# ==========================================

@app.get("/documents/{document_id}/file")
def download_trial_document(
    document_id: str,
    user=Depends(current_user)
):
    store = store_factory()

    query = {
        "document_id": document_id
    }

    if user["role"] == "patient":

        patient = patient_for(user, store)

        query["patient_id"] = patient["patient_id"]

    elif user["role"] == "admin":

        if user.get("authorization_status") != "authorized":
            raise HTTPException(
                403,
                "Administrator authorization required."
            )

        query["trial_id"] = {
            "$in": user.get("authorized_trials", [])
        }

    else:
        raise HTTPException(
            403,
            "Access denied."
        )

    document = store.db.documents.find_one(query)

    if not document:
        raise HTTPException(
            404,
            "Document not found."
        )

    content = document.get("content")

    if not content:
        raise HTTPException(
            404,
            "Document has not been uploaded."
        )

    filename = quote(
        document.get("filename") or "document",
        safe=""
    )

    return Response(
        content=bytes(content),
        media_type=document.get(
            "content_type",
            "application/octet-stream"
        ),
        headers={
            "Content-Disposition":
                f"attachment; filename*=UTF-8''{filename}",
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff"
        }
    )


# ==========================================
# ADMIN APPLICATION LISTING
# ==========================================

@app.get("/admin/applications")
def list_admin_applications(
    user=Depends(current_user)
):
    if user["role"] != "admin":
        raise HTTPException(
            403,
            "Administrator role required."
        )

    if user.get("authorization_status") != "authorized":
        raise HTTPException(
            403,
            "Administrator authorization required."
        )

    store = store_factory()

    authorized_trials = user.get(
        "authorized_trials",
        []
    )

    if not authorized_trials:
        return []

    return store.list(
        "applications",
        {
            "trial_id": {
                "$in": authorized_trials
            }
        }
    )


# ==========================================
# ADMIN PATIENT MANAGEMENT
# ==========================================

@app.get("/admin/patients")
def list_admin_patients(
    user=Depends(current_user)
):
    if user["role"] != "admin":
        raise HTTPException(
            403,
            "Administrator role required."
        )

    if user.get("authorization_status") != "authorized":
        raise HTTPException(
            403,
            "Administrator authorization required."
        )

    store = store_factory()

    authorized_trials = user.get(
        "authorized_trials",
        []
    )

    if not authorized_trials:
        return []

    applications = store.list(
        "applications",
        {
            "trial_id": {
                "$in": authorized_trials
            }
        }
    )

    if not applications:
        return []

    grouped = {}

    for application in applications:
        patient_id = application["patient_id"]

        grouped.setdefault(
            patient_id,
            []
        ).append(application)

    patients = list(
        store.db.patients.find(
            {
                "patient_id": {
                    "$in": list(grouped.keys())
                }
            },
            {
                "_id": 0,
                "patient_id": 1,
                "full_name": 1,
                "age": 1,
                "gender": 1,
                "created_at": 1
            }
        )
    )

    results = []

    for patient in patients:
        patient_id = patient["patient_id"]

        patient_apps = grouped.get(
            patient_id,
            []
        )

        results.append({
            **patient,

            "application_count": len(
                patient_apps
            ),

            "pending_count": sum(
                a["status"] in (
                    "application_submitted",
                    "pending_crc_review",
                    "information_required"
                )
                for a in patient_apps
            ),

            "approved_count": sum(
                a["status"] == "approved"
                for a in patient_apps
            ),

            "trial_ids": sorted({
                a["trial_id"]
                for a in patient_apps
            }),

            "applications": patient_apps
        })

    results.sort(
        key=lambda patient: (
            patient.get("full_name") or ""
        ).lower()
    )

    return results


# ==========================================
# ADMIN TRIAL MANAGEMENT
# ==========================================

def admin_trial_scope(user):
    if user["role"] != "admin":
        raise HTTPException(
            403,
            "Administrator role required."
        )

    if user.get("authorization_status") != "authorized":
        raise HTTPException(
            403,
            "Administrator authorization required."
        )

    return set(
        user.get("authorized_trials", [])
    )


def trial_application_counts(applications):
    return {
        "total": len(applications),

        "pending": sum(
            a.get("status") in (
                "application_submitted",
                "pending_crc_review",
                "information_required"
            )
            for a in applications
        ),

        "approved": sum(
            a.get("status") == "approved"
            for a in applications
        ),

        "rejected": sum(
            a.get("status") == "rejected"
            for a in applications
        ),

        "information_required": sum(
            a.get("status") == "information_required"
            for a in applications
        ),

        "withdrawn": sum(
            a.get("status") == "withdrawn"
            for a in applications
        ),

        "completed": sum(
            a.get("status") == "completed"
            for a in applications
        )
    }


def trial_management_summary(
    trial,
    sites,
    applications
):
    raw = trial.raw

    return {
        "trial_id": trial.trial_id,
        "public_title": trial.public_title,
        "scientific_title": trial.scientific_title,
        "disease": trial.disease,
        "phase": trial.phase,
        "study_type": trial.study_type,
        "trial_type": trial.trial_type,

        "recruitment_status_india":
            trial.recruitment_status_india,

        "recruitment_status_global":
            trial.recruitment_status_global,

        "primary_sponsor":
            raw.get("primary_sponsor") or None,

        "target_sample_size_india":
            raw.get("target_sample_size_india") or None,

        "target_sample_size_total":
            raw.get("target_sample_size_total") or None,

        "source_name": trial.source_name,
        "data_origin": trial.data_origin,
        "data_quality_status": trial.data_quality_status,
        "last_verified": trial.last_verified,

        "site_count": len(sites),

        "cities": sorted({
            site.city
            for site in sites
            if site.city
        }),

        "application_counts":
            trial_application_counts(applications),

        "synthetic":
            trial.data_origin == "synthetic"
    }


@app.get("/admin/trials")
def list_admin_trials(
    user=Depends(current_user)
):
    authorized_trials = admin_trial_scope(user)

    if not authorized_trials:
        return []

    repo = trial_repo()
    store = store_factory()

    applications = store.list(
        "applications",
        {
            "trial_id": {
                "$in": list(authorized_trials)
            }
        }
    )

    grouped = {}

    for application in applications:
        grouped.setdefault(
            application["trial_id"],
            []
        ).append(application)

    results = []

    for trial in repo.all_trials():

        if trial.trial_id not in authorized_trials:
            continue

        sites = repo.sites_for(
            trial.trial_id
        )

        trial_apps = grouped.get(
            trial.trial_id,
            []
        )

        results.append(
            trial_management_summary(
                trial,
                sites,
                trial_apps
            )
        )

    results.sort(
        key=lambda trial: trial["public_title"].lower()
    )

    return results


@app.get("/admin/trials/{trial_id}")
def admin_trial_details(
    trial_id: str,
    user=Depends(current_user)
):
    authorized_trials = admin_trial_scope(user)

    if trial_id not in authorized_trials:
        raise HTTPException(
            404,
            "Trial not found in authorized trials."
        )

    repo = trial_repo()

    trial = repo.get(trial_id)

    if not trial:
        raise HTTPException(
            404,
            "Trial not found in repository."
        )

    store = store_factory()

    applications = store.list(
        "applications",
        {
            "trial_id": trial_id
        }
    )

    sites = repo.sites_for(trial_id)

    patient_ids = list({
        a["patient_id"]
        for a in applications
    })

    patients = []

    if patient_ids:
        patients = list(
            store.db.patients.find(
                {
                    "patient_id": {
                        "$in": patient_ids
                    }
                },
                {
                    "_id": 0,
                    "patient_id": 1,
                    "full_name": 1,
                    "age": 1,
                    "gender": 1
                }
            )
        )

    patient_map = {
        patient["patient_id"]: patient
        for patient in patients
    }

    patient_applications = []

    for application in applications:

        patient = patient_map.get(
            application["patient_id"],
            {}
        )

        patient_applications.append({
            "application_id":
                application["application_id"],

            "patient_id":
                application["patient_id"],

            "trial_id": trial_id,

            "full_name":
                patient.get("full_name"),

            "age":
                patient.get("age"),

            "gender":
                patient.get("gender"),

            "status":
                application.get("status"),

            "screening_status":
                application.get("screening_status"),

            "clinical_decision":
                application.get("clinical_decision"),

            "created_at":
                application.get("created_at"),

            "updated_at":
                application.get("updated_at")
        })

    raw = trial.raw

    return {
        **trial_management_summary(
            trial,
            sites,
            applications
        ),

        "brief_summary":
            raw.get("brief_summary") or None,

        "study_design":
            raw.get("study_design") or None,

        "intervention_type":
            raw.get("intervention_type") or None,

        "intervention_name":
            raw.get("intervention_name") or None,

        "intervention_details":
            raw.get("intervention_details") or None,

        "primary_outcome":
            raw.get("primary_outcome") or None,

        "secondary_outcomes":
            raw.get("secondary_outcomes") or None,

        "estimated_duration":
            raw.get("estimated_duration") or None,

        "trial_registration_date":
            trial.trial_registration_date,

        "eligibility": {
            "gender": trial.gender,
            "age_min": trial.age_min,
            "age_max": trial.age_max,

            "age_min_months":
                trial.age_min_months,

            "age_max_months":
                trial.age_max_months,

            "age_unit_status":
                trial.age_unit_status.value,

            "inclusion_criteria":
                trial.inclusion_criteria,

            "exclusion_criteria":
                trial.exclusion_criteria
        },

        "sites": [
            {
                "site_id": site.site_id,
                "site_name": site.site_name,
                "site_address": site.site_address,
                "city": site.city,
                "district": site.district,
                "state": site.state,
                "country": site.country,

                "recruitment_status":
                    site.site_recruitment_status,

                "data_origin": site.data_origin
            }
            for site in sites
        ],

        "patients": patient_applications,

        "source_url": trial.source_url,

        "disclaimer": (
            "Synthetic trial data for prototype demonstration. "
            "Not an official clinical trial listing."
            if trial.data_origin == "synthetic"
            else
            "Verify trial information with the official source."
        )
    }


# ==========================================
# APPROVED PATIENTS AND PARTICIPATION
# ==========================================

class ParticipationUpdateIn(BaseModel):

    action: Literal[
        "consent_received",
        "consent_verified",
        "enrolled",
        "active_follow_up",
        "completed",
        "withdrawn"
    ]

    note: str = Field(
        min_length=3,
        max_length=2000
    )

    consent_document_id: str | None = None


PARTICIPATION_TRANSITIONS = {
    "consent_pending": [
        "consent_received",
        "withdrawn"
    ],

    "consent_received": [
        "consent_verified",
        "withdrawn"
    ],

    "consent_verified": [
        "enrolled",
        "withdrawn"
    ],

    "enrolled": [
        "active_follow_up",
        "withdrawn"
    ],

    "active_follow_up": [
        "completed",
        "withdrawn"
    ],

    "completed": [],

    "withdrawn": []
}


def participation_admin_scope(user):

    trials = admin_trial_scope(user)

    return trials


@app.get("/admin/approved-patients")
def list_approved_patients(
    user=Depends(current_user)
):

    authorized_trials = participation_admin_scope(
        user
    )

    if not authorized_trials:
        return []

    store = store_factory()
    repo = trial_repo()

    applications = store.list(
        "applications",
        {
            "trial_id": {
                "$in": list(authorized_trials)
            },

            "status": "approved"
        }
    )

    results = []

    for application in applications:

        patient_id = application["patient_id"]
        trial_id = application["trial_id"]

        patient = store.db.patients.find_one(
            {"patient_id": patient_id},
            {
                "_id": 0,
                "patient_id": 1,
                "full_name": 1,
                "age": 1,
                "gender": 1
            }
        ) or {}

        trial = repo.get(trial_id)

        scope = {
            "patient_id": patient_id,
            "trial_id": trial_id
        }

        documents = list(
            store.db.documents.find(
                scope,
                {
                    "_id": 0,
                    "content": 0
                }
            )
        )

        appointments = store.list(
            "appointments",
            scope
        )

        tasks = store.list(
            "coordination_tasks",
            scope
        )

        results.append({

            "application_id":
                application["application_id"],

            "patient_id": patient_id,

            "trial_id": trial_id,

            "full_name":
                patient.get("full_name"),

            "age":
                patient.get("age"),

            "gender":
                patient.get("gender"),

            "trial_title":
                trial.public_title
                if trial else trial_id,

            "disease":
                trial.disease
                if trial else None,

            "status":
                application["status"],

            "participation_status":
                application.get(
                    "participation_status",
                    "consent_pending"
                ),

            "consent_document_id":
                application.get(
                    "consent_document_id"
                ),

            "consent_verified_at":
                application.get(
                    "consent_verified_at"
                ),

            "enrolled_at":
                application.get("enrolled_at"),

            "completed_at":
                application.get("completed_at"),

            "withdrawn_at":
                application.get("withdrawn_at"),

            "reviewed_at":
                application.get("reviewed_at"),

            "updated_at":
                application.get("updated_at"),

            "participation_history":
                application.get(
                    "participation_history",
                    []
                ),

            "document_counts": {
                "total": len(documents),

                "verified": sum(
                    d.get("status") == "verified"
                    for d in documents
                ),

                "pending": sum(
                    d.get("status") != "verified"
                    for d in documents
                )
            },

            "appointment_counts": {
                "total": len(appointments),

                "completed": sum(
                    a.get("status") == "completed"
                    for a in appointments
                ),

                "scheduled": sum(
                    a.get("status") in (
                        "scheduled",
                        "confirmed",
                        "rescheduled"
                    )
                    for a in appointments
                )
            },

            "task_counts": {
                "total": len(tasks),

                "completed": sum(
                    t.get("status") == "completed"
                    for t in tasks
                ),

                "pending": sum(
                    t.get("status") in (
                        "pending",
                        "in_progress",
                        "waiting",
                        "overdue"
                    )
                    for t in tasks
                )
            },

            "synthetic_trial":
                application.get(
                    "synthetic_trial",
                    False
                ),

            "can_coordinate":
                bool(user.get("can_coordinate"))
        })

    return results


@app.patch(
    "/admin/applications/{application_id}/participation"
)
def update_participation(
    application_id: str,
    body: ParticipationUpdateIn,
    user=Depends(current_user)
):

    authorized_trials = participation_admin_scope(
        user
    )

    if not user.get("can_coordinate"):
        raise HTTPException(
            403,
            "Authorized CRC coordination permission required."
        )

    store = store_factory()

    application = store.get(
        "applications",
        "application_id",
        application_id
    )

    if (
        not application
        or application["trial_id"]
        not in authorized_trials
    ):
        raise HTTPException(
            404,
            "Application not found in authorized trials."
        )

    if application["status"] != "approved":
        raise HTTPException(
            409,
            "Application must be approved first."
        )

    current_status = application.get(
        "participation_status",
        "consent_pending"
    )

    allowed = PARTICIPATION_TRANSITIONS.get(
        current_status,
        []
    )

    if body.action not in allowed:
        raise HTTPException(
            409,
            f"Cannot change participation from "
            f"{current_status} to {body.action}."
        )

    note = body.note.strip()

    if len(note) < 3:
        raise HTTPException(
            422,
            "Provide a valid confirmation note."
        )

    now = store.now()

    changes = {
        "participation_status": body.action,
        "updated_at": now
    }

    if body.action == "consent_received":

        if not body.consent_document_id:
            raise HTTPException(
                422,
                "Consent document ID is required."
            )

        document = store.db.documents.find_one(
            {
                "document_id":
                    body.consent_document_id,

                "patient_id":
                    application["patient_id"],

                "trial_id":
                    application["trial_id"],

                "status": {
                    "$in": [
                        "received",
                        "under_review",
                        "verified"
                    ]
                }
            }
        )

        if not document or not document.get("content"):
            raise HTTPException(
                422,
                "Valid uploaded consent document required."
            )

        changes["consent_document_id"] = (
            body.consent_document_id
        )

        changes["consent_received_at"] = now

    if body.action in (
        "consent_verified",
        "enrolled"
    ):

        document_id = application.get(
            "consent_document_id"
        )

        document = store.db.documents.find_one(
            {
                "document_id": document_id,

                "patient_id":
                    application["patient_id"],

                "trial_id":
                    application["trial_id"],

                "status": "verified"
            }
        ) if document_id else None

        if not document or not document.get("content"):
            raise HTTPException(
                409,
                "Consent document must be verified first."
            )

        if body.action == "consent_verified":

            changes["consent_verified_at"] = now

            changes["consent_verified_by"] = (
                user["user_id"]
            )

        if body.action == "enrolled":

            changes["enrolled_at"] = now

            changes["enrolled_by"] = (
                user["user_id"]
            )

    if body.action == "active_follow_up":

        changes["follow_up_started_at"] = now

    if body.action == "completed":

        changes["completed_at"] = now

        changes["completed_by"] = (
            user["user_id"]
        )

    if body.action == "withdrawn":

        changes["withdrawn_at"] = now

        changes["withdrawn_recorded_by"] = (
            user["user_id"]
        )

    history = {
        "previous_status": current_status,
        "new_status": body.action,
        "note": note,
        "performed_by": user["user_id"],
        "timestamp": now
    }

    query = {
        "application_id": application_id,

        "trial_id": {
            "$in": list(authorized_trials)
        },

        "status": "approved",

        "updated_at":
            application.get("updated_at")
    }

    if "participation_status" in application:

        query["participation_status"] = (
            current_status
        )

    else:

        query["participation_status"] = {
            "$exists": False
        }

    updated = store.db.applications.find_one_and_update(
        query,

        {
            "$set": changes,

            "$push": {
                "participation_history": history
            }
        },

        projection={"_id": 0},

        return_document=True
    )

    if not updated:
        raise HTTPException(
            409,
            "Participation changed. Refresh and try again."
        )

    return updated


# ==========================================
# AGENT 4 - PERSISTENT FOLLOW-UP TASKS
# ==========================================

TASK_ACTIVE_STATUSES = {
    "pending",
    "in_progress",
    "waiting",
    "overdue"
}

TASK_TERMINAL_STATUSES = {
    "completed",
    "cancelled"
}

TASK_TRANSITIONS = {

    "pending": {
        "in_progress",
        "waiting",
        "cancelled"
    },

    "in_progress": {
        "waiting",
        "completed",
        "cancelled"
    },

    "waiting": {
        "in_progress",
        "completed",
        "cancelled"
    },

    "overdue": {
        "in_progress",
        "waiting",
        "completed",
        "cancelled"
    },

    "completed": set(),

    "cancelled": set()
}


class FollowUpTaskUpdateIn(BaseModel):

    status: Literal[
        "pending",
        "in_progress",
        "waiting",
        "completed",
        "cancelled"
    ] | None = None

    priority: Literal[
        "low",
        "medium",
        "high",
        "urgent"
    ] | None = None

    due_at: datetime | None = None

    assign_to_me: bool = False

    clear_due_date: bool = False

    note: str = Field(
        min_length=3,
        max_length=2000
    )


def parse_task_datetime(value):

    if not value:
        return None

    try:

        if isinstance(value, datetime):
            parsed = value

        else:
            parsed = datetime.fromisoformat(
                str(value).replace("Z", "+00:00")
            )

        if parsed.tzinfo is None:
            return None

        return parsed.astimezone(timezone.utc)

    except (ValueError, TypeError):

        return None


def task_is_overdue(task):

    if task.get("status") not in TASK_ACTIVE_STATUSES:
        return False

    due_at = parse_task_datetime(
        task.get("due_at")
    )

    if due_at is None:

        return task.get("status") == "overdue"

    return due_at < datetime.now(timezone.utc)


def task_participation_status(application):

    if not application:
        return "application_unavailable"

    if application.get("status") != "approved":
        return application.get(
            "status",
            "application_unavailable"
        )

    return application.get(
        "participation_status",
        "consent_pending"
    )


@app.get("/admin/follow-up-tasks")
def list_follow_up_tasks(
    user=Depends(current_user)
):

    authorized_trials = admin_trial_scope(user)

    if not authorized_trials:
        return []

    store = store_factory()

    scope = {
        "trial_id": {
            "$in": list(authorized_trials)
        }
    }

    tasks = store.list(
        "coordination_tasks",
        scope
    )

    if not tasks:
        return []

    applications = store.list(
        "applications",
        scope
    )

    application_map = {

        (
            application["patient_id"],
            application["trial_id"]
        ): application

        for application in applications
    }

    patient_ids = list({
        task["patient_id"]
        for task in tasks
    })

    patients = list(
        store.db.patients.find(
            {
                "patient_id": {
                    "$in": patient_ids
                }
            },
            {
                "_id": 0,
                "patient_id": 1,
                "full_name": 1
            }
        )
    )

    patient_map = {
        patient["patient_id"]: patient
        for patient in patients
    }

    results = []

    for task in tasks:

        patient = patient_map.get(
            task["patient_id"],
            {}
        )

        application = application_map.get(
            (
                task["patient_id"],
                task.get("trial_id")
            )
        )

        participation = task_participation_status(
            application
        )

        overdue = task_is_overdue(task)

        results.append({

            **task,

            "full_name":
                patient.get("full_name"),

            "application_id":
                application.get("application_id")
                if application else None,

            "participation_status":
                participation,

            "is_overdue":
                overdue,

            "display_status":
                "overdue"
                if overdue
                else task.get("status"),

            "can_update":
                bool(user.get("can_coordinate")),

            "participation_ended":
                participation in (
                    "withdrawn",
                    "completed",
                    "rejected"
                ),

            "has_approved_application":
                bool(
                    application
                    and application.get("status")
                    == "approved"
                )
        })

    priority_order = {
        "urgent": 0,
        "high": 1,
        "medium": 2,
        "low": 3
    }

    results.sort(
        key=lambda task: (

            task.get("status")
                in TASK_TERMINAL_STATUSES,

            not task["is_overdue"],

            priority_order.get(
                task.get("priority"),
                4
            ),

            str(task.get("due_at") or "9999")
        )
    )

    return results


@app.patch("/admin/follow-up-tasks/{task_id}")
def update_follow_up_task(
    task_id: str,
    body: FollowUpTaskUpdateIn,
    user=Depends(current_user)
):

    authorized_trials = admin_trial_scope(user)

    if not user.get("can_coordinate"):

        raise HTTPException(
            403,
            "Authorized CRC coordination permission required."
        )

    store = store_factory()

    task = store.db.coordination_tasks.find_one(
        {
            "task_id": task_id,

            "trial_id": {
                "$in": list(authorized_trials)
            }
        },
        {"_id": 0}
    )

    if not task:

        raise HTTPException(
            404,
            "Task not found in authorized trials."
        )

    current_status = task.get("status")

    if current_status in TASK_TERMINAL_STATUSES:

        raise HTTPException(
            409,
            "Completed or cancelled tasks cannot be modified."
        )

    if current_status not in TASK_ACTIVE_STATUSES:

        raise HTTPException(
            409,
            "Unrecognized task status."
        )

    application = store.db.applications.find_one(
        {
            "patient_id": task["patient_id"],
            "trial_id": task["trial_id"]
        },
        {"_id": 0}
    )

    participation = task_participation_status(
        application
    )

    participation_ended = participation in (
        "withdrawn",
        "completed",
        "rejected"
    )

    approved_application = bool(
        application
        and application.get("status") == "approved"
    )

    if participation_ended or not approved_application:

        if (
            body.status != "cancelled"
            or body.priority is not None
            or body.due_at is not None
            or body.assign_to_me
            or body.clear_due_date
        ):

            raise HTTPException(
                409,
                "Only cancellation is permitted for "
                "inactive or unapproved participation."
            )

    note = body.note.strip()

    if len(note) < 3:

        raise HTTPException(
            422,
            "Provide a valid task update note."
        )

    changes = {}

    if body.status is not None:

        if body.status != current_status:

            allowed = TASK_TRANSITIONS.get(
                current_status,
                set()
            )

            if body.status not in allowed:

                raise HTTPException(
                    409,
                    f"Cannot change task from "
                    f"{current_status} to {body.status}."
                )

            changes["status"] = body.status

    if body.priority is not None:

        if body.priority != task.get("priority"):

            changes["priority"] = body.priority

    if body.assign_to_me:

        if task.get("assigned_to") != user["user_id"]:

            changes["assigned_to"] = user["user_id"]

    if body.clear_due_date and body.due_at is not None:

        raise HTTPException(
            422,
            "Choose either a new deadline "
            "or clear the existing deadline."
        )

    if body.clear_due_date:

        if task.get("due_at") is not None:

            changes["due_at"] = None

    if body.due_at is not None:

        if body.due_at.tzinfo is None:

            raise HTTPException(
                422,
                "Deadline must include timezone information."
            )

        due_at = body.due_at.astimezone(
            timezone.utc
        )

        if due_at <= datetime.now(timezone.utc):

            raise HTTPException(
                422,
                "New deadline must be in the future."
            )

        changes["due_at"] = due_at.isoformat()

    if not changes:

        raise HTTPException(
            422,
            "No task changes provided."
        )

    now = store.now()

    new_status = changes.get(
        "status",
        current_status
    )

    if new_status == "completed":

        changes["completed_at"] = now

        changes["completed_by"] = (
            user["user_id"]
        )

    if new_status == "cancelled":

        changes["cancelled_at"] = now

        changes["cancelled_by"] = (
            user["user_id"]
        )

    history = {

        "previous_status": current_status,

        "new_status": new_status,

        "changes": dict(changes),

        "note": note,

        "performed_by": user["user_id"],

        "timestamp": now
    }

    changes["updated_at"] = now

    updated = store.db.coordination_tasks.find_one_and_update(

        {
            "task_id": task_id,

            "patient_id": task["patient_id"],

            "trial_id": task["trial_id"],

            "status": current_status,

            "updated_at": task.get("updated_at")
        },

        {
            "$set": changes,

            "$push": {
                "task_history": history
            }
        },

        projection={"_id": 0},

        return_document=True
    )

    if not updated:

        raise HTTPException(
            409,
            "Task changed. Refresh and try again."
        )

    return {

        **updated,

        "is_overdue":
            task_is_overdue(updated)
    }

# ==========================================
# PRIVATE CARE TEAM COMMUNICATION
# ==========================================

class CareMessageIn(BaseModel):

    message: str = Field(
        min_length=1,
        max_length=2000
    )


def care_application_access(
    application_id,
    user,
    store
):

    application = store.get(
        "applications",
        "application_id",
        application_id
    )

    if not application:

        raise HTTPException(
            404,
            "Application not found."
        )

    if application.get("trial_id") == "GENERAL":

        raise HTTPException(
            404,
            "Care team conversation not found."
        )

    if user["role"] == "patient":

        patient = patient_for(
            user,
            store
        )

        if application["patient_id"] != patient["patient_id"]:

            raise HTTPException(
                404,
                "Care team conversation not found."
            )

    elif user["role"] == "admin":

        authorized_trials = admin_trial_scope(user)

        if application["trial_id"] not in authorized_trials:

            raise HTTPException(
                404,
                "Care team conversation not found."
            )

    else:

        raise HTTPException(
            403,
            "Access denied."
        )

    return application


def care_messaging_enabled(application):

    if application.get("status") in (
        "rejected",
        "withdrawn",
        "completed"
    ):

        return False

    if application.get("participation_status") in (
        "withdrawn",
        "completed"
    ):

        return False

    return True


@app.get("/care/conversations")
def list_care_conversations(
    user=Depends(current_user)
):

    store = store_factory()

    if user["role"] == "patient":

        patient = patient_for(
            user,
            store
        )

        scope = {
            "patient_id": patient["patient_id"],
            "trial_id": {"$ne": "GENERAL"}
        }

    elif user["role"] == "admin":

        authorized_trials = admin_trial_scope(user)

        authorized_trials.discard("GENERAL")

        if not authorized_trials:
            return []

        scope = {
            "trial_id": {
                "$in": list(authorized_trials)
            }
        }

    else:

        raise HTTPException(
            403,
            "Access denied."
        )

    applications = store.list(
        "applications",
        scope
    )

    if not applications:
        return []

    patient_ids = list({
        application["patient_id"]
        for application in applications
    })

    patients = list(
        store.db.patients.find(
            {
                "patient_id": {
                    "$in": patient_ids
                }
            },
            {
                "_id": 0,
                "patient_id": 1,
                "full_name": 1
            }
        )
    )

    patient_map = {
        patient["patient_id"]: patient
        for patient in patients
    }

    repo = trial_repo()

    results = []

    for application in applications:

        application_id = application["application_id"]
        patient_id = application["patient_id"]
        trial_id = application["trial_id"]

        patient = patient_map.get(
            patient_id,
            {}
        )

        trial = repo.get(trial_id)

        last_message = store.db.care_messages.find_one(
            {
                "application_id": application_id,
                "patient_id": patient_id,
                "trial_id": trial_id
            },
            {
                "_id": 0,
                "message_id": 1,
                "sender_role": 1,
                "text": 1,
                "created_at": 1
            },
            sort=[
                ("created_at", -1),
                ("_id", -1)
            ]
        )

        results.append({

            "application_id": application_id,

            "patient_id": patient_id,

            "trial_id": trial_id,

            "full_name":
                patient.get("full_name"),

            "trial_title":
                trial.public_title
                if trial else trial_id,

            "application_status":
                application.get("status"),

            "participation_status":
                application.get(
                    "participation_status"
                ),

            "can_send":
                care_messaging_enabled(
                    application
                ),

            "synthetic_trial":
                application.get(
                    "synthetic_trial",
                    False
                ),

            "last_message":
                last_message,

            "updated_at":
                last_message["created_at"]
                if last_message
                else application.get("updated_at")

        })

    results.sort(
        key=lambda conversation: str(
            conversation.get("updated_at") or ""
        ),
        reverse=True
    )

    return results


@app.get("/care/conversations/{application_id}/messages")
def get_care_messages(
    application_id: str,
    limit: int = 100,
    user=Depends(current_user)
):

    if limit < 1 or limit > 200:

        raise HTTPException(
            422,
            "Message limit must be between 1 and 200."
        )

    store = store_factory()

    application = care_application_access(
        application_id,
        user,
        store
    )

    scope = {
        "application_id": application_id,
        "patient_id": application["patient_id"],
        "trial_id": application["trial_id"]
    }

    messages = list(
        store.db.care_messages.find(
            scope,
            {"_id": 0}
        ).sort([
            ("created_at", -1),
            ("_id", -1)
        ]).limit(limit)
    )

    messages.reverse()

    return {

        "application_id": application_id,

        "patient_id":
            application["patient_id"],

        "trial_id":
            application["trial_id"],

        "can_send":
            care_messaging_enabled(
                application
            ),

        "messages": messages

    }


@app.post(
    "/care/conversations/{application_id}/messages",
    status_code=201
)
def send_care_message(
    application_id: str,
    body: CareMessageIn,
    user=Depends(current_user)
):

    store = store_factory()

    application = care_application_access(
        application_id,
        user,
        store
    )

    if not care_messaging_enabled(application):

        raise HTTPException(
            409,
            "This conversation is read-only because "
            "the application or participation has ended."
        )

    text = body.message.strip()

    if not text:

        raise HTTPException(
            422,
            "Message cannot be empty."
        )

    message = {

        "message_id":
            store.new_id("MSG"),

        "application_id":
            application_id,

        "patient_id":
            application["patient_id"],

        "trial_id":
            application["trial_id"],

        "sender_role":
            user["role"],

        "sender_id":
            user["user_id"],

        "text":
            text,

        "kind":
            "human_message",

        "created_at":
            store.now()

    }

    store.insert(
        "care_messages",
        message
    )

    return {
        key: value
        for key, value in message.items()
        if key != "_id"
    }


# ==========================================
# ACCOUNT SETTINGS
# ==========================================

class SettingsUpdateIn(BaseModel):
    language: Literal[
        "english",
        "tamil",
        "tanglish"
    ]


class PasswordChangeIn(BaseModel):
    current_password: str = Field(
        min_length=1,
        max_length=256
    )
    new_password: str = Field(
        min_length=10,
        max_length=256
    )


@app.get("/auth/settings")
def get_account_settings(
    user=Depends(current_user)
):
    store = store_factory()

    if user["role"] == "patient":
        profile = patient_for(user, store)
    else:
        profile = user

    return {
        "user_id": user["user_id"],
        "full_name": profile.get("full_name"),
        "email": user["email"],
        "role": user["role"],
        "language": user.get("language", "english"),
        "organization": user.get("organization"),
        "designation": user.get("designation"),
        "authorization_status": user.get(
            "authorization_status"
        ),
        "created_at": user.get("created_at"),
        "password_changed_at": user.get(
            "password_changed_at"
        )
    }


@app.patch("/auth/settings")
def update_account_settings(
    body: SettingsUpdateIn,
    user=Depends(current_user)
):
    store = store_factory()

    store.update(
        "users",
        {"user_id": user["user_id"]},
        {
            "language": body.language,
            "updated_at": store.now()
        }
    )

    return {
        "language": body.language,
        "message": "Preferences saved."
    }


@app.post("/auth/change-password")
def change_account_password(
    body: PasswordChangeIn,
    user=Depends(current_user)
):
    store = store_factory()

    old_hash = user.get("password_hash", "")

    if not verify_password(
        body.current_password,
        old_hash
    ):
        raise HTTPException(
            400,
            "Current password is incorrect."
        )

    if body.current_password == body.new_password:
        raise HTTPException(
            422,
            "New password must be different."
        )

    if not body.new_password.strip():
        raise HTTPException(
            422,
            "Password cannot contain only whitespace."
        )

    new_hash = hash_password(body.new_password)

    result = store.db.users.update_one(
        {
            "user_id": user["user_id"],
            "password_hash": old_hash
        },
        {
            "$set": {
                "password_hash": new_hash,
                "password_changed_at": store.now(),
                "updated_at": store.now()
            }
        }
    )

    if result.modified_count != 1:
        raise HTTPException(
            409,
            "Account changed. Please sign in again."
        )

    return {
        "message": "Password changed successfully."
    }


class ScreeningShareIn(BaseModel):
    conversation_id: str
    confirm: Literal[True]


@app.post("/patient/screening/synchronize")
def synchronize_patient_screening(
    body: ScreeningShareIn,
    user=Depends(current_user)
):
    if user["role"] != "patient":
        raise HTTPException(
            403,
            "Patient role required."
        )

    store = store_factory()
    patient = patient_for(user, store)

    conversation = store.get(
        "conversations",
        "conversation_id",
        body.conversation_id
    )

    if (
        not conversation
        or conversation["patient_id"] != patient["patient_id"]
        or conversation["trial_id"] != "GENERAL"
    ):
        raise HTTPException(
            404,
            "AI conversation not found."
        )

    state = decode_state(
        conversation["agent3_state"]
    )

    if not state.disease or state.age is None:
        raise HTTPException(
            422,
            "Provide your disease and age first."
        )

    if state.patient_id != patient["patient_id"]:
        raise HTTPException(
            409,
            "Conversation patient mismatch."
        )

    save_screening_profile(
        store,
        state,
        patient["patient_id"]
    )

    reports = rescreen_patient_applications(
        store,
        trial_repo(),
        patient["patient_id"]
    )

    return {
        "message": "Screening information synchronized.",
        "updated_applications": len(reports),
        "reports": reports,
        "clinical_decision": "human_review_required"
    }

# ==========================================
# PATIENT MEDICAL RECORDS
# ==========================================

from datetime import date


class MedicalRecordIn(BaseModel):
    category: Literal[
        "condition",
        "allergy",
        "medical_history",
        "surgery",
        "hospitalization",
        "other"
    ]

    title: str = Field(min_length=2, max_length=200)

    description: str = Field(
        default="",
        max_length=3000
    )

    record_date: date | None = None

    status: Literal[
        "active",
        "resolved",
        "unknown"
    ] = "unknown"


def medical_record_payload(body: MedicalRecordIn):
    data = body.model_dump(mode="json")

    data["title"] = body.title.strip()
    data["description"] = body.description.strip()

    if len(data["title"]) < 2:
        raise HTTPException(
            status_code=422,
            detail="Enter a valid medical record title."
        )

    if (
        body.record_date
        and body.record_date > datetime.now(timezone.utc).date()
    ):
        raise HTTPException(
            status_code=422,
            detail="Record date cannot be in the future."
        )

    return data


# GET - List medical records

@app.get("/patient/medical-records")
def list_medical_records(
    user=Depends(current_user)
):
    if user["role"] != "patient":
        raise HTTPException(
            status_code=403,
            detail="Patient access required."
        )

    store = store_factory()
    patient = patient_for(user, store)

    return list(
        store.db.medical_records.find(
            {"patient_id": patient["patient_id"]},
            {"_id": 0}
        ).sort("created_at", -1)
    )


# POST - Create medical record

@app.post("/patient/medical-records", status_code=201)
def create_medical_record(
    body: MedicalRecordIn,
    user=Depends(current_user)
):
    if user["role"] != "patient":
        raise HTTPException(
            status_code=403,
            detail="Patient access required."
        )

    store = store_factory()
    patient = patient_for(user, store)

    data = medical_record_payload(body)

    record = {
        **data,
        "record_id": store.new_id("MEDREC"),
        "patient_id": patient["patient_id"],
        "source": "patient_reported",
        "verification_status": "unverified",
        "created_at": store.now(),
        "updated_at": store.now()
    }

    store.db.medical_records.insert_one(record)

    return {
        key: value
        for key, value in record.items()
        if key != "_id"
    }


# PUT - Update medical record

@app.put("/patient/medical-records/{record_id}")
def update_medical_record(
    record_id: str,
    body: MedicalRecordIn,
    user=Depends(current_user)
):
    if user["role"] != "patient":
        raise HTTPException(
            status_code=403,
            detail="Patient access required."
        )

    store = store_factory()
    patient = patient_for(user, store)

    data = medical_record_payload(body)

    data["updated_at"] = store.now()
    data["verification_status"] = "unverified"

    query = {
        "record_id": record_id,
        "patient_id": patient["patient_id"]
    }

    result = store.db.medical_records.find_one_and_update(
        query,
        {"$set": data},
        projection={"_id": 0},
        return_document=True
    )

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Medical record not found."
        )

    return result


# DELETE - Remove medical record

@app.delete("/patient/medical-records/{record_id}")
def delete_medical_record(
    record_id: str,
    user=Depends(current_user)
):
    if user["role"] != "patient":
        raise HTTPException(
            status_code=403,
            detail="Patient access required."
        )

    store = store_factory()
    patient = patient_for(user, store)

    result = store.db.medical_records.delete_one({
        "record_id": record_id,
        "patient_id": patient["patient_id"]
    })

    if result.deleted_count != 1:
        raise HTTPException(
            status_code=404,
            detail="Medical record not found."
        )

    return {
        "message": "Medical record deleted successfully.",
        "record_id": record_id
    }
