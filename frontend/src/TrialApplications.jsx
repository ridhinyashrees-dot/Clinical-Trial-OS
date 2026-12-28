
import React, { useEffect, useState } from 'react';
import ScreeningReport from './ScreeningReport';
import {
  FlaskConical, ClipboardList, Clock,
  CheckCircle, XCircle, AlertCircle,
  Bot, Search, RefreshCw, ArrowRight,
  ShieldCheck, X, Save
} from 'lucide-react';

import './medical-records.css';
import './trial-applications.css';

const STATUS_LABELS = {
  application_submitted: 'Application submitted',
  pending_crc_review: 'Awaiting clinical review',
  information_required: 'Additional information required',
  approved: 'Approved by reviewer',
  rejected: 'Application rejected',
  withdrawn: 'Application withdrawn',
  completed: 'Completed'
};

const REVIEWABLE = [
  'application_submitted',
  'pending_crc_review',
  'information_required'
];

function formatDate(value) {
  if (!value) return 'Not available';

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? 'Not available'
    : date.toLocaleString('en-IN', {
        dateStyle: 'medium',
        timeStyle: 'short'
      });
}

function statusLabel(status) {
  return STATUS_LABELS[status] ||
    String(status || 'unknown').replaceAll('_', ' ');
}

function ApplicationProgress({ application }) {
  const status = application.status;

  const steps = [
    {
      label: 'Application submitted',
      state: 'done'
    },
    {
      label: 'Human review',
      state: status === 'application_submitted'
        ? 'pending'
        : ['approved', 'rejected', 'completed'].includes(status)
          ? 'done'
          : status === 'withdrawn'
            ? 'pending'
            : 'active'
    },
    {
      label: status === 'rejected'
        ? 'Application rejected'
        : status === 'withdrawn'
          ? 'Application withdrawn'
          : status === 'information_required'
            ? 'Additional information required'
            : 'Reviewer decision',

      state: status === 'approved'
        ? 'done'
        : ['rejected', 'withdrawn'].includes(status)
          ? 'closed'
          : status === 'information_required'
            ? 'active'
            : 'pending'
    }
  ];

  return (
    <div className="ta-progress">
      {steps.map((step, index) => (
        <div
          className={`ta-step ta-step-${step.state}`}
          key={index}
        >
          <span className="ta-step-icon">
            {step.state === 'done' ? (
              <CheckCircle size={18}/>
            ) : step.state === 'closed' ? (
              <XCircle size={18}/>
            ) : (
              <Clock size={18}/>
            )}
          </span>

          <span>{step.label}</span>
        </div>
      ))}
    </div>
  );
}

export default function TrialApplications({
  token,
  api,
  isPatient,
  onDiscover,
  onPatientRequests,
  onAdminRequests,
  onSaved
}) {
  const [applications, setApplications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  const [filter, setFilter] = useState(
    isPatient ? 'all' : 'pending'
  );

  const [search, setSearch] = useState('');
  const [expanded, setExpanded] = useState(null);

  const [review, setReview] = useState(null);
  const [note, setNote] = useState('');

  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  async function refresh() {
    try {
      const endpoint = isPatient
        ? '/patient/applications'
        : '/admin/applications';

      const result = await api(endpoint, { token });

      if (!Array.isArray(result)) {
        throw new Error('Invalid application response.');
      }

      setApplications(result);

    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    setLoading(true);
    setFilter(isPatient ? 'all' : 'pending');
    setApplications([]);
    setReview(null);

    refresh();

    const interval = setInterval(refresh, 15000);

    return () => clearInterval(interval);
  }, [token, isPatient]);

  const pending = applications.filter(
    a => REVIEWABLE.includes(a.status)
  );

  const approved = applications.filter(
    a => a.status === 'approved'
  );

  const informationRequired = applications.filter(
    a => a.status === 'information_required'
  );

  const visibleApplications = applications.filter(a => {
    const matchesStatus =
      filter === 'all' ||
      (filter === 'pending'
        ? REVIEWABLE.includes(a.status)
        : a.status === filter);

    const searchable = [
      a.application_id,
      a.patient_id,
      a.trial_id,
      a.trial_title
    ].filter(Boolean).join(' ').toLowerCase();

    return matchesStatus &&
      searchable.includes(search.trim().toLowerCase());
  });

  function startReview(application, decision) {
    setReview({ application, decision });
    setNote('');
    setError('');
    setSuccess('');
  }

  async function submitReview(e) {
    e.preventDefault();

    if (!review || busy || isPatient) return;

    const cleanNote = note.trim();

    if (
      ['rejected', 'information_required'].includes(
        review.decision
      ) && !cleanNote
    ) {
      setError('A review reason is required.');
      return;
    }

    if (!window.confirm(
      `Confirm decision: ${statusLabel(review.decision)}?`
    )) return;

    setBusy(true);
    setError('');
    setSuccess('');

    try {
      await api(
        `/admin/applications/${encodeURIComponent(
          review.application.application_id
        )}/review`,
        {
          token,
          method: 'POST',
          body: JSON.stringify({
            decision: review.decision,
            note: cleanNote || null
          })
        }
      );

      setSuccess('Application decision saved successfully.');
      setReview(null);
      setNote('');

      await refresh();

      if (onSaved) {
        await onSaved();
      }

    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mr-container">

      <div className="mr-banner">

        <div>
          <h2>
            {isPatient
              ? 'My applications'
              : 'Application review workspace'}
          </h2>

          <p>
            {isPatient
              ? 'Track your applications and reviewer decisions.'
              : 'Review applications within your authorized clinical trials.'}
          </p>
        </div>

        <div className="td-banner-actions">

          {isPatient && (
            <button onClick={onDiscover}>
              <Search size={18}/>
              Find a trial
            </button>
          )}

          <button onClick={refresh} disabled={busy}>
            <RefreshCw size={18}/>
            Refresh
          </button>

        </div>

      </div>

      <div className="mr-stats">

        <article>
          <ClipboardList size={25}/>
          <span>Total applications</span>
          <strong>{applications.length}</strong>
        </article>

        <article>
          <Clock size={25}/>
          <span>Awaiting decision</span>
          <strong>{pending.length}</strong>
        </article>

        <article>
          <CheckCircle size={25}/>
          <span>Approved</span>
          <strong>{approved.length}</strong>
        </article>

      </div>

      {informationRequired.length > 0 && (
        <div className="ta-attention">

          <AlertCircle size={22}/>

          <div>
            <strong>
              {informationRequired.length} application(s)
              require additional information
            </strong>

            <p>
              {isPatient
                ? 'Review the coordinator notes and care requests.'
                : 'Review outstanding patient information before making a decision.'}
            </p>
          </div>

          {isPatient && (
            <button onClick={onPatientRequests}>
              Open care requests
            </button>
          )}

        </div>
      )}

      {error && (
        <div className="mr-error" role="alert">
          {error}
        </div>
      )}

      {success && (
        <div className="mr-success" role="status">
          {success}
        </div>
      )}

      <div className="ta-toolbar">

        <div className="ta-search">
          <Search size={18}/>

          <input
            value={search}
            onChange={e => setSearch(e.target.value)}
            placeholder="Search application or trial ID"
            aria-label="Search applications"
          />
        </div>

        <select
          value={filter}
          onChange={e => setFilter(e.target.value)}
          aria-label="Filter applications"
        >
          <option value="all">All applications</option>
          <option value="pending">Awaiting decision</option>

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
        <p>Loading applications...</p>
      ) : visibleApplications.length === 0 ? (

        <div className="mr-empty">

          <FlaskConical size={42}/>

          <h3>No matching applications</h3>

          <p>
            {isPatient
              ? 'Your submitted applications will appear here.'
              : 'No applications match the selected filter.'}
          </p>

          {isPatient && (
            <button
              className="mr-save"
              onClick={onDiscover}
            >
              Explore clinical trials
              <ArrowRight size={16}/>
            </button>
          )}

        </div>

      ) : visibleApplications.map(application => {

        const isExpanded =
          expanded === application.application_id;

        const canReview =
          !isPatient &&
          REVIEWABLE.includes(application.status);

        return (
          <article
            className="ta-card"
            key={application.application_id}
          >

            <div className="ta-card-header">

              <div className="ta-trial-icon">
                <FlaskConical size={25}/>
              </div>

              <div className="ta-card-title">

                <small>{application.application_id}</small>

                <h3>
                  {application.trial_title ||
                    application.trial_id}
                </h3>

                <p>
                  Submitted: {formatDate(application.created_at)}
                </p>

                {!isPatient && (
                  <p>Patient: {application.patient_id}</p>
                )}

              </div>

              <span
                className={`ta-status ta-status-${application.status}`}
              >
                {statusLabel(application.status)}
              </span>

            </div>

            {application.synthetic_trial && (
              <div className="ta-synthetic">
                Synthetic trial — demonstration only
              </div>
            )}

            <ApplicationProgress
              application={application}
            />

            {application.review_note && (
              <div className="ta-review-note">
                <strong>Reviewer feedback</strong>
                <p>{application.review_note}</p>
              </div>
            )}

            {application.status === 'approved' && (
              <div className="ta-approved-note">
                <ShieldCheck size={20}/>
                Application approved. Consent and enrollment
                must be completed separately.
              </div>
            )}

            <div className="ta-card-actions">

              <button
                onClick={() => setExpanded(
                  isExpanded
                    ? null
                    : application.application_id
                )}
              >
                {isExpanded
                  ? 'Hide details'
                  : 'View details'}
              </button>

              {isPatient &&
                application.status === 'information_required' && (
                  <button onClick={onPatientRequests}>
                    <Bot size={17}/>
                    Care requests
                  </button>
                )}

              {canReview && (
                <>

                  <button
                    onClick={() =>
                      onAdminRequests(application)
                    }
                  >
                    <Bot size={17}/>
                    AI request assistant
                  </button>

                  <button
                    className="ta-approve"
                    disabled={busy}
                    onClick={() =>
                      startReview(application, 'approved')
                    }
                  >
                    <CheckCircle size={17}/>
                    Approve
                  </button>

                  <button
                    className="ta-information"
                    disabled={busy}
                    onClick={() =>
                      startReview(
                        application,
                        'information_required'
                      )
                    }
                  >
                    <AlertCircle size={17}/>
                    Request information
                  </button>

                  <button
                    className="ta-reject"
                    disabled={busy}
                    onClick={() =>
                      startReview(application, 'rejected')
                    }
                  >
                    <XCircle size={17}/>
                    Reject
                  </button>

                </>
              )}

            </div>

            {isExpanded && (
              <div className="ta-details">

                <div>
                  <small>Application ID</small>
                  <strong>{application.application_id}</strong>
                </div>

                <div>
                  <small>Trial ID</small>
                  <strong>{application.trial_id}</strong>
                </div>

                <div>
                  <small>Screening status</small>
                  <strong>
                    {statusLabel(
                      application.screening_status
                    )}
                  </strong>
                </div>

                <div>
                  <small>Recorded clinical decision</small>
                  <strong>
                    {statusLabel(
                      application.clinical_decision
                    )}
                  </strong>
                </div>

                <div>
                  <small>Last updated</small>
                  <strong>
                    {formatDate(application.updated_at)}
                  </strong>
                </div>

                <div>
                  <small>Reviewed at</small>
                  <strong>
                    {formatDate(application.reviewed_at)}
                  </strong>
                </div>

                <ScreeningReport application={application} />

              </div>
            )}

          </article>
        );
      })}

      {review && !isPatient && (
        <div className="ta-overlay">

          <form
            className="ta-review-modal"
            onSubmit={submitReview}
            role="dialog"
            aria-modal="true"
            aria-labelledby="ta-review-title"
          >

            <div className="ta-modal-header">

              <div>
                <h2 id="ta-review-title">
                  Confirm application review
                </h2>

                <p>
                  {review.application.application_id}
                </p>
              </div>

              <button
                type="button"
                disabled={busy}
                onClick={() => setReview(null)}
                aria-label="Close review"
              >
                <X size={22}/>
              </button>

            </div>

            <div className="ta-review-summary">

              <p>
                Patient: {review.application.patient_id}
              </p>

              <p>
                Trial: {review.application.trial_id}
              </p>

              <strong>
                Decision: {statusLabel(review.decision)}
              </strong>

            </div>

            {error && (
              <div className="mr-error" role="alert">
                {error}
              </div>
            )}

            <label>
              Review notes

              <textarea
                value={note}
                onChange={e => setNote(e.target.value)}
                placeholder="Explain your clinical review decision..."
                rows={5}
                maxLength={2000}
                required={
                  review.decision !== 'approved'
                }
                disabled={busy}
              />
            </label>

            <small>{note.length}/2000 characters</small>

            {review.decision === 'information_required' && (
              <div className="mr-notice">
                This records the review decision.
                Use the AI request assistant separately
                to send specific document or medical queries.
              </div>
            )}

            <div className="mr-notice">
              <ShieldCheck size={20}/>
              This decision must be made by an authorized
              human reviewer, not an AI agent.
            </div>

            <button
              type="submit"
              className="mr-save"
              disabled={busy}
            >
              <Save size={17}/>
              {busy ? 'Saving...' : 'Confirm decision'}
            </button>

          </form>

        </div>
      )}

    </div>
  );
}
