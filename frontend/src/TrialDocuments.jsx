
import React, { useEffect, useState } from 'react';

import {
  FileText, Upload, Download, Bot,
  Clock, ShieldCheck, RefreshCw, X
} from 'lucide-react';

import './medical-records.css';

const API_URL =
  import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';

const emptyForm = {
  trial_id: '',
  document_name: ''
};

const statusLabels = {
  requested: 'Requested',
  received: 'Received',
  under_review: 'Under review',
  verified: 'Verified',
  rejected: 'Rejected'
};

export default function TrialDocuments({
  token,
  api,
  user,
  isPatient,
  onPatientRequests,
  onAdminRequests
}) {

  const [documents, setDocuments] = useState([]);
  const [requests, setRequests] = useState([]);
  const [applications, setApplications] = useState([]);

  const [form, setForm] = useState({ ...emptyForm });
  const [file, setFile] = useState(null);
  const [showForm, setShowForm] = useState(false);

  const [filter, setFilter] = useState('all');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  async function refresh() {
    try {
      if (isPatient) {
        const [docs, reqs, apps] = await Promise.all([
          api('/patient/documents', { token }),
          api('/patient/requests', { token }),
          api('/patient/applications', { token })
        ]);

        setDocuments(docs || []);
        setRequests(reqs || []);
        setApplications(apps || []);

      } else {
        const [dashboard, reqs] = await Promise.all([
          api('/admin/dashboard', { token }),
          api('/admin/requests', { token })
        ]);

        setDocuments(dashboard.documents || []);
        setApplications(dashboard.applications || []);
        setRequests(reqs || []);
      }

    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();

    const interval = setInterval(refresh, 15000);

    return () => clearInterval(interval);
  }, [token, isPatient]);

  const activeApplications = applications.filter(
    a => ![
      'rejected',
      'withdrawn',
      'completed'
    ].includes(a.status)
  );

  const documentRequests = requests.filter(
    r => r.kind === 'document' &&
      r.status !== 'draft'
  );

  const pendingRequests = documentRequests.filter(
    r => r.status === 'awaiting_response'
  );

  const receivedDocuments = documents.filter(
    d => ['received', 'under_review'].includes(d.status)
  );

  const verifiedDocuments = documents.filter(
    d => d.status === 'verified'
  );

  const visibleDocuments = documents.filter(
    d => filter === 'all' || d.status === filter
  );

  function openUpload() {
    setForm({
      ...emptyForm,
      trial_id: activeApplications[0]?.trial_id || ''
    });

    setFile(null);
    setError('');
    setSuccess('');
    setShowForm(true);
  }

  function updateField(e) {
    const { name, value } = e.target;

    setForm(old => ({
      ...old,
      [name]: value
    }));
  }

  async function uploadDocument(e) {
    e.preventDefault();

    if (busy) return;

    setError('');
    setSuccess('');

    if (!form.trial_id) {
      setError('Select a clinical trial.');
      return;
    }

    if (form.document_name.trim().length < 2) {
      setError('Enter a valid document name.');
      return;
    }

    if (!file) {
      setError('Select a document to upload.');
      return;
    }

    if (![
      'application/pdf',
      'image/jpeg',
      'image/png'
    ].includes(file.type)) {
      setError('Only PDF, JPEG and PNG are accepted.');
      return;
    }

    if (file.size === 0 || file.size > 10 * 1024 * 1024) {
      setError('File must be nonempty and at most 10 MiB.');
      return;
    }

    setBusy(true);

    try {
      const params = new URLSearchParams({
        trial_id: form.trial_id,
        document_name: form.document_name.trim()
      });

      const body = new FormData();
      body.append('file', file);

      await api(`/patient/documents?${params}`, {
        token,
        method: 'POST',
        body
      });

      setSuccess(
        'Document submitted successfully. Awaiting review.'
      );

      setShowForm(false);
      setFile(null);
      setForm({ ...emptyForm });

      await refresh();

    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function downloadDocument(doc) {
    if (busy) return;

    setBusy(true);
    setError('');

    try {
      const response = await fetch(
        `${API_URL}/documents/${doc.document_id}/file`,
        {
          headers: {
            Authorization: `Bearer ${token}`
          }
        }
      );

      if (!response.ok) {
        throw new Error(
          'Document unavailable or access denied.'
        );
      }

      const blob = await response.blob();
      const url = URL.createObjectURL(blob);

      const link = document.createElement('a');

      link.href = url;
      link.download = doc.filename || 'document';

      document.body.appendChild(link);
      link.click();
      link.remove();

      setTimeout(() => {
        URL.revokeObjectURL(url);
      }, 1000);

    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function reviewDocument(doc, status) {
    if (busy || isPatient) return;

    if (!window.confirm(
      `Mark "${doc.document_name}" as ${statusLabels[status]}?`
    )) return;

    setBusy(true);
    setError('');
    setSuccess('');

    try {
      await api(
        `/admin/documents/${doc.document_id}`,
        {
          token,
          method: 'PATCH',
          body: JSON.stringify({
            status,
            verified_by:
              status === 'verified'
                ? user.user_id
                : null
          })
        }
      );

      setSuccess('Document review status updated.');

      await refresh();

    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function openRequestAssistant(request) {
    if (isPatient) {
      onPatientRequests();
      return;
    }

    const application = applications.find(
      a => a.application_id === request.application_id
    );

    if (!application) {
      setError('Associated application not found.');
      return;
    }

    onAdminRequests(application);
  }

  function formatSize(size) {
    if (!size) return '';

    return size >= 1024 * 1024
      ? `${(size / (1024 * 1024)).toFixed(2)} MB`
      : `${(size / 1024).toFixed(1)} KB`;
  }

  return (
    <div className="mr-container">

      <div className="mr-banner">

        <div>
          <h2>
            {isPatient
              ? 'Clinical trial documents'
              : 'Document management'}
          </h2>

          <p>
            {isPatient
              ? 'Manage requested documents and trial submissions.'
              : 'Track missing documents and review submissions.'}
          </p>
        </div>

        <div className="td-banner-actions">

          {isPatient ? (
            <>
              <button
                onClick={openUpload}
                disabled={busy || !activeApplications.length}
              >
                <Upload size={18} />
                Upload document
              </button>

              <button onClick={onPatientRequests}>
                <Bot size={18} />
                Care requests
              </button>
            </>
          ) : (
            <button onClick={refresh} disabled={busy}>
              <RefreshCw size={18} />
              Refresh
            </button>
          )}

        </div>
      </div>

      <div className="mr-stats">

        <article>
          <FileText size={25} />
          <span>Pending requests</span>
          <strong>{pendingRequests.length}</strong>
        </article>

        <article>
          <Clock size={25} />
          <span>Awaiting review</span>
          <strong>{receivedDocuments.length}</strong>
        </article>

        <article>
          <ShieldCheck size={25} />
          <span>Verified documents</span>
          <strong>{verifiedDocuments.length}</strong>
        </article>

      </div>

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

      {isPatient && !activeApplications.length && (
        <div className="mr-notice">
          <FileText size={22} />
          Apply for a clinical trial before submitting
          trial-related documents.
        </div>
      )}

      {isPatient && showForm && (
        <form
          className="mr-form"
          onSubmit={uploadDocument}
        >

          <div className="mr-form-header">

            <h3>Upload trial document</h3>

            <button
              type="button"
              disabled={busy}
              onClick={() => setShowForm(false)}
              aria-label="Close upload form"
            >
              <X size={20} />
            </button>

          </div>

          <div className="mr-form-grid">

            <label>
              Clinical trial

              <select
                name="trial_id"
                value={form.trial_id}
                onChange={updateField}
                required
              >
                <option value="">Select trial</option>

                {activeApplications.map(a => (
                  <option
                    key={a.application_id}
                    value={a.trial_id}
                  >
                    {a.trial_title || a.trial_id}
                  </option>
                ))}

              </select>
            </label>

            <label>
              Document name

              <input
                name="document_name"
                value={form.document_name}
                onChange={updateField}
                placeholder="Example: CBC report"
                minLength={2}
                maxLength={200}
                required
              />
            </label>

          </div>

          <label className="sr-upload-area">

            <Upload size={30} />

            <strong>
              {file ? file.name : 'Select document'}
            </strong>

            <span>PDF, JPEG or PNG — Maximum 10 MiB</span>

            <input
              type="file"
              accept=".pdf,.jpg,.jpeg,.png"
              onChange={e =>
                setFile(e.target.files?.[0] || null)
              }
              required
            />

          </label>

          <div className="mr-notice">
            Documents uploaded here are shared with
            authorized investigators for the selected trial.
            Use fictional information only.
          </div>

          <button
            className="mr-save"
            type="submit"
            disabled={busy}
          >
            <Upload size={17} />
            {busy ? 'Uploading...' : 'Submit document'}
          </button>

        </form>
      )}

      <div className="mr-toolbar">
        <h3>Document requests</h3>
      </div>

      {loading ? (
        <p>Loading document requests...</p>
      ) : documentRequests.length === 0 ? (
        <div className="mr-empty">
          <FileText size={35} />
          <h3>No document requests</h3>
          <p>Clinical trial document requests will appear here.</p>
        </div>
      ) : (
        documentRequests.map(request => (

          <article
            className="mr-record"
            key={request.request_id}
          >

            <div className="mr-icon">
              <FileText size={24} />
            </div>

            <div className="mr-record-info">

              <small>{request.request_id}</small>

              <h3>{request.title}</h3>

              <p>{request.description}</p>

              {!isPatient && (
                <p>
                  Patient: {request.patient_id}
                </p>
              )}

              <p>Trial: {request.trial_id}</p>

              <div className="mr-tags">
                <span>
                  {request.status.replaceAll('_', ' ')}
                </span>
              </div>

              <div className="apt-actions">

                <button
                  disabled={busy}
                  onClick={() =>
                    openRequestAssistant(request)
                  }
                >
                  <Bot size={16} />

                  {isPatient
                    ? 'Open care requests'
                    : 'Open AI assistant'}
                </button>

              </div>

            </div>

          </article>

        ))
      )}

      {!isPatient && (
        <div className="mr-form">

          <h3>Request a new document</h3>

          <p>
            Select an application to create and confirm
            a document request using the AI assistant.
          </p>

          <select
            aria-label="Select patient application"
            value=""
            onChange={e => {
              const application = activeApplications.find(
                a => a.application_id === e.target.value
              );

              if (application) {
                onAdminRequests(application);
              }
            }}
          >
            <option value="">
              Select patient application
            </option>

            {activeApplications.map(a => (
              <option
                key={a.application_id}
                value={a.application_id}
              >
                {a.patient_id} — {a.trial_id}
              </option>
            ))}

          </select>

        </div>
      )}

      <div className="mr-toolbar">

        <h3>Trial documents</h3>

        <select
          value={filter}
          onChange={e => setFilter(e.target.value)}
          aria-label="Filter documents"
        >
          <option value="all">All documents</option>

          {Object.entries(statusLabels).map(
            ([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            )
          )}

        </select>

      </div>

      {loading ? (
        <p>Loading documents...</p>
      ) : visibleDocuments.length === 0 ? (
        <div className="mr-empty">
          <FileText size={42} />
          <h3>No documents found</h3>
          <p>Trial document submissions will appear here.</p>
        </div>
      ) : (
        visibleDocuments.map(doc => (

          <article
            className="mr-record"
            key={doc.document_id}
          >

            <div className="mr-icon">
              <FileText size={24} />
            </div>

            <div className="mr-record-info">

              <small>{doc.document_id}</small>

              <h3>{doc.document_name}</h3>

              {!isPatient && (
                <p>Patient: {doc.patient_id}</p>
              )}

              <p>Trial: {doc.trial_id}</p>

              <p>
                {doc.filename || 'File not submitted'}
              </p>

              <div className="mr-tags">

                <span>
                  {statusLabels[doc.status] || doc.status}
                </span>

                {!!doc.size && (
                  <span>{formatSize(doc.size)}</span>
                )}

              </div>

              <div className="apt-actions">

                {doc.filename && doc.size > 0 && (
                  <button
                    disabled={busy}
                    onClick={() => downloadDocument(doc)}
                  >
                    <Download size={16} />
                    Download
                  </button>
                )}

                {!isPatient &&
                  doc.filename &&
                  doc.size > 0 &&
                  ['received', 'under_review'].includes(
                    doc.status
                  ) && (
                    <>

                      {doc.status === 'received' && (
                        <button
                          disabled={busy}
                          onClick={() =>
                            reviewDocument(doc, 'under_review')
                          }
                        >
                          Start review
                        </button>
                      )}

                      <button
                        disabled={busy}
                        onClick={() =>
                          reviewDocument(doc, 'verified')
                        }
                      >
                        <ShieldCheck size={16} />
                        Verify
                      </button>

                      <button
                        className="apt-danger"
                        disabled={busy}
                        onClick={() =>
                          reviewDocument(doc, 'rejected')
                        }
                      >
                        Reject
                      </button>

                    </>
                  )}

              </div>

            </div>

          </article>

        ))
      )}

      <div className="mr-notice">
        <ShieldCheck size={22} />
        Document verification requires an authorized
        human reviewer. Verification does not establish
        clinical trial eligibility or enrollment.
      </div>

    </div>
  );
}
