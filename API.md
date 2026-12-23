# Clinical-Trial-OS API

Base URL: `http://127.0.0.1:8000`. Send `Authorization: Bearer <access_token>` for protected routes. IDs in requests must refer to records visible to that authenticated principal. JSON bodies use the Pydantic models named below. Errors use FastAPI's `{ "detail": "..." }` response.

| Method and path | Request | Response | Authorization |
|---|---|---|---|
| `GET /health` | none | service and MongoDB status | public |
| `POST /auth/register/patient` | `PatientRegistration` | generated patient ID | public |
| `POST /auth/register/admin` | `AdminRegistration` | pending user ID | public; no access granted |
| `POST /auth/login` | `Login` | bearer token, role, user ID | public |
| `GET /auth/me` | none | current user, no password hash | authenticated |
| `POST /auth/logout` | none | logout acknowledgement | authenticated; client discards token |
| `POST /admin/authorize` | `GrantAccess` | updated admin record | delegated admin (`can_authorize_admins`) |
| `GET /patient/profile` | none | own patient profile | patient |
| `PATCH /patient/profile` | `ProfileUpdate` | updated own profile | patient |
| `GET /patient/dashboard` | none | own profile and records | patient |
| `GET /patient/trials?disease=...` | query | existing Agent 1/2 pipeline report | patient |
| `POST /patient/applications` | `ApplicationIn` | application; status submitted, decision pending human review | patient |
| `GET /patient/applications` | none | own applications | patient |
| `GET /patient/conversations` | none | own conversations | patient |
| `POST /patient/conversations` | `ConversationIn` | conversation for own application | patient |
| `GET /conversations/{id}` | none | conversation messages, no internal Agent 3 state | owning patient or admin authorized for trial |
| `POST /conversations/{id}/messages` | `MessageIn` | message and Agent 3 response for patient messages | owning patient or authorized admin |
| `POST /patient/documents?trial_id=...&document_name=...` | multipart `file` | document metadata | patient with application in trial |
| `GET /patient/documents` | none | own document metadata | patient |
| `GET /admin/dashboard` | none | applications, associated patients, documents and counts in authorized trials | authorized admin |
| `GET /admin/patients/{patient_id}` | none | patient record bundle in authorized trials | authorized admin |
| `POST /admin/patients/{patient_id}/conversations` | `ConversationIn` | patient/trial conversation | authorized admin |
| `POST /admin/patients/{patient_id}/documents/request` | `AdminMessage` | request message plus requested document metadata | authorized admin |
| `POST /admin/applications/{id}/review` | `ReviewIn` | updated application | authorized admin for trial |
| `PATCH /admin/documents/{id}` | `DocumentStatusIn` | updated metadata/status | authorized admin for trial; verification identity must match token user |
| `POST /admin/applications/{id}/coordinate` | `CoordinationIn` | Agent 4 report | authorized admin with `can_coordinate`, approved application |

`PatientRegistration`: `full_name`, `email`, `password` (10+ characters), `age`, optional `gender`, `phone`. `AdminRegistration`: `full_name`, `email`, `password`, `organization`, `designation`. `Login`: `email`, `password`, `role` (`patient` or `admin`). `GrantAccess`: `user_id`, nonempty `trials`. `ApplicationIn` and `ConversationIn`: `trial_id`. `MessageIn`: `message`. `ProfileUpdate`: optional `age`, `gender`, `phone`. `ReviewIn`: `decision` (`approved`, `rejected`, `information_required`) and optional `note`. `AdminMessage`: `message`, `trial_id`. `DocumentStatusIn`: `status`, optional `verified_by`. `CoordinationIn`: `application_id`, nonempty `items`.

Agent 2 output is preliminary screening only. `approved` in the review endpoint records human CRC review; Agent 4 is gated separately by `can_coordinate` and approved status. Document upload stores metadata and binary content in MongoDB; it does not verify clinical evidence.
