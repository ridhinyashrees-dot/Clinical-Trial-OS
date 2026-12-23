import os
from uuid import uuid4

import pytest
from pymongo import MongoClient
from api.repositories import MongoStore

@pytest.mark.skipif(os.getenv('RUN_MONGODB_TESTS')!='1',reason='Set RUN_MONGODB_TESTS=1 for local MongoDB persistence tests.')
def test_synthetic_records_survive_store_recreation():
    client=MongoClient(os.getenv('MONGODB_URI','mongodb://127.0.0.1:27017/'),serverSelectionTimeoutMS=3000)
    client.admin.command('ping')
    name='ctos_test_'+uuid4().hex
    db=client[name]
    try:
        first=MongoStore(db)
        patient={'patient_id':'PAT-SYN-001','user_id':'USR-SYN-001','full_name':'Synthetic Patient One','created_at':first.now()}
        first.insert('patients',patient)
        first.insert('applications',{'application_id':'APP-SYN-001','patient_id':patient['patient_id'],'trial_id':'SYN-TR-001','status':'application_submitted','created_at':first.now()})
        first.insert('conversations',{'conversation_id':'CONV-SYN-001','patient_id':patient['patient_id'],'trial_id':'SYN-TR-001','messages':[{'sender_role':'admin','sender_id':'USR-SYN-ADMIN','text':'Synthetic document request'}],'created_at':first.now()})
        # A new repository instance represents a backend/controller recreation.
        second=MongoStore(client[name])
        assert second.get('patients','patient_id','PAT-SYN-001')['full_name']=='Synthetic Patient One'
        assert second.list('applications',{'patient_id':'PAT-SYN-001'})[0]['status']=='application_submitted'
        assert second.get('conversations','conversation_id','CONV-SYN-001')['messages'][0]['sender_id']=='USR-SYN-ADMIN'
    finally:
        client.drop_database(name)
        client.close()
