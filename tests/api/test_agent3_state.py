from agent3.schemas import ConversationState, Language, PendingQuestion, SelfReport
from api.agent3_state import decode_state, encode_state

def test_agent3_conversation_state_round_trip():
    state=ConversationState(patient_id='PAT-SYN-001',age=52,sex='Female',disease='Breast Cancer',city='Pune',state_name='Maharashtra',medications=['synthetic med'],medication_history_complete=True,lab_values={'hemoglobin':12.1},lab_units={'hemoglobin':'g/dL'},sex_skipped=True,language=Language.TA,self_reported={'x':SelfReport('criterion','inclusion','yes')},asked=['age'],answered={'age','sex'},pending=[PendingQuestion('lab:hemoglobin','lab','Hemoglobin','inclusion','hemoglobin','g/dL',2)],focus_trial_id='SYN-TR-031',history=[('patient','synthetic'),('assistant','response')],manual_questions_asked=2)
    restored=decode_state(encode_state(state))
    assert restored==state
    assert isinstance(restored.answered,set)
    assert isinstance(restored.pending[0],PendingQuestion)
    assert restored.language is Language.TA
