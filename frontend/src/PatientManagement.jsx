
import React, { useEffect, useState } from 'react';

import {
  Users, User, Search, Clock, CheckCircle,
  FileText, CalendarDays, Bot, RefreshCw,
  ShieldCheck, ClipboardList, ChevronDown,
  ChevronUp, MessageCircle
} from 'lucide-react';

import './medical-records.css';
import './trial-applications.css';
import './patient-management.css';

function formatStatus(value) {
  return String(value || 'Not available')
    .replaceAll('_', ' ');
}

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

const REVIEWABLE = [
  'application_submitted',
  'pending_crc_review',
  'information_required'
];

export default function PatientManagement({
  token,
  api,
  onAdminRequests
}) {
  const [patients, setPatients] = useState([]);
  const [selected, setSelected] = useState(null);
  const [details, setDetails] = useState(null);

  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState('all');
  const [tab, setTab] = useState('applications');

  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;

    async function loadPatients() {
      try {
        const result = await api(
          '/admin/patients',
          { token }
        );

        if (!Array.isArray(result)) {
          throw new Error('Invalid patient list response.');
        }

        if (active) {
          setPatients(result);
          setError('');
        }

      } catch (err) {
        if (active) setError(err.message);
      } finally {
        if (active) setLoading(false);
      }
    }

    setPatients([]);
    setSelected(null);
    setDetails(null);
    setLoading(true);

    loadPatients();

    const interval = setInterval(
      loadPatients,
      15000
    );

    return () => {
      active = false;
      clearInterval(interval);
    };

  }, [token]);

  useEffect(() => {
    let active = true;

    setDetails(null);

    if (!selected) {
      setDetailLoading(false);
      return;
    }

    async function loadDetails() {
      try {
        const result = await api(
          `/admin/patients/${encodeURIComponent(selected)}`,
          { token }
        );

        if (active) {
          setDetails(result);
          setError('');
        }

      } catch (err) {
        if (active) {
          setDetails(null);
          setError(err.message);
        }
      } finally {
        if (active) setDetailLoading(false);
      }
    }

    setDetailLoading(true);

    loadDetails();

    const interval = setInterval(
      loadDetails,
      15000
    );

    return () => {
      active = false;
      clearInterval(interval);
    };

  }, [selected, token]);

  async function refresh() {
    try {
      const result = await api(
        '/admin/patients',
        { token }
      );

      if (!Array.isArray(result)) {
        throw new Error('Invalid patient list response.');
      }

      setPatients(result);
      setError('');

    } catch (err) {
      setError(err.message);
    }
  }

  function openPatient(patientId) {
    setDetails(null);
    setTab('applications');

    setSelected(
      selected === patientId
        ? null
        : patientId
    );
  }

  const pendingPatients = patients.filter(
    patient => patient.pending_count > 0
  );

  const approvedPatients = patients.filter(
    patient => patient.approved_count > 0
  );

  const visiblePatients = patients.filter(patient => {
    const text = [
      patient.full_name,
      patient.patient_id,
      ...(patient.trial_ids || [])
    ].filter(Boolean).join(' ').toLowerCase();

    const matchesSearch = text.includes(
      search.trim().toLowerCase()
    );

    const matchesFilter =
      filter === 'all' ||
      (filter === 'pending' &&
        patient.pending_count > 0) ||
      (filter === 'approved' &&
        patient.approved_count > 0);

    return matchesSearch && matchesFilter;
  });

  const tabs = [
    {
      key: 'applications',
      label: 'Applications',
      Icon: ClipboardList
    },
    {
      key: 'documents',
      label: 'Documents',
      Icon: FileText
    },
    {
      key: 'appointments',
      label: 'Appointments',
      Icon: CalendarDays
    },
    {
      key: 'requests',
      label: 'Care requests',
      Icon: MessageCircle
    },
    {
      key: 'tasks',
      label: 'Follow-up tasks',
      Icon: Clock
    }
  ];

  function renderDetails() {
    if (detailLoading) {
      return <p>Loading patient details...</p>;
    }

    if (!details) {
      return <p>Patient details unavailable.</p>;
    }

    const records = details[tab] || [];

    return (
      <div className="pm-details">

        <div className="pm-profile-grid">

          <div>
            <small>Patient name</small>
            <strong>
              {details.patient?.full_name || 'Not available'}
            </strong>
          </div>

          <div>
            <small>Patient ID</small>
            <strong>{details.patient?.patient_id}</strong>
          </div>

          <div>
            <small>Age</small>
            <strong>
              {details.patient?.age ?? 'Not provided'}
            </strong>
          </div>

          <div>
            <small>Gender</small>
            <strong>
              {details.patient?.gender || 'Not provided'}
            </strong>
          </div>

        </div>

        <div className="pm-tabs">

          {tabs.map(({ key, label, Icon }) => (
            <button
              key={key}
              className={tab === key ? 'active' : ''}
              onClick={() => setTab(key)}
            >
              <Icon size={16}/>
              {label}
              <span>{details[key]?.length || 0}</span>
            </button>
          ))}

        </div>

        {records.length === 0 ? (

          <div className="mr-empty">
            <ClipboardList size={30}/>
            <p>No records in this section.</p>
          </div>

        ) : records.map((record, index) => (

          <article
            className="pm-record"
            key={
              record.application_id && tab === 'applications'
                ? record.application_id
                : record.document_id ||
                  record.appointment_id ||
                  record.request_id ||
                  record.task_id ||
                  index
            }
          >

            {tab === 'applications' ? (

              <>
                <div className="pm-record-main">

                  <strong>
                    {record.trial_title || record.trial_id}
                  </strong>

                  <small>{record.application_id}</small>

                  <small>
                    Submitted: {formatDate(record.created_at)}
                  </small>

                  <small>
                    Screening: {formatStatus(
                      record.screening_status
                    )}
                  </small>

                  {record.review_note && (
                    <p>{record.review_note}</p>
                  )}

                </div>

                <div className="pm-record-actions">

                  <span className="pm-status">
                    {formatStatus(record.status)}
                  </span>

                  {REVIEWABLE.includes(record.status) && (
                    <button
                      className="pm-ai-button"
                      onClick={() =>
                        onAdminRequests(record)
                      }
                    >
                      <Bot size={17}/>
                      AI request assistant
                    </button>
                  )}

                </div>
              </>

            ) : tab === 'documents' ? (

              <>
                <div className="pm-record-main">

                  <strong>{record.document_name}</strong>

                  <small>{record.trial_id}</small>

                  <small>
                    {record.filename || 'Awaiting upload'}
                  </small>

                </div>

                <span className="pm-status">
                  {formatStatus(record.status)}
                </span>
              </>

            ) : tab === 'appointments' ? (

              <>
                <div className="pm-record-main">

                  <strong>
                    {formatStatus(record.appointment_type)}
                  </strong>

                  <small>{record.trial_id}</small>

                  <small>
                    {record.scheduled_at
                      ? `Scheduled: ${formatDate(record.scheduled_at)}`
                      : `Preferred: ${formatDate(record.preferred_at)}`}
                  </small>

                  {record.location && (
                    <small>{record.location}</small>
                  )}

                </div>

                <span className="pm-status">
                  {formatStatus(record.status)}
                </span>
              </>

            ) : tab === 'requests' ? (

              <>
                <div className="pm-record-main">

                  <strong>{record.title}</strong>

                  <small>{record.trial_id}</small>

                  <small>{formatStatus(record.kind)}</small>

                  <p>{record.description}</p>

                  {record.response && (
                    <p>Patient response: {record.response}</p>
                  )}

                </div>

                <span className="pm-status">
                  {formatStatus(record.status)}
                </span>
              </>

            ) : (

              <>
                <div className="pm-record-main">

                  <strong>
                    {record.title ||
                      record.description ||
                      record.task_id ||
                      'Coordination task'}
                  </strong>

                  <small>{record.trial_id}</small>

                  {record.due_at && (
                    <small>
                      Due: {formatDate(record.due_at)}
                    </small>
                  )}

                </div>

                <span className="pm-status">
                  {formatStatus(record.status)}
                </span>
              </>

            )}

          </article>

        ))}

        <div className="mr-notice">
          <ShieldCheck size={18}/>
          Only records within your authorized trial scope
          are displayed. Private patient records are not
          automatically shared.
        </div>

      </div>
    );
  }

  return (
    <div className="mr-container">

      <div className="mr-banner">

        <div>
          <h2>Patient management</h2>

          <p>
            Manage patients and clinical trial records
            within your authorized workspace.
          </p>
        </div>

        <div className="td-banner-actions">

          <button onClick={refresh}>
            <RefreshCw size={18}/>
            Refresh
          </button>

        </div>

      </div>

      <div className="mr-stats">

        <article>
          <Users size={25}/>
          <span>Total patients</span>
          <strong>{patients.length}</strong>
        </article>

        <article>
          <Clock size={25}/>
          <span>Awaiting decision</span>
          <strong>{pendingPatients.length}</strong>
        </article>

        <article>
          <CheckCircle size={25}/>
          <span>Approved patients</span>
          <strong>{approvedPatients.length}</strong>
        </article>

      </div>

      {error && (
        <div className="mr-error" role="alert">
          {error}
        </div>
      )}

      <div className="ta-toolbar">

        <div className="ta-search">

          <Search size={18}/>

          <input
            value={search}
            onChange={e => setSearch(e.target.value)}
            placeholder="Search patient name, ID or trial"
            aria-label="Search patients"
          />

        </div>

        <select
          value={filter}
          onChange={e => setFilter(e.target.value)}
          aria-label="Filter patients"
        >
          <option value="all">All patients</option>
          <option value="pending">Awaiting decision</option>
          <option value="approved">Approved patients</option>
        </select>

      </div>

      {loading ? (

        <p>Loading patients...</p>

      ) : visiblePatients.length === 0 ? (

        <div className="mr-empty">

          <Users size={42}/>

          <h3>No matching patients</h3>

          <p>
            Patients will appear when applications are
            submitted to your authorized trials.
          </p>

        </div>

      ) : visiblePatients.map(patient => (

        <article
          className="pm-card"
          key={patient.patient_id}
        >

          <div className="pm-card-header">

            <div className="pm-avatar">
              <User size={27}/>
            </div>

            <div className="pm-patient-info">

              <h3>
                {patient.full_name || 'Patient'}
              </h3>

              <small>{patient.patient_id}</small>

              <p>
                Age: {patient.age ?? 'Not provided'}
                {' · '}
                {patient.gender || 'Gender not provided'}
              </p>

            </div>

            <button
              className="pm-profile-button"
              onClick={() =>
                openPatient(patient.patient_id)
              }
            >
              {selected === patient.patient_id ? (
                <>
                  Hide profile
                  <ChevronUp size={17}/>
                </>
              ) : (
                <>
                  View profile
                  <ChevronDown size={17}/>
                </>
              )}
            </button>

          </div>

          <div className="pm-counts">

            <span>
              {patient.application_count || 0} applications
            </span>

            <span className="pm-pending">
              {patient.pending_count || 0} pending
            </span>

            <span className="pm-approved">
              {patient.approved_count || 0} approved
            </span>

          </div>

          <div className="pm-trials">

            {(patient.trial_ids || []).map(trialId => (
              <span key={trialId}>{trialId}</span>
            ))}

          </div>

          {selected === patient.patient_id &&
            renderDetails()}

        </article>

      ))}

      <div className="mr-notice">
        <ShieldCheck size={18}/>
        Authorized trial access only. Use fictional
        patient information for this prototype.
      </div>

    </div>
  );
}
