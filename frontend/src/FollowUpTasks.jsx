
import React, {
  useState,
  useEffect,
  useCallback,
  useRef
} from 'react';

import {
  ClipboardList,
  Clock,
  CheckCircle,
  AlertCircle,
  Search,
  RefreshCw,
  ShieldCheck,
  CalendarDays,
  User,
  Bot,
  History,
  ChevronDown,
  ChevronUp,
  X
} from 'lucide-react';

import './medical-records.css';
import './trial-applications.css';
import './trial-management.css';
import './approved-patients.css';
import './follow-up-tasks.css';

const STATUS_LABELS = {
  pending: 'Pending',
  in_progress: 'In progress',
  waiting: 'Waiting',
  overdue: 'Overdue',
  completed: 'Completed',
  cancelled: 'Cancelled'
};

const TRANSITIONS = {
  pending: [
    'in_progress',
    'waiting',
    'cancelled'
  ],

  in_progress: [
    'waiting',
    'completed',
    'cancelled'
  ],

  waiting: [
    'in_progress',
    'completed',
    'cancelled'
  ],

  overdue: [
    'in_progress',
    'waiting',
    'completed',
    'cancelled'
  ],

  completed: [],
  cancelled: []
};

const PRIORITIES = [
  'low',
  'medium',
  'high',
  'urgent'
];

function display(value) {

  if (value === null ||
      value === undefined ||
      value === '') {
    return 'Not recorded';
  }

  return String(value).replaceAll('_', ' ');

}

function formatDate(value) {

  if (!value) return 'Not scheduled';

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? 'Invalid date'
    : date.toLocaleString('en-IN');

}

function isTerminal(task) {

  return [
    'completed',
    'cancelled'
  ].includes(task.status);

}

function cancellationOnly(task) {

  return task.participation_ended ||
    !task.has_approved_application;

}

export default function FollowUpTasks({
  token,
  api,
  onSaved
}) {

  const [tasks, setTasks] = useState([]);
  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] =
    useState('all');

  const [priorityFilter, setPriorityFilter] =
    useState('all');

  const [expanded, setExpanded] = useState(null);

  const [loadError, setLoadError] = useState('');
  const [formError, setFormError] = useState('');
  const [success, setSuccess] = useState('');

  const [selected, setSelected] = useState(null);
  const [busy, setBusy] = useState(false);

  const [status, setStatus] = useState('');
  const [priority, setPriority] = useState('');
  const [deadline, setDeadline] = useState('');
  const [clearDeadline, setClearDeadline] =
    useState(false);

  const [assignToMe, setAssignToMe] =
    useState(false);

  const [note, setNote] = useState('');
  const [confirmed, setConfirmed] =
    useState(false);

  const mounted = useRef(false);
  const requestVersion = useRef(0);

  const loadTasks = useCallback(async () => {

    const version = ++requestVersion.current;

    try {

      const result = await api(
        '/admin/follow-up-tasks',
        { token }
      );

      if (!Array.isArray(result)) {
        throw new Error(
          'Invalid follow-up task response.'
        );
      }

      if (
        mounted.current &&
        version === requestVersion.current
      ) {

        setTasks(result);
        setLoadError('');

      }

    } catch (err) {

      if (
        mounted.current &&
        version === requestVersion.current
      ) {

        setLoadError(err.message);

      }

    } finally {

      if (
        mounted.current &&
        version === requestVersion.current
      ) {

        setLoading(false);

      }

    }

  }, [token, api]);

  useEffect(() => {

    mounted.current = true;

    loadTasks();

    const timer = setInterval(
      loadTasks,
      15000
    );

    return () => {

      mounted.current = false;
      requestVersion.current++;

      clearInterval(timer);

    };

  }, [loadTasks]);

  function openUpdate(task) {

    setSelected(task);

    setStatus(
      cancellationOnly(task)
        ? 'cancelled'
        : ''
    );

    setPriority('');
    setDeadline('');
    setClearDeadline(false);
    setAssignToMe(false);
    setNote('');
    setConfirmed(false);
    setFormError('');
    setSuccess('');

  }

  function closeUpdate() {

    if (busy) return;

    setSelected(null);
    setFormError('');

  }

  async function submitUpdate(event) {

    event.preventDefault();

    if (!selected || busy) return;

    setFormError('');

    if (note.trim().length < 3) {

      setFormError(
        'Provide a valid task update note.'
      );

      return;

    }

    if (!confirmed) {

      setFormError(
        'Authorized human confirmation is required.'
      );

      return;

    }

    const body = {
      note: note.trim()
    };

    if (status && status !== selected.status) {
      body.status = status;
    }

    if (!cancellationOnly(selected)) {

      if (
        priority &&
        priority !== selected.priority
      ) {
        body.priority = priority;
      }

      if (assignToMe) {
        body.assign_to_me = true;
      }

      if (clearDeadline) {

        body.clear_due_date = true;

      } else if (deadline) {

        const date = new Date(deadline);

        if (
          Number.isNaN(date.getTime()) ||
          date.getTime() <= Date.now()
        ) {

          setFormError(
            'Choose a valid future deadline.'
          );

          return;

        }

        body.due_at = date.toISOString();

      }

    }

    if (Object.keys(body).length === 1) {

      setFormError(
        'Select at least one task change.'
      );

      return;

    }

    if (
      ['completed', 'cancelled'].includes(
        body.status
      )
    ) {

      const proceed = window.confirm(
        `Confirm ${body.status}? ` +
        'Terminal tasks cannot be modified again.'
      );

      if (!proceed) return;

    }

    setBusy(true);

    try {

      await api(
        `/admin/follow-up-tasks/${encodeURIComponent(
          selected.task_id
        )}`,
        {
          token,
          method: 'PATCH',
          body: JSON.stringify(body)
        }
      );

      setSelected(null);

      setSuccess(
        'Follow-up task updated successfully.'
      );

      await loadTasks();

      if (onSaved) {

        try {

          await onSaved();

        } catch {

          setLoadError(
            'Task saved, but dashboard refresh failed.'
          );

        }

      }

    } catch (err) {

      setFormError(err.message);

    } finally {

      setBusy(false);

    }

  }

  const activeCount = tasks.filter(
    task => !isTerminal(task)
  ).length;

  const completedCount = tasks.filter(
    task => task.status === 'completed'
  ).length;

  const overdueCount = tasks.filter(
    task => task.is_overdue
  ).length;

  const visibleTasks = tasks.filter(task => {

    const text = [

      task.task_id,
      task.title,
      task.description,
      task.patient_id,
      task.full_name,
      task.trial_id,
      task.assigned_to

    ].filter(Boolean).join(' ').toLowerCase();

    const matchesSearch = text.includes(
      search.trim().toLowerCase()
    );

    const matchesStatus =
      statusFilter === 'all' ||
      (
        statusFilter === 'active' &&
        !isTerminal(task)
      ) ||
      task.display_status === statusFilter;

    const matchesPriority =
      priorityFilter === 'all' ||
      task.priority === priorityFilter;

    return matchesSearch &&
      matchesStatus &&
      matchesPriority;

  });

  return (

    <div className="mr-container">

      <div className="mr-banner">

        <div>

          <h2>Follow-up tasks</h2>

          <p>
            Monitor Agent 4 coordination activities,
            deadlines and administrative follow-up.
          </p>

        </div>

        <div className="td-banner-actions">

          <button onClick={loadTasks}>
            <RefreshCw size={18}/>
            Refresh
          </button>

        </div>

      </div>

      <div className="mr-stats ft-stats">

        <article>
          <ClipboardList size={25}/>
          <span>Total tasks</span>
          <strong>{tasks.length}</strong>
        </article>

        <article>
          <Clock size={25}/>
          <span>Active tasks</span>
          <strong>{activeCount}</strong>
        </article>

        <article>
          <CheckCircle size={25}/>
          <span>Completed tasks</span>
          <strong>{completedCount}</strong>
        </article>

        <article className="ft-overdue-stat">
          <AlertCircle size={25}/>
          <span>Overdue tasks</span>
          <strong>{overdueCount}</strong>
        </article>

      </div>

      <div className="mr-notice">

        <ShieldCheck size={18}/>

        Agent 4 supports administrative coordination.
        Clinical decisions remain with authorized
        healthcare professionals.

      </div>

      {loadError && (

        <div className="mr-error">

          {loadError}

          <p>
            Displayed records may be outdated.
            Refresh before making changes.
          </p>

        </div>

      )}

      {success && (

        <div className="ap-success">

          <CheckCircle size={18}/>

          {success}

        </div>

      )}

      <div className="ta-toolbar ft-toolbar">

        <div className="ta-search">

          <Search size={18}/>

          <input
            value={search}
            onChange={event =>
              setSearch(event.target.value)
            }
            placeholder="Search tasks, patients or trials"
            aria-label="Search follow-up tasks"
          />

        </div>

        <select
          value={statusFilter}
          onChange={event =>
            setStatusFilter(event.target.value)
          }
          aria-label="Task status"
        >

          <option value="all">All statuses</option>

          <option value="active">Active tasks</option>

          {Object.entries(STATUS_LABELS).map(
            ([value, label]) => (

              <option key={value} value={value}>
                {label}
              </option>

            )
          )}

        </select>

        <select
          value={priorityFilter}
          onChange={event =>
            setPriorityFilter(event.target.value)
          }
          aria-label="Task priority"
        >

          <option value="all">
            All priorities
          </option>

          {PRIORITIES.map(value => (

            <option key={value} value={value}>
              {display(value)}
            </option>

          ))}

        </select>

      </div>

      {loading ? (

        <p>Loading follow-up tasks...</p>

      ) : visibleTasks.length === 0 ? (

        <div className="mr-empty">

          <ClipboardList size={44}/>

          <h3>
            {tasks.length
              ? 'No matching tasks'
              : 'No coordination tasks yet'}
          </h3>

          <p>

            {tasks.length
              ? 'Try changing your search or filters.'
              : 'Start Agent 4 coordination from an approved patient application to create tasks.'}

          </p>

        </div>

      ) : visibleTasks.map(task => {

        const open =
          expanded === task.task_id;

        const terminal = isTerminal(task);

        const restricted =
          cancellationOnly(task);

        const shownStatus =
          task.display_status || task.status;

        return (

          <article
            className={
              'ft-card ' +
              (task.is_overdue
                ? 'ft-card-overdue'
                : '')
            }
            key={task.task_id}
          >

            <div className="ft-card-header">

              <div className="ft-icon">

                {task.is_overdue
                  ? <AlertCircle size={25}/>
                  : terminal
                    ? <CheckCircle size={25}/>
                    : <ClipboardList size={25}/>
                }

              </div>

              <div className="ft-task-info">

                <h3>{task.title}</h3>

                <small>{task.task_id}</small>

                <p>

                  {task.full_name ||
                    task.patient_id}

                  {' · '}

                  {task.trial_id}

                </p>

                <p className="ft-description">
                  {task.description}
                </p>

              </div>

              <div className="ft-badges">

                <span className={
                  `ft-status ft-${shownStatus}`
                }>

                  {STATUS_LABELS[shownStatus] ||
                    display(shownStatus)}

                </span>

                <span className={
                  `ft-priority ft-${task.priority}`
                }>

                  {display(task.priority)} priority

                </span>

              </div>

            </div>

            {task.is_overdue && (

              <div className="ft-warning">

                <AlertCircle size={17}/>

                Deadline exceeded.
                Review this task and coordinate
                the appropriate administrative response.

              </div>

            )}

            {restricted && !terminal && (

              <div className="ft-warning">

                Participation is inactive or
                unapproved. Only cancellation is permitted.

              </div>

            )}

            <div className="ft-detail-grid">

              <div>

                <CalendarDays size={19}/>

                <small>Deadline</small>

                <strong>
                  {formatDate(task.due_at)}
                </strong>

              </div>

              <div>

                <User size={19}/>

                <small>Assigned coordinator</small>

                <strong>
                  {task.assigned_to || 'Unassigned'}
                </strong>

              </div>

              <div>

                <ShieldCheck size={19}/>

                <small>Participation</small>

                <strong>
                  {display(task.participation_status)}
                </strong>

              </div>

            </div>

            <div className="ft-footer">

              <span>

                <Bot size={16}/>

                Agent 4 coordination

              </span>

              <div className="ft-actions">

                <button
                  className="tm-action-button"
                  onClick={() =>
                    setExpanded(
                      open ? null : task.task_id
                    )
                  }
                >

                  <History size={17}/>

                  Details

                  {open
                    ? <ChevronUp size={16}/>
                    : <ChevronDown size={16}/>
                  }

                </button>

                {task.can_update && !terminal && (

                  <button
                    className={
                      restricted
                        ? 'ap-danger'
                        : 'ap-primary'
                    }
                    disabled={Boolean(loadError)}
                    onClick={() =>
                      openUpdate(task)
                    }
                  >

                    {restricted
                      ? 'Cancel task'
                      : 'Update task'}

                  </button>

                )}

              </div>

            </div>

            {open && (

              <div className="ft-expanded">

                <div className="tm-detail-grid">

                  <div className="tm-detail-field">

                    <small>Patient ID</small>

                    <strong>{task.patient_id}</strong>

                  </div>

                  <div className="tm-detail-field">

                    <small>Application ID</small>

                    <strong>
                      {display(task.application_id)}
                    </strong>

                  </div>

                  <div className="tm-detail-field">

                    <small>Stored task status</small>

                    <strong>
                      {display(task.status)}
                    </strong>

                  </div>

                  <div className="tm-detail-field">

                    <small>Created at</small>

                    <strong>
                      {formatDate(task.created_at)}
                    </strong>

                  </div>

                  <div className="tm-detail-field">

                    <small>Last updated</small>

                    <strong>
                      {formatDate(task.updated_at)}
                    </strong>

                  </div>

                </div>

                <h4>Task update history</h4>

                {(task.task_history || []).length === 0 ? (

                  <p>No task updates recorded.</p>

                ) : task.task_history.map(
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

                      {Object.entries(
                        entry.changes || {}
                      ).map(([key, value]) => (

                        <small key={key}>

                          {display(key)}:
                          {' '}
                          {display(value)}

                        </small>

                      ))}

                      <small>
                        {formatDate(entry.timestamp)}
                      </small>

                      <small>
                        Updated by: {entry.performed_by}
                      </small>

                    </div>

                  )
                )}

              </div>

            )}

          </article>

        );

      })}

      {selected && (

        <div className="ap-overlay">

          <section
            className="ap-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="ft-modal-title"
          >

            <div className="ap-modal-header">

              <div>

                <h3 id="ft-modal-title">
                  Update follow-up task
                </h3>

                <p>{selected.title}</p>

                <small>

                  {selected.patient_id}

                  {' · '}

                  {selected.trial_id}

                </small>

              </div>

              <button
                className="ap-close"
                onClick={closeUpdate}
                disabled={busy}
                aria-label="Close"
              >

                <X size={22}/>

              </button>

            </div>

            {formError && (

              <div className="mr-error">
                {formError}
              </div>

            )}

            <form onSubmit={submitUpdate}>

              <label>

                Task status

                <select
                  value={status}
                  disabled={
                    busy ||
                    cancellationOnly(selected)
                  }
                  onChange={event =>
                    setStatus(event.target.value)
                  }
                >

                  {!cancellationOnly(selected) && (

                    <option value="">
                      Keep current status
                    </option>

                  )}

                  {(cancellationOnly(selected)
                    ? ['cancelled']
                    : TRANSITIONS[selected.status] || []
                  ).map(value => (

                    <option key={value} value={value}>
                      {STATUS_LABELS[value]}
                    </option>

                  ))}

                </select>

              </label>

              {!cancellationOnly(selected) && (

                <>

                  <label>

                    Priority

                    <select
                      value={priority}
                      disabled={busy}
                      onChange={event =>
                        setPriority(event.target.value)
                      }
                    >

                      <option value="">
                        Keep current priority
                      </option>

                      {PRIORITIES.map(value => (

                        <option key={value} value={value}>
                          {display(value)}
                        </option>

                      ))}

                    </select>

                  </label>

                  <label>

                    New deadline (local time)

                    <input
                      type="datetime-local"
                      className="ft-date-input"
                      value={deadline}
                      disabled={busy || clearDeadline}
                      onChange={event =>
                        setDeadline(event.target.value)
                      }
                    />

                    <small>

                      Current deadline:
                      {' '}
                      {formatDate(selected.due_at)}

                    </small>

                  </label>

                  <label className="ap-confirm">

                    <input
                      type="checkbox"
                      checked={clearDeadline}
                      disabled={busy}
                      onChange={event => {

                        setClearDeadline(
                          event.target.checked
                        );

                        if (event.target.checked) {
                          setDeadline('');
                        }

                      }}
                    />

                    Clear existing deadline

                  </label>

                  <label className="ap-confirm">

                    <input
                      type="checkbox"
                      checked={assignToMe}
                      disabled={busy}
                      onChange={event =>
                        setAssignToMe(
                          event.target.checked
                        )
                      }
                    />

                    Assign this task to me

                  </label>

                </>

              )}

              <label>

                Update note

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
                  placeholder="Record the reason for this task update..."
                />

              </label>

              {['completed', 'cancelled'].includes(
                status
              ) && (

                <div className="ft-warning">

                  Completed and cancelled tasks
                  cannot be modified again.

                </div>

              )}

              <label className="ap-confirm">

                <input
                  type="checkbox"
                  checked={confirmed}
                  disabled={busy}
                  onChange={event =>
                    setConfirmed(event.target.checked)
                  }
                />

                I authorize this administrative
                coordination update.

              </label>

              <button
                type="submit"
                className="ap-primary"
                disabled={busy || !confirmed}
              >

                {busy
                  ? 'Saving changes...'
                  : 'Confirm and update task'}

              </button>

            </form>

          </section>

        </div>

      )}

    </div>

  );

}
