from datetime import datetime, timezone
from uuid import uuid4
from pymongo.errors import DuplicateKeyError

class MongoStore:
    """Small persistence boundary; domain services own validation and policy."""
    def __init__(self, db):
        self.db=db
        for name, key in [('users','email'),('patients','patient_id'),('applications','application_id'),('conversations','conversation_id'),('documents','document_id')]: db[name].create_index(key, unique=True)
        db.applications.create_index([('patient_id',1),('trial_id',1)], unique=True)
        db.conversations.create_index([('patient_id',1),('trial_id',1)])
        db.documents.create_index([('patient_id',1),('trial_id',1)])
        db.applications.create_index([('trial_id',1),('status',1)])
        db.conversations.create_index([('patient_id',1),('trial_id',1),('created_at',-1)])
        db.documents.create_index([('patient_id',1),('status',1)])
        for collection in ('appointments','coordination_tasks','reminders','escalations','audit_logs','screening_reports','medications'):
            db[collection].create_index([('patient_id',1),('trial_id',1)])
    def insert(self, collection, record):
        try: self.db[collection].insert_one(record); return record
        except DuplicateKeyError as exc: raise ValueError('Record already exists.') from exc
    def get(self, collection, key, value): return self.db[collection].find_one({key:value}, {'_id':0})
    def list(self, collection, query=None): return list(self.db[collection].find(query or {}, {'_id':0}).sort('created_at',-1))
    def update(self, collection, query, fields): return self.db[collection].find_one_and_update(query, {'$set':fields}, return_document=True, projection={'_id':0})
    def append(self, collection, query, field, value): return self.db[collection].find_one_and_update(query, {'$push':{field:value}}, return_document=True, projection={'_id':0})
    def new_id(self, prefix): return f'{prefix}-{uuid4().hex[:12].upper()}'
    @staticmethod
    def now(): return datetime.now(timezone.utc).isoformat()
