"""Versioned BSON-safe persistence for Agent 3's dataclass conversation state."""
from agent3.schemas import ConversationState, Language, PendingQuestion, SelfReport
from integration.pipeline import PipelineReport

STATE_VERSION=1

def encode_state(state: ConversationState) -> dict:
    return {'version':STATE_VERSION,'patient_id':state.patient_id,'age':state.age,'sex':state.sex,'disease':state.disease,'city':state.city,'state_name':state.state_name,'medications':list(state.medications),'medication_history_complete':state.medication_history_complete,'lab_values':dict(state.lab_values),'lab_units':dict(state.lab_units),'sex_skipped':state.sex_skipped,'language':state.language.value,'self_reported':{k:{'description':v.description,'group':v.group,'answer':v.answer} for k,v in state.self_reported.items()},'asked':list(state.asked),'answered':sorted(state.answered),'pending':[vars(q) for q in state.pending],'focus_trial_id':state.focus_trial_id,'history':[list(x) for x in state.history],'report':state.report.model_dump(mode='json') if state.report else None,'manual_questions_asked':state.manual_questions_asked}

def decode_state(data: dict) -> ConversationState:
    if not isinstance(data,dict) or data.get('version')!=STATE_VERSION: raise ValueError('Unsupported Agent 3 state format.')
    return ConversationState(patient_id=data['patient_id'],age=data.get('age'),sex=data.get('sex'),disease=data.get('disease'),city=data.get('city'),state_name=data.get('state_name'),medications=list(data.get('medications',[])),medication_history_complete=data.get('medication_history_complete'),lab_values=dict(data.get('lab_values',{})),lab_units=dict(data.get('lab_units',{})),sex_skipped=bool(data.get('sex_skipped',False)),language=Language(data.get('language','en')),self_reported={k:SelfReport(**v) for k,v in data.get('self_reported',{}).items()},asked=list(data.get('asked',[])),answered=set(data.get('answered',[])),pending=[PendingQuestion(**q) for q in data.get('pending',[])],focus_trial_id=data.get('focus_trial_id'),history=[tuple(x) for x in data.get('history',[])],report=PipelineReport.model_validate(data['report']) if data.get('report') else None,manual_questions_asked=int(data.get('manual_questions_asked',0)))
