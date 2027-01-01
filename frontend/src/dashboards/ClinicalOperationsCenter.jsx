import React, {
  useEffect,
  useMemo,
  useState,
  useCallback,
  useRef
} from 'react';

import {
  Activity,
  BarChart3,
  ClipboardList,
  Clock,
  FileCheck,
  CalendarDays,
  Users,
  ListTodo,
  RefreshCw,
  Filter,
  ArrowRight,
  ShieldCheck,
  AlertCircle,
  CheckCircle2,
  MessageSquare,
  Building2
} from 'lucide-react';

import {
  ALL_TRIALS,
  buildTrialOptions,
  calculateClinicalAnalytics,
  formatStatus,
  formatDateTime
} from '../utils/clinicalAnalytics';

import {
  StatCard,
  StatusBadge,
  EmptyState,
  SectionHeader
} from '../components/common/DashboardUI';

import '../styles/clinical-operations.css';

const ENDPOINTS = {
  dashboard: '/admin/dashboard',
  tasks: '/admin/follow-up-tasks',
  appointments: '/admin/appointments',
  approvedPatients: '/admin/approved-patients',
  requests: '/admin/requests',
  trials: '/admin/trials'
};

const SOURCE_LABELS = {
  dashboard: 'Dashboard records',
  tasks: 'Follow-up tasks',
  appointments: 'Appointments',
  approvedPatients: 'Participation records',
  requests: 'Research requests',
  trials: 'Authorized trials'
};

const QUEUE_ICONS = {
  'overdue-tasks': Clock,
  'application-review': ClipboardList,
  'patient-responses': MessageSquare,
  'document-verification': FileCheck,
  'appointment-requests': CalendarDays,
  'information-required': AlertCircle,
  'consent-pending': Users,
  'awaiting-response': MessageSquare
};

function validateResponse(key, result) {
  if (key === 'dashboard') {
    if (
      !result ||
      !Array.isArray(result.applications) ||
      !Array.isArray(result.documents)
    ) {
      throw new Error('Invalid dashboard response.');
    }
  } else if (!Array.isArray(result)) {
    throw new Error('Invalid list response.');
  }

  return result;
}

function displayCount(value) {
  return value === null || value === undefined
    ? 'Unavailable'
    : value;
}

function PriorityBadge({ priority }) {
  return (
    <span
      className={`ctos-ops-priority ctos-ops-priority-${priority}`}
    >
      {formatStatus(priority)}
    </span>
  );
}

function MetricRow({ label, value }) {
  return (
    <div className="ctos-ops-metric-row">
      <span>{label}</span>
      <strong>{displayCount(value)}</strong>
    </div>
  );
}

export default function ClinicalOperationsCenter({
  user,
  token,
  api,
  onNavigate
}) {
  const [sources, setSources] = useState({});
  const [failures, setFailures] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [lastUpdated, setLastUpdated] = useState(null);

  const [trialId, setTrialId] = useState(ALL_TRIALS);
  const [queueFilter, setQueueFilter] = useState('outstanding');
  const [priorityFilter, setPriorityFilter] = useState('all');

  const requestRef = useRef(null);
  const mountedRef = useRef(false);

  const authorized =
    user?.role === 'admin' &&
    user?.authorization_status === 'authorized';

  const loadData = useCallback(async () => {
    if (!authorized || !token || requestRef.current) {
      return;
    }

    const controller = new AbortController();

    requestRef.current = controller;
    setRefreshing(true);

    try {
      const entries = Object.entries(ENDPOINTS);

      const results = await Promise.allSettled(
        entries.map(async ([key, path]) => {
          const result = await api(path, {
            token,
            signal: controller.signal
          });

          return validateResponse(key, result);
        })
      );

      if (
        !mountedRef.current ||
        controller.signal.aborted
      ) {
        return;
      }

      const nextSources = {};
      const nextFailures = [];

      results.forEach((result, index) => {
        const key = entries[index][0];

        if (result.status === 'fulfilled') {
          nextSources[key] = result.value;
        } else {
          nextSources[key] = null;
          nextFailures.push(key);
        }
      });

      setSources(nextSources);
      setFailures(nextFailures);

      if (nextFailures.length < entries.length) {
        setLastUpdated(new Date());
      } else {
        setLastUpdated(null);
      }
    } finally {
      if (requestRef.current === controller) {
        requestRef.current = null;

        if (mountedRef.current) {
          setLoading(false);
          setRefreshing(false);
        }
      }
    }
  }, [authorized, token, api]);

  useEffect(() => {
    mountedRef.current = true;

    setSources({});
    setFailures([]);
    setLastUpdated(null);
    setLoading(true);
    setTrialId(ALL_TRIALS);

    loadData();

    const interval = setInterval(loadData, 15000);

    return () => {
      mountedRef.current = false;
      clearInterval(interval);

      requestRef.current?.abort();
      requestRef.current = null;
    };
  }, [loadData]);

  const trialOptions = useMemo(
    () => buildTrialOptions(sources.trials),
    [sources.trials]
  );

  useEffect(() => {
    if (
      Array.isArray(sources.trials) &&
      !trialOptions.some(option => option.value === trialId)
    ) {
      setTrialId(ALL_TRIALS);
    }
  }, [sources.trials, trialOptions, trialId]);

  const analytics = useMemo(
    () => calculateClinicalAnalytics(
      sources,
      trialId,
      new Date()
    ),
    [sources, trialId]
  );

  const visibleQueue = analytics.workQueue.filter(item => {
    if (
      priorityFilter !== 'all' &&
      item.priority !== priorityFilter
    ) {
      return false;
    }

    if (
      queueFilter === 'outstanding' &&
      item.count === 0
    ) {
      return false;
    }

    return true;
  });

  const statistics = [
    {
      title: 'Pending reviews',
      value: analytics.applications.pendingReview,
      icon: ClipboardList,
      description: 'Applications awaiting human review',
      page: 'New applications'
    },
    {
      title: 'Overdue tasks',
      value: analytics.tasks.overdue,
      icon: Clock,
      description: 'Active tasks past their due date',
      page: 'Follow-up tasks'
    },
    {
      title: 'Documents to verify',
      value: analytics.documents.awaitingVerification,
      icon: FileCheck,
      description: 'Received documents requiring review',
      page: 'Missing documents'
    },
    {
      title: 'Appointment requests',
      value: analytics.appointments.requested,
      icon: CalendarDays,
      description: 'Requests awaiting scheduling',
      page: 'Appointments'
    },
    {
      title: 'Active follow-up',
      value: analytics.participation.activeFollowUp,
      icon: Activity,
      description: 'Applications in active follow-up',
      page: 'Approved patients'
    },
    {
      title: 'Patient responses',
      value: analytics.requests.responseReceived,
      icon: MessageSquare,
      description: 'Responses to your research requests',
      page: 'New applications'
    }
  ];

  if (!authorized) {
    return (
      <div className="ctos-ops-warning" role="alert">
        <ShieldCheck size={22} />
        <div>
          <strong>Authorized access required</strong>
          <p>
            This workspace is available only to
            authorized research administrators.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="ctos-ops-center">

      {/* Header */}

      <section className="ctos-ops-hero">
        <div>
          <span className="ctos-ops-eyebrow">
            <BarChart3 size={17} />
            RESEARCH INTELLIGENCE
          </span>

          <h1>Clinical Operations Centre</h1>

          <p>
            Monitor research activities, operational
            priorities and clinical participation
            within your authorized trials.
          </p>

          <div className="ctos-ops-hero-label">
            <ShieldCheck size={16} />
            Trial-scoped operational analytics
          </div>
        </div>

        <div className="ctos-ops-org">
          <Building2 size={36} />
          <small>RESEARCH ORGANIZATION</small>
          <strong>
            {user.organization || 'Research workspace'}
          </strong>
        </div>
      </section>

      {/* Filters and refresh */}

      <section className="ctos-ops-toolbar">
        <div className="ctos-ops-filter">
          <label htmlFor="ctos-ops-trial">
            <Filter size={16} />
            Clinical trial
          </label>

          <select
            id="ctos-ops-trial"
            value={trialId}
            disabled={!Array.isArray(sources.trials)}
            onChange={event =>
              setTrialId(event.target.value)
            }
          >
            {trialOptions.map(option => (
              <option
                key={option.value}
                value={option.value}
              >
                {option.label}
              </option>
            ))}
          </select>
        </div>

        <div className="ctos-ops-refresh">
          <div>
            <small>
              {refreshing
                ? 'Refreshing records...'
                : 'Auto-refresh every 15 seconds'}
            </small>

            <strong>
              {lastUpdated
                ? `Last refresh: ${formatDateTime(lastUpdated)}`
                : 'No successful refresh yet'}
            </strong>
          </div>

          <button
            type="button"
            disabled={refreshing}
            onClick={loadData}
            className="ctos-ops-button"
          >
            <RefreshCw
              size={17}
              className={
                refreshing ? 'ctos-ops-spinning' : ''
              }
            />
            Refresh
          </button>
        </div>
      </section>

      {/* API failure handling */}

      {failures.length > 0 && (
        <div className="ctos-ops-warning" role="alert">
          <AlertCircle size={23} />

          <div>
            <strong>
              {failures.length === Object.keys(ENDPOINTS).length
                ? 'Operational data unavailable'
                : 'Some operational data is unavailable'}
            </strong>

            <p>
              Unable to load: {
                failures.map(
                  key => SOURCE_LABELS[key]
                ).join(', ')
              }.
            </p>

            <p>
              Unavailable records are not counted as zero.
              The system will retry automatically.
            </p>
          </div>
        </div>
      )}

      {/* Statistics */}

      <section className="ctos-ops-statistics">
        {statistics.map(stat => (
          <StatCard
            key={stat.title}
            title={stat.title}
            value={displayCount(stat.value)}
            icon={stat.icon}
            description={stat.description}
            loading={loading}
            onClick={() => onNavigate(stat.page)}
          />
        ))}
      </section>

      {/* Work queue */}

      <section className="ctos-ops-panel">
        <SectionHeader
          title="Operational work queue"
          description="Outstanding activities grouped by operational priority."
        />

        <div className="ctos-ops-queue-filters">
          <div>
            <label htmlFor="ctos-ops-queue-filter">
              Activity status
            </label>

            <select
              id="ctos-ops-queue-filter"
              value={queueFilter}
              onChange={event =>
                setQueueFilter(event.target.value)
              }
            >
              <option value="outstanding">
                Outstanding and unavailable
              </option>
              <option value="all">
                All activities
              </option>
            </select>
          </div>

          <div>
            <label htmlFor="ctos-ops-priority-filter">
              Operational priority
            </label>

            <select
              id="ctos-ops-priority-filter"
              value={priorityFilter}
              onChange={event =>
                setPriorityFilter(event.target.value)
              }
            >
              <option value="all">All priorities</option>
              <option value="urgent">Urgent</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
          </div>
        </div>

        {loading ? (
          <p role="status">Loading operational activities...</p>
        ) : visibleQueue.length ? (
          <div className="ctos-ops-queue">
            {visibleQueue.map(item => {
              const Icon =
                QUEUE_ICONS[item.id] || ListTodo;

              return (
                <article
                  className="ctos-ops-queue-item"
                  key={item.id}
                >
                  <div className="ctos-ops-queue-icon">
                    <Icon size={22} />
                  </div>

                  <div className="ctos-ops-queue-copy">
                    <strong>{item.title}</strong>
                    <p>{item.description}</p>
                  </div>

                  <PriorityBadge
                    priority={item.priority}
                  />

                  <span className="ctos-ops-queue-count">
                    {item.count === null
                      ? 'Unavailable'
                      : item.count}
                  </span>

                  <button
                    type="button"
                    className="ctos-ops-link"
                    onClick={() => onNavigate(item.page)}
                  >
                    Open workspace
                    <ArrowRight size={15} />
                  </button>
                </article>
              );
            })}
          </div>
        ) : (
          <EmptyState
            title="No matching activities"
            description="There are no activities matching the selected filters."
            icon={CheckCircle2}
          />
        )}

        <p className="ctos-ops-footnote">
          Priority represents administrative workload,
          not medical urgency. Activity categories may
          overlap. Opening a workspace does not carry
          these filters into that page.
        </p>
      </section>

      {/* Participation and application analytics */}

      <div className="ctos-ops-two-column">

        <section className="ctos-ops-panel">
          <SectionHeader
            title="Participation lifecycle"
            description="Current stages of approved application records."
          />

          {loading ? (
            <p role="status">
              Loading participation records...
            </p>
          ) : analytics.participation.total === null ? (
            <p>Participation data is unavailable.</p>
          ) : analytics.participation.total === 0 ? (
            <EmptyState
              title="No participation records"
              description="Approved application records will appear here."
              icon={Users}
            />
          ) : (
            <>
              <div className="ctos-ops-total">
                <strong>
                  {analytics.participation.total}
                </strong>
                <span>Approved application records</span>
              </div>

              <div className="ctos-ops-stage-list">
                {analytics.participation.stages.map(stage => (
                  <div
                    className="ctos-ops-stage"
                    key={stage.key}
                  >
                    <div className="ctos-ops-stage-label">
                      <span>{stage.label}</span>
                      <strong>{stage.count}</strong>
                    </div>

                    <div
                      className="ctos-ops-progress"
                      role="progressbar"
                      aria-label={stage.label}
                      aria-valuemin={0}
                      aria-valuemax={100}
                      aria-valuenow={stage.percentage}
                    >
                      <div
                        style={{
                          width: `${stage.percentage}%`,
                          background: stage.color
                        }}
                      />
                    </div>

                    <small>{stage.percentage}%</small>
                  </div>
                ))}
              </div>
            </>
          )}

          <button
            type="button"
            className="ctos-ops-link"
            onClick={() => onNavigate('Approved patients')}
          >
            View participation records
            <ArrowRight size={16} />
          </button>
        </section>

        <section className="ctos-ops-panel">
          <SectionHeader
            title="Application performance"
            description="Current application-level statistics."
          />

          <MetricRow
            label="Total applications"
            value={analytics.applications.total}
          />

          <MetricRow
            label="Unique applicants"
            value={analytics.applications.uniquePatients}
          />

          <MetricRow
            label="Pending review"
            value={analytics.applications.pendingReview}
          />

          <MetricRow
            label="Information required"
            value={analytics.applications.informationRequired}
          />

          <MetricRow
            label="Approved"
            value={analytics.applications.approved}
          />

          <MetricRow
            label="Rejected"
            value={analytics.applications.rejected}
          />

          <MetricRow
            label="Approved share of applications"
            value={
              analytics.applications.approvalPercentage === null ||
              analytics.applications.total === 0
                ? 'Not applicable'
                : `${analytics.applications.approvalPercentage}%`
            }
          />

          <p className="ctos-ops-footnote">
            Approval does not establish consent,
            enrollment or final participation.
          </p>
        </section>

      </div>

      {/* Follow-up task monitoring */}

      <section className="ctos-ops-panel">
        <SectionHeader
          title="Priority follow-up tasks"
          description="Active tasks ordered by overdue status, priority and due date."
        >
          <button
            type="button"
            className="ctos-ops-link"
            onClick={() => onNavigate('Follow-up tasks')}
          >
            View all tasks
            <ArrowRight size={16} />
          </button>
        </SectionHeader>

        <div className="ctos-ops-mini-stats">
          <MetricRow
            label="Active tasks"
            value={analytics.tasks.active}
          />

          <MetricRow
            label="High or urgent priority"
            value={analytics.tasks.highPriority}
          />

          <MetricRow
            label="Overdue"
            value={analytics.tasks.overdue}
          />

          <MetricRow
            label="Completed"
            value={analytics.tasks.completed}
          />
        </div>

        {loading ? (
          <p role="status">Loading follow-up tasks...</p>
        ) : analytics.tasks.activeTasks === null ? (
          <p>Follow-up task data is unavailable.</p>
        ) : analytics.tasks.activeTasks.length ? (
          <div className="ctos-ops-table-wrap">
            <table className="ctos-ops-table">
              <thead>
                <tr>
                  <th>Task</th>
                  <th>Trial ID</th>
                  <th>Priority</th>
                  <th>Status</th>
                  <th>Due date</th>
                </tr>
              </thead>

              <tbody>
                {analytics.tasks.activeTasks
                  .slice(0, 8)
                  .map(task => (
                    <tr key={task.task_id}>
                      <td>
                        <strong>
                          {task.title || task.task_id}
                        </strong>
                        <small>{task.task_id}</small>
                      </td>

                      <td>{task.trial_id}</td>

                      <td>
                        <PriorityBadge
                          priority={task.priority || 'unknown'}
                        />
                      </td>

                      <td>
                        <StatusBadge
                          status={
                            task.display_status ||
                            task.status
                          }
                        />
                      </td>

                      <td>
                        {formatDateTime(task.due_at)}
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            title="No active follow-up tasks"
            description="Active coordination tasks for approved, ongoing participation will appear here."
            icon={ListTodo}
          />
        )}
      </section>

      {/* Appointment monitoring */}

      <section className="ctos-ops-panel">
        <SectionHeader
          title="Upcoming appointments"
          description="Confirmed and rescheduled appointment portal visits."
        >
          <button
            type="button"
            className="ctos-ops-link"
            onClick={() => onNavigate('Appointments')}
          >
            Manage appointments
            <ArrowRight size={16} />
          </button>
        </SectionHeader>

        <div className="ctos-ops-mini-stats">
          <MetricRow
            label="Appointment requests"
            value={analytics.appointments.requested}
          />

          <MetricRow
            label="Upcoming"
            value={analytics.appointments.upcoming}
          />

          <MetricRow
            label="Completed"
            value={analytics.appointments.completed}
          />
        </div>

        {loading ? (
          <p role="status">Loading appointments...</p>
        ) : analytics.appointments.upcomingAppointments === null ? (
          <p>Appointment data is unavailable.</p>
        ) : analytics.appointments.upcomingAppointments.length ? (
          <div className="ctos-ops-table-wrap">
            <table className="ctos-ops-table">
              <thead>
                <tr>
                  <th>Appointment</th>
                  <th>Trial ID</th>
                  <th>Scheduled date</th>
                  <th>Status</th>
                </tr>
              </thead>

              <tbody>
                {analytics.appointments.upcomingAppointments
                  .slice(0, 8)
                  .map(appointment => (
                    <tr key={appointment.appointment_id}>
                      <td>
                        <strong>
                          {formatStatus(
                            appointment.appointment_type
                          )}
                        </strong>
                        <small>
                          {appointment.appointment_id}
                        </small>
                      </td>

                      <td>{appointment.trial_id}</td>

                      <td>
                        {formatDateTime(
                          appointment.scheduled_at
                        )}
                      </td>

                      <td>
                        <StatusBadge
                          status={appointment.status}
                        />
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        ) : (
          <EmptyState
            title="No upcoming appointments"
            description="Scheduled future appointments will appear here."
            icon={CalendarDays}
          />
        )}
      </section>

      {/* Document and response monitoring */}

      <div className="ctos-ops-two-column">
        <section className="ctos-ops-panel">
          <SectionHeader
            title="Document monitoring"
            description="Clinical trial document records."
          />

          <MetricRow
            label="Total documents"
            value={analytics.documents.total}
          />

          <MetricRow
            label="Awaiting verification"
            value={analytics.documents.awaitingVerification}
          />

          <MetricRow
            label="Requested"
            value={analytics.documents.requested}
          />

          <MetricRow
            label="Verified"
            value={analytics.documents.verified}
          />

          <MetricRow
            label="Rejected"
            value={analytics.documents.rejected}
          />

          <button
            type="button"
            className="ctos-ops-link"
            onClick={() => onNavigate('Missing documents')}
          >
            Open document workspace
            <ArrowRight size={16} />
          </button>
        </section>

        <section className="ctos-ops-panel">
          <SectionHeader
            title="Patient response monitoring"
            description="Requests visible to your administrator account."
          />

          <MetricRow
            label="Total requests"
            value={analytics.requests.total}
          />

          <MetricRow
            label="Awaiting patient response"
            value={analytics.requests.awaitingResponse}
          />

          <MetricRow
            label="Response received"
            value={analytics.requests.responseReceived}
          />

          <MetricRow
            label="Reviewed"
            value={analytics.requests.reviewed}
          />

          <button
            type="button"
            className="ctos-ops-link"
            onClick={() => onNavigate('New applications')}
          >
            Open application workspace
            <ArrowRight size={16} />
          </button>
        </section>
      </div>

      {/* Governance */}

      <section className="ctos-ops-governance">
        <ShieldCheck size={30} />

        <div>
          <h3>Responsible research operations</h3>

          <p>
            Operational analytics support authorized
            research staff. They do not replace
            clinical judgment, informed consent
            or human eligibility review.
            Use fictional patient data only.
          </p>
        </div>
      </section>

    </div>
  );
}