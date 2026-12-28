
import React, {
  useEffect,
  useState,
  useCallback
} from 'react';

import {
  Users,
  UserCheck,
  ShieldCheck,
  Clock,
  CheckCircle,
  FileText,
  CalendarDays,
  ClipboardList,
  Search,
  RefreshCw,
  Bot,
  ChevronDown,
  ChevronUp,
  X,
  History
} from 'lucide-react';

import './medical-records.css';
import './trial-applications.css';
import './trial-management.css';
import './approved-patients.css';

const STATUS_LABELS = {
  consent_pending: 'Consent pending',
  consent_received: 'Consent received',
  consent_verified: 'Consent verified',
  enrolled: 'Enrolled',
  active_follow_up: 'Active follow-up',
  completed: 'Completed',
  withdrawn: 'Withdrawn'
};

const NEXT_ACTION = {
  consent_pending: 'consent_received',
  consent_received: 'consent_verified',
  consent_verified: 'enrolled',
  enrolled: 'active_follow_up',
  active_follow_up: 'completed'
};

const ACTION_LABELS = {
  consent_received: 'Record consent received',
  consent_verified: 'Confirm consent verification',
  enrolled: 'Confirm enrollment',
  active_follow_up: 'Start follow-up',
  completed: 'Confirm completion',
  withdrawn: 'Record patient withdrawal'
};

const STAGES = [
  'consent_pending',
  'consent_received',
  'consent_verified',
  'enrolled',
  'active_follow_up',
  'completed'
];

function display(value) {
  return value === null ||
    value === undefined ||
    value === ''
    ? 'Not available'
    : String(value).replaceAll('_', ' ');
}

function formatDate(value) {
  if (!value) return 'Not recorded';

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? 'Not recorded'
    : date.toLocaleString('en-IN');
}

function isTerminal(status) {
  return ['completed', 'withdrawn'].includes(status);
}

export default function ApprovedPatients({
  token,
  api,
  onAdminRequests,
  onSaved
}) {

  const [patients, setPatients] = useState([]);
  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState('all');
  const [expanded, setExpanded] = useState(null);

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [modal, setModal] = useState(null);
  const [note, setNote] = useState('');
  const [documentId, setDocumentId] = useState('');
  const [documents, setDocuments] = useState([]);
  const [documentLoading, setDocumentLoading] =
    useState(false);

  const [taskItems, setTaskItems] = useState('');
  const [confirmed, setConfirmed] = useState(false);

  const loadPatients = useCallback(async () => {

    try {

      const result = await api(
        '/admin/approved-patients',
        { token }
      );

      if (!Array.isArray(result)) {
        throw new Error(
          'Invalid approved patients response.'
        );
      }

      setPatients(result);
      setError('');

    } catch (err) {

      setPatients([]);
      setError(err.message);

    } finally {

      setLoading(false);

    }

  }, [token, api]);

  useEffect(() => {

    loadPatients();

    const interval = setInterval(
      loadPatients,
      15000
    );

    return () => clearInterval(interval);

  }, [loadPatients]);

  useEffect(() => {

    let active = true;

    setDocuments([]);
    setDocumentLoading(false);

    if (
      !modal ||
      modal.type !== 'participation' ||
      modal.action !== 'consent_received'
    ) {
      return;
    }

    async function loadDocuments() {

      setDocumentLoading(true);

      try {

        const result = await api(
          `/admin/patients/${encodeURIComponent(
            modal.patient.patient_id
          )}`,
          { token }
        );

        const available = (
          result.documents || []
        ).filter(document =>

          document.trial_id ===
            modal.patient.trial_id &&

          Boolean(document.filename) &&

          [
            'received',
            'under_review',
            'verified'
          ].includes(document.status)

        );

        if (active) {
          setDocuments(available);
        }

      } catch (err) {

        if (active) {
          setError(err.message);
        }

      } finally {

        if (active) {
          setDocumentLoading(false);
        }

      }

    }

    loadDocuments();

    return () => {
      active = false;
    };

  }, [modal, token, api]);

  function resetForm() {
    setNote('');
    setDocumentId('');
    setTaskItems('');
    setConfirmed(false);
    setError('');
    setSuccess('');
  }

  function openParticipation(patient, action) {

    resetForm();

    setModal({
      type: 'participation',
      patient,
      action
    });

  }

  function openCoordination(patient) {

    resetForm();

    setModal({
      type: 'coordination',
      patient
    });

  }

  function closeModal() {

    if (busy) return;

    setModal(null);
    resetForm();

  }

  async function submitParticipation(event) {

    event.preventDefault();

    if (!modal || busy) return;

    if (note.trim().length < 3) {
      setError('Provide a confirmation note.');
      return;
    }

    if (!confirmed) {
      setError('Human confirmation is required.');
      return;
    }

    if (
      modal.action === 'consent_received' &&
      !documentId
    ) {
      setError('Select the actual consent document.');
      return;
    }

    setBusy(true);
    setError('');

    try {

      await api(
        `/admin/applications/${encodeURIComponent(
          modal.patient.application_id
        )}/participation`,
        {
          token,
          method: 'PATCH',
          body: JSON.stringify({
            action: modal.action,
            note: note.trim(),

            consent_document_id:
              modal.action === 'consent_received'
                ? documentId
                : null
          })
        }
      );

      setModal(null);

      setSuccess(
        'Participation status updated successfully.'
      );

      await loadPatients();

      if (onSaved) {
        await onSaved();
      }

    } catch (err) {

      setError(err.message);

    } finally {

      setBusy(false);

    }

  }

  async function submitCoordination(event) {

    event.preventDefault();

    if (!modal || busy) return;

    const items = taskItems
      .split('\n')
      .map(item => item.trim())
      .filter(Boolean);

    if (!items.length) {
      setError('Enter at least one coordination task.');
      return;
    }

    if (
      items.length > 10 ||
      items.some(item => item.length > 500)
    ) {
      setError(
        'Enter up to 10 tasks, maximum 500 characters each.'
      );
      return;
    }

    if (!confirmed) {
      setError('Confirm the coordination instructions.');
      return;
    }

    setBusy(true);
    setError('');

    try {

      await api(
        `/admin/applications/${encodeURIComponent(
          modal.patient.application_id
        )}/coordinate`,
        {
          token,
          method: 'POST',
          body: JSON.stringify({

            application_id:
              modal.patient.application_id,

            items

          })
        }
      );

      setModal(null);

      setSuccess(
        'Agent 4 coordination tasks created successfully.'
      );

      await loadPatients();

      if (onSaved) {
        await onSaved();
      }

    } catch (err) {

      setError(err.message);

    } finally {

      setBusy(false);

    }

  }

  const consentPending = patients.filter(
    patient => [
      'consent_pending',
      'consent_received'
    ].includes(patient.participation_status)
  ).length;

  const enrolled = patients.filter(
    patient => [
      'enrolled',
      'active_follow_up'
    ].includes(patient.participation_status)
  ).length;

  const completed = patients.filter(
    patient =>
      patient.participation_status === 'completed'
  ).length;

  const visiblePatients = patients.filter(patient => {

    const text = [
      patient.full_name,
      patient.patient_id,
      patient.application_id,
      patient.trial_id,
      patient.trial_title
    ].filter(Boolean).join(' ').toLowerCase();

    return text.includes(
      search.trim().toLowerCase()
    ) && (
      filter === 'all' ||
      patient.participation_status === filter
    );

  });

  return (

    <div className="mr-container">

      <div className="mr-banner">

        <div>
          <h2>Approved patients</h2>

          <p>
            Manage consent, enrollment and
            authorized clinical trial coordination.
          </p>
        </div>

        <div className="td-banner-actions">
          <button onClick={loadPatients}>
            <RefreshCw size={18}/>
            Refresh
          </button>
        </div>

      </div>

      <div className="mr-stats ap-stats">

        <article>
          <Users size={25}/>
          <span>Approved applications</span>
          <strong>{patients.length}</strong>
        </article>

        <article>
          <Clock size={25}/>
          <span>Consent awaiting verification</span>
          <strong>{consentPending}</strong>
        </article>

        <article>
          <UserCheck size={25}/>
          <span>Currently enrolled</span>
          <strong>{enrolled}</strong>
        </article>

        <article>
          <CheckCircle size={25}/>
          <span>Completed participation</span>
          <strong>{completed}</strong>
        </article>

      </div>

      <div className="mr-notice">
        <ShieldCheck size={18}/>
        Application approval does not establish
        informed consent or clinical trial enrollment.
        Authorized human confirmation is required.
      </div>

      {error && !modal && (
        <div className="mr-error">{error}</div>
      )}

      {success && (
        <div className="ap-success">
          <CheckCircle size={18}/>
          {success}
        </div>
      )}

      <div className="ta-toolbar">

        <div className="ta-search">
          <Search size={18}/>

          <input
            value={search}
            onChange={event =>
              setSearch(event.target.value)
            }
            placeholder="Search patient, application or trial"
            aria-label="Search approved patients"
          />
        </div>

        <select
          value={filter}
          onChange={event =>
            setFilter(event.target.value)
          }
          aria-label="Participation status"
        >

          <option value="all">
            All participation stages
          </option>

          {Object.entries(STATUS_LABELS).map(
            ([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            )
          )}

        </select>

      </div>

      {loading ? (

        <p>Loading approved patients...</p>

      ) : visiblePatients.length === 0 ? (

        <div className="mr-empty">
          <Users size={42}/>
          <h3>No matching approved patients</h3>
          <p>
            Approved applications from authorized
            trials will appear here.
          </p>
        </div>

      ) : visiblePatients.map(patient => {

        const status =
          patient.participation_status ||
          'consent_pending';

        const currentStage = STAGES.indexOf(status);

        const nextAction = NEXT_ACTION[status];

        const terminal = isTerminal(status);

        const open =
          expanded === patient.application_id;

        return (

          <article
            className="tm-card"
            key={patient.application_id}
          >

            <div className="tm-card-header">

              <div className="tm-trial-icon">
                <UserCheck size={27}/>
              </div>

              <div className="tm-trial-info">

                <h3>
                  {patient.full_name || 'Patient'}
                </h3>

                <small>{patient.patient_id}</small>

                <p>
                  Age: {patient.age ?? 'Not provided'}
                  {' · '}
                  {display(patient.gender)}
                </p>

                <p>{patient.trial_title}</p>

                <small>
                  {patient.trial_id}
                  {' · '}
                  {patient.application_id}
                </small>

              </div>

              <span className={`ap-status ap-${status}`}>
                {STATUS_LABELS[status] || display(status)}
              </span>

            </div>

            {patient.synthetic_trial && (
              <div className="tm-meta">
                <span className="tm-synthetic">
                  Synthetic clinical trial
                </span>
              </div>
            )}

            {status === 'withdrawn' ? (

              <div className="ap-withdrawn">
                Participation withdrawn.
                No new coordination should be initiated.
              </div>

            ) : (

              <div className="ap-lifecycle">

                {STAGES.map((stage, index) => (

                  <div
                    key={stage}
                    className={
                      'ap-stage ' +

                      (index < currentStage
                        ? 'done'
                        : index === currentStage
                          ? 'current'
                          : '')
                    }
                  >

                    <span className="ap-stage-icon">

                      {index < currentStage ||
                      status === 'completed' ? (

                        <CheckCircle size={17}/>

                      ) : (

                        index + 1

                      )}

                    </span>

                    <small>{STATUS_LABELS[stage]}</small>

                  </div>

                ))}

              </div>

            )}

            <div className="ap-count-grid">

              <div>
                <FileText size={20}/>
                <small>Verified documents</small>

                <strong>
                  {patient.document_counts?.verified || 0}
                  {' / '}
                  {patient.document_counts?.total || 0}
                </strong>
              </div>

              <div>
                <CalendarDays size={20}/>
                <small>Scheduled appointments</small>

                <strong>
                  {patient.appointment_counts?.scheduled || 0}
                </strong>
              </div>

              <div>
                <ClipboardList size={20}/>
                <small>Pending coordination tasks</small>

                <strong>
                  {patient.task_counts?.pending || 0}
                </strong>
              </div>

            </div>

            {!terminal && (

              <div className="ap-actions">

                {patient.can_coordinate && nextAction && (

                  <button
                    className="ap-primary"
                    onClick={() =>
                      openParticipation(patient, nextAction)
                    }
                  >
                    <ShieldCheck size={17}/>
                    {ACTION_LABELS[nextAction]}
                  </button>

                )}

                {patient.can_coordinate && (

                  <button
                    className="tm-action-button"
                    onClick={() =>
                      openCoordination(patient)
                    }
                  >
                    <Bot size={17}/>
                    Agent 4 coordination
                  </button>

                )}

                <button
                  className="tm-action-button"
                  onClick={() =>
                    onAdminRequests(patient)
                  }
                >
                  <FileText size={17}/>
                  Request information
                </button>

                {patient.can_coordinate && (

                  <button
                    className="ap-danger"
                    onClick={() =>
                      openParticipation(
                        patient,
                        'withdrawn'
                      )
                    }
                  >
                    Record withdrawal
                  </button>

                )}

              </div>

            )}

            {!patient.can_coordinate && !terminal && (
              <div className="mr-notice">
                <ShieldCheck size={17}/>
                Participation changes require delegated
                CRC coordination permission.
              </div>
            )}

            <div className="tm-card-footer">

              <span>
                Approved: {formatDate(patient.reviewed_at)}
              </span>

              <button
                className="tm-action-button"
                onClick={() =>
                  setExpanded(
                    open ? null : patient.application_id
                  )
                }
              >
                <History size={17}/>

                Participation history

                {open
                  ? <ChevronUp size={17}/>
                  : <ChevronDown size={17}/>
                }

              </button>

            </div>

            {open && (

              <div className="tm-details">

                <div className="tm-detail-grid">

                  <div className="tm-detail-field">
                    <small>Consent document ID</small>
                    <strong>
                      {display(patient.consent_document_id)}
                    </strong>
                  </div>

                  <div className="tm-detail-field">
                    <small>Consent verified</small>
                    <strong>
                      {formatDate(patient.consent_verified_at)}
                    </strong>
                  </div>

                  <div className="tm-detail-field">
                    <small>Enrollment date</small>
                    <strong>
                      {formatDate(patient.enrolled_at)}
                    </strong>
                  </div>

                  <div className="tm-detail-field">
                    <small>Completion date</small>
                    <strong>
                      {formatDate(patient.completed_at)}
                    </strong>
                  </div>

                  <div className="tm-detail-field">
                    <small>Withdrawal date</small>
                    <strong>
                      {formatDate(patient.withdrawn_at)}
                    </strong>
                  </div>

                </div>

                {(patient.participation_history || [])
                  .length === 0 ? (

                  <p>No participation changes recorded.</p>

                ) : patient.participation_history.map(
                  (entry, index) => (

                    <div
                      className="ap-history"
                      key={`${entry.timestamp}-${index}`}
                    >

                      <strong>
                        {display(entry.previous_status)}
                        {' → '}
                        {display(entry.new_status)}
                      </strong>

                      <p>{entry.note}</p>

                      <small>
                        {formatDate(entry.timestamp)}
                      </small>

                      <small>
                        Recorded by: {entry.performed_by}
                      </small>

                    </div>

                  )
                )}

              </div>

            )}

          </article>

        );

      })}

      {modal && (

        <div className="ap-overlay">

          <section
            className="ap-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="ap-modal-title"
          >

            <div className="ap-modal-header">

              <div>

                <h3 id="ap-modal-title">
                  {modal.type === 'coordination'
                    ? 'Agent 4 coordination'
                    : ACTION_LABELS[modal.action]
                  }
                </h3>

                <p>
                  {modal.patient.full_name ||
                    modal.patient.patient_id}
                </p>

                <small>{modal.patient.trial_id}</small>

              </div>

              <button
                className="ap-close"
                disabled={busy}
                onClick={closeModal}
                aria-label="Close"
              >
                <X size={22}/>
              </button>

            </div>

            {error && (
              <div className="mr-error">{error}</div>
            )}

            {modal.type === 'participation' ? (

              <form onSubmit={submitParticipation}>

                {modal.action === 'consent_received' && (

                  <label>

                    Actual informed consent document

                    <select
                      required
                      value={documentId}
                      disabled={documentLoading || busy}
                      onChange={event =>
                        setDocumentId(event.target.value)
                      }
                    >

                      <option value="">
                        {documentLoading
                          ? 'Loading documents...'
                          : 'Select consent document'
                        }
                      </option>

                      {documents.map(document => (

                        <option
                          key={document.document_id}
                          value={document.document_id}
                        >
                          {document.document_name}
                          {' — '}
                          {display(document.status)}
                        </option>

                      ))}

                    </select>

                    <small>
                      Select only the actual informed consent
                      document, not an unrelated medical report.
                    </small>

                  </label>

                )}

                {modal.action === 'consent_verified' && (
                  <div className="mr-notice">
                    Verify the actual informed consent
                    process and document before confirming.
                    Document status must already be verified.
                  </div>
                )}

                {modal.action === 'enrolled' && (
                  <div className="mr-notice">
                    Confirm enrollment only after all
                    required clinical and protocol checks
                    have been completed by the clinical team.
                  </div>
                )}

                {modal.action === 'withdrawn' && (
                  <div className="ap-withdrawn">
                    Record an actual patient withdrawal.
                    Do not use this action to remove an
                    inconvenient patient from the trial.
                  </div>
                )}

                <label>

                  Confirmation note

                  <textarea
                    required
                    minLength={3}
                    maxLength={2000}
                    rows={4}
                    value={note}
                    disabled={busy}
                    onChange={event =>
                      setNote(event.target.value)
                    }
                    placeholder="Record the verified reason or clinical team confirmation..."
                  />

                </label>

                <label className="ap-confirm">

                  <input
                    type="checkbox"
                    checked={confirmed}
                    disabled={busy}
                    onChange={event =>
                      setConfirmed(event.target.checked)
                    }
                  />

                  I confirm that this action reflects
                  an actual authorized human decision.

                </label>

                <button
                  type="submit"
                  className="ap-primary"
                  disabled={busy || !confirmed}
                >
                  {busy ? 'Saving...' : 'Confirm and save'}
                </button>

              </form>

            ) : (

              <form onSubmit={submitCoordination}>

                <div className="mr-notice">
                  <Bot size={18}/>
                  Agent 4 creates coordination tasks from
                  your approved instructions.
                  It does not make clinical decisions.
                </div>

                {![
                  'enrolled',
                  'active_follow_up'
                ].includes(
                  modal.patient.participation_status
                ) && (

                  <div className="mr-notice">
                    Patient is not yet enrolled.
                    Enter only pre-enrollment administrative
                    coordination tasks.
                  </div>

                )}

                <label>

                  Coordination instructions
                  (one task per line)

                  <textarea
                    required
                    rows={6}
                    maxLength={5000}
                    value={taskItems}
                    disabled={busy}
                    onChange={event =>
                      setTaskItems(event.target.value)
                    }
                    placeholder={
                      'Confirm document readiness\n' +
                      'Coordinate appointment availability\n' +
                      'Check pending administrative requirements'
                    }
                  />

                </label>

                <label className="ap-confirm">

                  <input
                    type="checkbox"
                    checked={confirmed}
                    disabled={busy}
                    onChange={event =>
                      setConfirmed(event.target.checked)
                    }
                  />

                  I authorize these coordination tasks.

                </label>

                <button
                  className="ap-primary"
                  type="submit"
                  disabled={busy || !confirmed}
                >
                  <Bot size={18}/>

                  {busy
                    ? 'Creating tasks...'
                    : 'Start Agent 4 coordination'
                  }

                </button>

              </form>

            )}

          </section>

        </div>

      )}

    </div>

  );

}
