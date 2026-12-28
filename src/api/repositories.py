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
                # Patient request tracking
        db.patient_requests.create_index(
            "request_id", unique=True
        )

        db.patient_requests.create_index(
            [("patient_id", 1), ("trial_id", 1), ("status", 1)]
        )

        db.patient_requests.create_index(
            [("application_id", 1), ("created_at", -1)]
        )

        db.patient_requests.create_index(
            [("requested_by", 1), ("status", 1)]
        )

        # Patient and administrator notifications
        db.notifications.create_index(
            "notification_id", unique=True
        )

        db.notifications.create_index(
            [
                ("recipient_user_id", 1),
                ("is_read", 1),
                ("created_at", -1)
            ]
        )

        db.notifications.create_index(
            [("request_id", 1)]
        )
        db.medical_records.create_index(
            "record_id",
            unique=True
        )

        db.medical_records.create_index([
            ("patient_id", 1),
            ("created_at", -1)
        ])
        db.personal_reports.create_index(
            "report_id",
            unique=True
        )

        db.personal_reports.create_index([
            ("patient_id", 1),
            ("created_at", -1)
        ])
        db.medications.create_index(
            "medication_id",
            unique=True
        )

        db.medications.create_index([
            ("patient_id", 1),
            ("created_at", -1)
        ])
        db.appointments.create_index(
            "appointment_id",
            unique=True,
            sparse=True
        )

        db.appointments.create_index([
            ("trial_id", 1),
            ("status", 1)
        ])
        db["coordination_tasks"].create_index(
            [("task_id", 1)]
        )

        db["coordination_tasks"].create_index([
            ("trial_id", 1),
            ("status", 1)
        ])

        db["coordination_tasks"].create_index([
            ("trial_id", 1),
            ("due_at", 1)
        ])
        db["care_messages"].create_index(
            [("message_id", 1)],
            unique=True
        )

        db["care_messages"].create_index([
            ("application_id", 1),
            ("patient_id", 1),
            ("trial_id", 1),
            ("created_at", -1)
        ])

        db["care_messages"].create_index([
            ("patient_id", 1),
            ("trial_id", 1)
        ])
        self.db.screening_profiles.create_index(
    "patient_id",
    unique=True
)
        for collection in ('appointments','coordination_tasks','reminders','escalations','audit_logs','screening_reports','medications'):
            db[collection].create_index([('patient_id',1),('trial_id',1)])
    def insert(self, collection, record):
        try: self.db[collection].insert_one(record); return record
        except DuplicateKeyError as exc: raise ValueError('Record already exists.') from exc
    def get(self, collection, key, value): return self.db[collection].find_one({key:value}, {'_id':0})
    def list(self, collection, query=None):
        records = list(
            self.db[collection]
            .find(query or {}, {'_id': 0})
            .sort('created_at', -1)
        )

        if collection == 'documents':
            for record in records:
                for key in list(record.keys()):
                    if isinstance(
                        record[key],
                        (bytes, bytearray, memoryview)
                    ):
                        record.pop(key)

        return records
    def update(self, collection, query, fields): return self.db[collection].find_one_and_update(query, {'$set':fields}, return_document=True, projection={'_id':0})
    def append(self, collection, query, field, value): return self.db[collection].find_one_and_update(query, {'$push':{field:value}}, return_document=True, projection={'_id':0})
    def new_id(self, prefix): return f'{prefix}-{uuid4().hex[:12].upper()}'
    @staticmethod
    def now(): return datetime.now(timezone.utc).isoformat()
