
import React, { useEffect, useState } from 'react';

import {
  FlaskConical,
  Search,
  Users,
  Activity,
  ClipboardList,
  CheckCircle,
  RefreshCw,
  ShieldCheck,
  MapPin,
  FileText,
  ChevronDown,
  ChevronUp,
  Bot,
  Info
} from 'lucide-react';

import './medical-records.css';
import './trial-applications.css';
import './trial-management.css';

function display(value) {
  if (value === null || value === undefined || value === '') {
    return 'Not available';
  }

  return String(value).replaceAll('_', ' ');
}

function formatDate(value) {
  if (!value) return 'Not available';

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? 'Not available'
    : date.toLocaleDateString('en-IN');
}

function isRecruiting(status) {
  const value = String(status || '')
    .trim()
    .toLowerCase()
    .replaceAll('_', ' ');

  return [
    'recruiting',
    'open',
    'open to recruitment',
    'open for recruitment'
  ].includes(value);
}

const REVIEWABLE = [
  'application_submitted',
  'pending_crc_review',
  'information_required'
];

export default function TrialManagement({
  token,
  api,
  onAdminRequests
}) {
  const [trials, setTrials] = useState([]);
  const [selected, setSelected] = useState(null);
  const [details, setDetails] = useState(null);

  const [search, setSearch] = useState('');
  const [filter, setFilter] = useState('all');
  const [tab, setTab] = useState('overview');

  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);

  const [error, setError] = useState('');
  const [detailError, setDetailError] = useState('');

  useEffect(() => {
    let active = true;

    async function loadTrials() {
      try {
        const result = await api(
          '/admin/trials',
          { token }
        );

        if (!Array.isArray(result)) {
          throw new Error('Invalid trial list response.');
        }

        if (active) {
          setTrials(result);
          setError('');
        }

      } catch (err) {
        if (active) {
          setTrials([]);
          setError(err.message);
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    setTrials([]);
    setSelected(null);
    setDetails(null);
    setLoading(true);

    loadTrials();

    const interval = setInterval(
      loadTrials,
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
    setDetailError('');

    if (!selected) {
      setDetailLoading(false);
      return;
    }

    async function loadDetails() {
      try {
        const result = await api(
          `/admin/trials/${encodeURIComponent(selected)}`,
          { token }
        );

        if (active) {
          setDetails(result);
          setDetailError('');
        }

      } catch (err) {
        if (active) {
          setDetails(null);
          setDetailError(err.message);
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
        '/admin/trials',
        { token }
      );

      if (!Array.isArray(result)) {
        throw new Error('Invalid trial list response.');
      }

      setTrials(result);
      setError('');

    } catch (err) {
      setTrials([]);
      setError(err.message);
    }
  }

  function openTrial(trialId) {
    setDetails(null);
    setDetailError('');
    setTab('overview');

    setSelected(
      selected === trialId
        ? null
        : trialId
    );
  }

  const totalApplications = trials.reduce(
    (sum, trial) =>
      sum + (trial.application_counts?.total || 0),
    0
  );

  const approvedApplications = trials.reduce(
    (sum, trial) =>
      sum + (trial.application_counts?.approved || 0),
    0
  );

  const recruitingTrials = trials.filter(
    trial => isRecruiting(
      trial.recruitment_status_india
    )
  );

  const visibleTrials = trials.filter(trial => {
    const text = [
      trial.trial_id,
      trial.public_title,
      trial.disease,
      trial.phase,
      ...(trial.cities || [])
    ].filter(Boolean).join(' ').toLowerCase();

    const matchesSearch = text.includes(
      search.trim().toLowerCase()
    );

    const matchesFilter =
      filter === 'all' ||

      (filter === 'recruiting' &&
        isRecruiting(trial.recruitment_status_india)) ||

      (filter === 'pending' &&
        trial.application_counts?.pending > 0) ||

      (filter === 'approved' &&
        trial.application_counts?.approved > 0);

    return matchesSearch && matchesFilter;
  });

  const tabs = [
    { key: 'overview', label: 'Trial details', Icon: Info },
    { key: 'eligibility', label: 'Eligibility', Icon: ClipboardList },
    { key: 'sites', label: 'Trial sites', Icon: MapPin },
    { key: 'patients', label: 'Patients', Icon: Users }
  ];

  function detailField(label, value) {
    return (
      <div className="tm-detail-field">
        <small>{label}</small>
        <strong>{display(value)}</strong>
      </div>
    );
  }

  function renderDetails() {
    if (detailLoading) {
      return <p>Loading trial details...</p>;
    }

    if (detailError) {
      return (
        <div className="mr-error">
          {detailError}
        </div>
      );
    }

    if (!details || details.trial_id !== selected) {
      return <p>Trial details unavailable.</p>;
    }

    const eligibility = details.eligibility || {};

    return (
      <div className="tm-details">

        <div className="tm-tabs">

          {tabs.map(({ key, label, Icon }) => (
            <button
              key={key}
              className={tab === key ? 'active' : ''}
              onClick={() => setTab(key)}
            >
              <Icon size={17}/>
              {label}
            </button>
          ))}

        </div>

        {tab === 'overview' ? (

          <>
            <div className="tm-detail-grid">

              {detailField(
                'Scientific title',
                details.scientific_title
              )}

              {detailField(
                'Disease',
                details.disease
              )}

              {detailField(
                'Phase',
                details.phase
              )}

              {detailField(
                'Study type',
                details.study_type
              )}

              {detailField(
                'Trial type',
                details.trial_type
              )}

              {detailField(
                'Primary sponsor',
                details.primary_sponsor
              )}

              {detailField(
                'Study design',
                details.study_design
              )}

              {detailField(
                'Recruitment in India',
                details.recruitment_status_india
              )}

              {detailField(
                'Global recruitment',
                details.recruitment_status_global
              )}

              {detailField(
                'Target sample size — India',
                details.target_sample_size_india
              )}

              {detailField(
                'Target sample size — Total',
                details.target_sample_size_total
              )}

              {detailField(
                'Estimated duration',
                details.estimated_duration
              )}

              {detailField(
                'Registration date',
                formatDate(details.trial_registration_date)
              )}

              {detailField(
                'Data quality',
                details.data_quality_status
              )}

              {detailField(
                'Source',
                details.source_name
              )}

              {detailField(
                'Last verified',
                formatDate(details.last_verified)
              )}

            </div>

            <div className="tm-text-panel">
              <h4>Study summary</h4>
              <p>{display(details.brief_summary)}</p>
            </div>

            <div className="tm-text-panel">
              <h4>Intervention details</h4>
              <p>{display(details.intervention_name)}</p>
              <p>{display(details.intervention_details)}</p>
            </div>

            <div className="tm-text-panel">
              <h4>Primary outcome</h4>
              <p>{display(details.primary_outcome)}</p>
            </div>

            <div className="tm-text-panel">
              <h4>Secondary outcomes</h4>
              <p>{display(details.secondary_outcomes)}</p>
            </div>

          </>

        ) : tab === 'eligibility' ? (

          <>

            <div className="tm-detail-grid">

              {detailField(
                'Gender',
                eligibility.gender
              )}

              {detailField(
                'Minimum age — source value',
                eligibility.age_min
              )}

              {detailField(
                'Maximum age — source value',
                eligibility.age_max
              )}

              {detailField(
                'Age unit verification',
                eligibility.age_unit_status
              )}

              {detailField(
                'Minimum age in months',
                eligibility.age_min_months
              )}

              {detailField(
                'Maximum age in months',
                eligibility.age_max_months
              )}

            </div>

            <div className="tm-criteria tm-inclusion">

              <h4>
                <CheckCircle size={18}/>
                Inclusion criteria
              </h4>

              <p>
                {display(eligibility.inclusion_criteria)}
              </p>

            </div>

            <div className="tm-criteria tm-exclusion">

              <h4>
                <FileText size={18}/>
                Exclusion criteria
              </h4>

              <p>
                {display(eligibility.exclusion_criteria)}
              </p>

            </div>

            <div className="mr-notice">
              <ShieldCheck size={18}/>
              Eligibility criteria are displayed from
              the existing trial repository. Final
              eligibility decisions require an
              authorized human reviewer.
            </div>

          </>

        ) : tab === 'sites' ? (

          <>

            {(details.sites || []).length === 0 ? (

              <div className="mr-empty">
                <MapPin size={30}/>
                <p>No validated trial sites available.</p>
              </div>

            ) : details.sites.map(site => (

              <article
                className="tm-record"
                key={site.site_id}
              >

                <div className="tm-record-icon">
                  <MapPin size={22}/>
                </div>

                <div className="tm-record-main">

                  <strong>{display(site.site_name)}</strong>

                  <small>{site.site_id}</small>

                  <p>
                    {[
                      site.city,
                      site.state,
                      site.country
                    ].filter(Boolean).join(', ')}
                  </p>

                  <small>
                    {display(site.site_address)}
                  </small>

                </div>

                <span className="tm-status">
                  {display(site.recruitment_status)}
                </span>

              </article>

            ))}

          </>

        ) : (

          <>

            {(details.patients || []).length === 0 ? (

              <div className="mr-empty">
                <Users size={30}/>
                <p>No applications submitted for this trial.</p>
              </div>

            ) : details.patients.map(patient => (

              <article
                className="tm-record"
                key={patient.application_id}
              >

                <div className="tm-record-icon">
                  <Users size={22}/>
                </div>

                <div className="tm-record-main">

                  <strong>
                    {patient.full_name || 'Patient'}
                  </strong>

                  <small>{patient.patient_id}</small>

                  <small>{patient.application_id}</small>

                  <p>
                    Age: {patient.age ?? 'Not provided'}
                    {' · '}
                    {display(patient.gender)}
                  </p>

                  <small>
                    Screening: {display(patient.screening_status)}
                  </small>

                  <small>
                    Clinical decision: {display(patient.clinical_decision)}
                  </small>

                  <small>
                    Applied: {formatDate(patient.created_at)}
                  </small>

                </div>

                <div className="tm-record-actions">

                  <span className="tm-status">
                    {display(patient.status)}
                  </span>

                  {REVIEWABLE.includes(patient.status) && (
                    <button
                      className="tm-action-button"
                      onClick={() =>
                        onAdminRequests(patient)
                      }
                    >
                      <Bot size={17}/>
                      AI request assistant
                    </button>
                  )}

                </div>

              </article>

            ))}

          </>

        )}

        <div className="mr-notice">
          <ShieldCheck size={18}/>
          {details.disclaimer}
        </div>

      </div>
    );
  }

  return (
    <div className="mr-container">

      <div className="mr-banner">

        <div>
          <h2>Trial management</h2>
          <p>
            Monitor authorized clinical trials,
            recruitment information and applications.
          </p>
        </div>

        <div className="td-banner-actions">
          <button onClick={refresh}>
            <RefreshCw size={18}/>
            Refresh
          </button>
        </div>

      </div>

      <div className="mr-stats tm-stats">

        <article>
          <FlaskConical size={25}/>
          <span>Authorized trials</span>
          <strong>{trials.length}</strong>
        </article>

        <article>
          <Activity size={25}/>
          <span>Recruiting trials</span>
          <strong>{recruitingTrials.length}</strong>
        </article>

        <article>
          <ClipboardList size={25}/>
          <span>Total applications</span>
          <strong>{totalApplications}</strong>
        </article>

        <article>
          <CheckCircle size={25}/>
          <span>Approved applications</span>
          <strong>{approvedApplications}</strong>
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
            placeholder="Search trial ID, title, disease or city"
            aria-label="Search trials"
          />

        </div>

        <select
          value={filter}
          onChange={e => setFilter(e.target.value)}
          aria-label="Filter trials"
        >
          <option value="all">All authorized trials</option>
          <option value="recruiting">Recruiting trials</option>
          <option value="pending">Pending applications</option>
          <option value="approved">Approved applications</option>
        </select>

      </div>

      {loading ? (

        <p>Loading authorized trials...</p>

      ) : visibleTrials.length === 0 ? (

        <div className="mr-empty">

          <FlaskConical size={42}/>

          <h3>No matching trials</h3>

          <p>
            Only trials assigned to your administrator
            account are displayed.
          </p>

        </div>

      ) : visibleTrials.map(trial => {

        const counts = trial.application_counts || {};

        const total = counts.total || 0;
        const approved = counts.approved || 0;

        const approvalRate = total
          ? Math.round((approved / total) * 100)
          : 0;

        return (
          <article
            className="tm-card"
            key={trial.trial_id}
          >

            <div className="tm-card-header">

              <div className="tm-trial-icon">
                <FlaskConical size={27}/>
              </div>

              <div className="tm-trial-info">

                <h3>{trial.public_title}</h3>

                <small>{trial.trial_id}</small>

                <p>
                  {display(trial.disease)}
                  {' · '}
                  {display(trial.phase)}
                </p>

              </div>

              <span className={
                isRecruiting(trial.recruitment_status_india)
                  ? 'tm-status tm-recruiting'
                  : 'tm-status'
              }>
                {display(trial.recruitment_status_india)}
              </span>

            </div>

            <div className="tm-meta">

              <span>
                <MapPin size={15}/>
                {trial.site_count || 0} sites
              </span>

              <span>
                {display(trial.primary_sponsor)}
              </span>

              {trial.synthetic && (
                <span className="tm-synthetic">
                  Synthetic trial
                </span>
              )}

            </div>

            <div className="tm-count-grid">

              <div>
                <small>Applications</small>
                <strong>{total}</strong>
              </div>

              <div>
                <small>Pending</small>
                <strong>{counts.pending || 0}</strong>
              </div>

              <div>
                <small>Approved</small>
                <strong>{approved}</strong>
              </div>

              <div>
                <small>Rejected</small>
                <strong>{counts.rejected || 0}</strong>
              </div>

            </div>

            <div className="tm-progress">

              <div className="tm-progress-label">

                <span>Application approval rate</span>

                <strong>
                  {total ? `${approvalRate}%` : 'N/A'}
                </strong>

              </div>

              <div className="tm-progress-track">

                <div
                  className="tm-progress-fill"
                  style={{ width: `${approvalRate}%` }}
                />

              </div>

              <small>
                Application approval is not clinical
                trial enrollment.
              </small>

            </div>

            <div className="tm-card-footer">

              <span>
                {trial.cities?.join(', ') || 'No city data'}
              </span>

              <button
                className="tm-action-button"
                onClick={() => openTrial(trial.trial_id)}
              >
                {selected === trial.trial_id ? (
                  <>
                    Hide details
                    <ChevronUp size={17}/>
                  </>
                ) : (
                  <>
                    View trial details
                    <ChevronDown size={17}/>
                  </>
                )}
              </button>

            </div>

            {selected === trial.trial_id &&
              renderDetails()}

          </article>
        );
      })}

      <div className="mr-notice">
        <ShieldCheck size={18}/>
        Authorized trial access only. Recruitment
        information comes from the bundled dataset,
        not a live clinical trial registry.
      </div>

    </div>
  );
}
