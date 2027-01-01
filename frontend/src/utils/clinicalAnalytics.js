export const ALL_TRIALS = '__all_trials__';

export const PARTICIPATION_STAGES = [
  {
    key: 'consent_pending',
    label: 'Consent pending',
    color: '#d97706'
  },
  {
    key: 'consent_received',
    label: 'Consent received',
    color: '#7c3aed'
  },
  {
    key: 'consent_verified',
    label: 'Consent verified',
    color: '#2563eb'
  },
  {
    key: 'enrolled',
    label: 'Enrolled',
    color: '#0f766e'
  },
  {
    key: 'active_follow_up',
    label: 'Active follow-up',
    color: '#0891b2'
  },
  {
    key: 'completed',
    label: 'Completed',
    color: '#16a34a'
  },
  {
    key: 'withdrawn',
    label: 'Withdrawn',
    color: '#64748b'
  }
];

const REVIEW_STATUSES = new Set([
  'application_submitted',
  'pending_crc_review'
]);

const ACTIVE_TASK_STATUSES = new Set([
  'pending',
  'in_progress',
  'waiting',
  'overdue'
]);

const DOCUMENT_REVIEW_STATUSES = new Set([
  'received',
  'under_review'
]);

const PRIORITY_ORDER = {
  urgent: 0,
  high: 1,
  medium: 2,
  low: 3
};

export function normalizeStatus(value) {
  return String(value ?? '')
    .trim()
    .toLowerCase()
    .replace(/\s+/g, '_');
}

export function formatStatus(value) {
  const status = normalizeStatus(value);

  if (!status) return 'Not recorded';

  return status
    .replace(/_/g, ' ')
    .replace(/\b\w/g, letter => letter.toUpperCase());
}

export function parseDate(value) {
  if (!value) return null;

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? null
    : date;
}

export function formatDate(value) {
  const date = parseDate(value);

  if (!date) return 'Not recorded';

  return date.toLocaleDateString('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric'
  });
}

export function formatDateTime(value) {
  const date = parseDate(value);

  if (!date) return 'Not recorded';

  return date.toLocaleString('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  });
}

export function filterByTrial(
  records,
  trialId = ALL_TRIALS
) {
  // Null means unavailable data, not zero records.
  if (!Array.isArray(records)) return null;

  if (trialId === ALL_TRIALS) {
    return records;
  }

  return records.filter(
    record => record.trial_id === trialId
  );
}

function countWhere(records, predicate) {
  if (!Array.isArray(records)) return null;

  return records.filter(predicate).length;
}

function recordCount(records) {
  return Array.isArray(records)
    ? records.length
    : null;
}

function percentage(value, total) {
  if (value === null || total === null) {
    return null;
  }

  return total > 0
    ? Math.round((value / total) * 100)
    : 0;
}

export function buildTrialOptions(trials) {
  const options = [
    {
      value: ALL_TRIALS,
      label: 'All authorized trials'
    }
  ];

  if (!Array.isArray(trials)) {
    return options;
  }

  const seen = new Set();

  trials.forEach(trial => {
    if (!trial.trial_id) return;

    if (seen.has(trial.trial_id)) return;

    seen.add(trial.trial_id);

    options.push({
      value: trial.trial_id,
      label: trial.public_title
        ? `${trial.trial_id} - ${trial.public_title}`
        : trial.trial_id
    });
  });

  return options;
}

export function calculateApplicationAnalytics(
  applications
) {
  const total = recordCount(applications);

  const pendingReview = countWhere(
    applications,
    application =>
      REVIEW_STATUSES.has(
        normalizeStatus(application.status)
      )
  );

  const informationRequired = countWhere(
    applications,
    application =>
      normalizeStatus(application.status) ===
      'information_required'
  );

  const approved = countWhere(
    applications,
    application =>
      normalizeStatus(application.status) === 'approved'
  );

  const rejected = countWhere(
    applications,
    application =>
      normalizeStatus(application.status) === 'rejected'
  );

  const uniquePatients = Array.isArray(applications)
    ? new Set(
        applications
          .map(application => application.patient_id)
          .filter(Boolean)
      ).size
    : null;

  return {
    total,
    uniquePatients,
    pendingReview,
    informationRequired,
    approved,
    rejected,
    approvalPercentage: percentage(approved, total)
  };
}

export function calculateDocumentAnalytics(
  documents
) {
  return {
    total: recordCount(documents),

    awaitingVerification: countWhere(
      documents,
      document =>
        DOCUMENT_REVIEW_STATUSES.has(
          normalizeStatus(document.status)
        )
    ),

    verified: countWhere(
      documents,
      document =>
        normalizeStatus(document.status) === 'verified'
    ),

    requested: countWhere(
      documents,
      document =>
        normalizeStatus(document.status) === 'requested'
    ),

    rejected: countWhere(
      documents,
      document =>
        normalizeStatus(document.status) === 'rejected'
    )
  };
}

export function isActiveTask(task) {
  return (
    ACTIVE_TASK_STATUSES.has(
      normalizeStatus(task.status)
    ) &&
    task.participation_ended === false &&
    task.has_approved_application === true
  );
}

export function isOverdueTask(task) {
  return (
    isActiveTask(task) &&
    task.is_overdue === true
  );
}

export function sortTasks(tasks) {
  if (!Array.isArray(tasks)) return null;

  return [...tasks].sort((a, b) => {
    const overdueDifference =
      Number(isOverdueTask(b)) -
      Number(isOverdueTask(a));

    if (overdueDifference !== 0) {
      return overdueDifference;
    }

    const priorityDifference =
      (PRIORITY_ORDER[normalizeStatus(a.priority)] ?? 4) -
      (PRIORITY_ORDER[normalizeStatus(b.priority)] ?? 4);

    if (priorityDifference !== 0) {
      return priorityDifference;
    }

    const aDue =
      parseDate(a.due_at)?.getTime() ?? Infinity;

    const bDue =
      parseDate(b.due_at)?.getTime() ?? Infinity;

    if (aDue !== bDue) {
      return aDue < bDue ? -1 : 1;
    }

    return String(a.task_id ?? '').localeCompare(
      String(b.task_id ?? '')
    );
  });
}

export function calculateTaskAnalytics(tasks) {
  const activeTasks = Array.isArray(tasks)
    ? tasks.filter(isActiveTask)
    : null;

  return {
    total: recordCount(tasks),

    active: recordCount(activeTasks),

    overdue: countWhere(
      activeTasks,
      isOverdueTask
    ),

    highPriority: countWhere(
      activeTasks,
      task =>
        ['urgent', 'high'].includes(
          normalizeStatus(task.priority)
        )
    ),

    completed: countWhere(
      tasks,
      task =>
        normalizeStatus(task.status) === 'completed'
    ),

    cancelled: countWhere(
      tasks,
      task =>
        normalizeStatus(task.status) === 'cancelled'
    ),

    activeTasks: sortTasks(activeTasks)
  };
}

export function calculateAppointmentAnalytics(
  appointments,
  now = new Date()
) {
  const upcoming = Array.isArray(appointments)
    ? appointments.filter(appointment => {
        const status = normalizeStatus(
          appointment.status
        );

        const scheduled = parseDate(
          appointment.scheduled_at
        );

        return (
          ['confirmed', 'rescheduled'].includes(status) &&
          scheduled !== null &&
          scheduled.getTime() >= now.getTime()
        );
      })
    : null;

  const sortedUpcoming = upcoming
    ? [...upcoming].sort(
        (a, b) =>
          parseDate(a.scheduled_at).getTime() -
          parseDate(b.scheduled_at).getTime()
      )
    : null;

  return {
    total: recordCount(appointments),

    requested: countWhere(
      appointments,
      appointment =>
        normalizeStatus(appointment.status) ===
        'requested'
    ),

    upcoming: recordCount(sortedUpcoming),

    completed: countWhere(
      appointments,
      appointment =>
        normalizeStatus(appointment.status) ===
        'completed'
    ),

    upcomingAppointments: sortedUpcoming
  };
}

export function calculateParticipationAnalytics(
  approvedPatients
) {
  const total = recordCount(approvedPatients);

  const stages = PARTICIPATION_STAGES.map(stage => {
    const count = countWhere(
      approvedPatients,
      patient =>
        normalizeStatus(patient.participation_status) ===
        stage.key
    );

    return {
      ...stage,
      count,
      percentage: percentage(count, total)
    };
  });

  const classified = stages.reduce(
    (sum, stage) => sum + (stage.count ?? 0),
    0
  );

  const otherCount =
    total === null
      ? null
      : Math.max(0, total - classified);

  stages.push({
    key: 'other',
    label: 'Other / unrecorded',
    color: '#94a3b8',
    count: otherCount,
    percentage: percentage(otherCount, total)
  });

  return {
    total,

    consentPending: countWhere(
      approvedPatients,
      patient =>
        normalizeStatus(patient.participation_status) ===
        'consent_pending'
    ),

    enrolled: countWhere(
      approvedPatients,
      patient =>
        normalizeStatus(patient.participation_status) ===
        'enrolled'
    ),

    activeFollowUp: countWhere(
      approvedPatients,
      patient =>
        normalizeStatus(patient.participation_status) ===
        'active_follow_up'
    ),

    completed: countWhere(
      approvedPatients,
      patient =>
        normalizeStatus(patient.participation_status) ===
        'completed'
    ),

    withdrawn: countWhere(
      approvedPatients,
      patient =>
        normalizeStatus(patient.participation_status) ===
        'withdrawn'
    ),

    stages
  };
}

export function calculateRequestAnalytics(requests) {
  return {
    total: recordCount(requests),

    awaitingResponse: countWhere(
      requests,
      request =>
        normalizeStatus(request.status) ===
        'awaiting_response'
    ),

    responseReceived: countWhere(
      requests,
      request =>
        normalizeStatus(request.status) ===
        'response_received'
    ),

    reviewed: countWhere(
      requests,
      request =>
        normalizeStatus(request.status) === 'reviewed'
    )
  };
}

export function buildWorkQueue(analytics) {
  const queue = [
    {
      id: 'overdue-tasks',
      title: 'Overdue follow-up tasks',
      description:
        'Active coordination tasks past their due date.',
      count: analytics.tasks.overdue,
      priority: 'urgent',
      page: 'Follow-up tasks'
    },
    {
      id: 'application-review',
      title: 'Review patient applications',
      description:
        'Submitted applications awaiting human review.',
      count: analytics.applications.pendingReview,
      priority: 'high',
      page: 'New applications'
    },
    {
      id: 'patient-responses',
      title: 'Review patient responses',
      description:
        'Responses received for your research requests.',
      count: analytics.requests.responseReceived,
      priority: 'high',
      page: 'New applications'
    },
    {
      id: 'document-verification',
      title: 'Verify submitted documents',
      description:
        'Received documents requiring verification.',
      count: analytics.documents.awaitingVerification,
      priority: 'medium',
      page: 'Missing documents'
    },
    {
      id: 'appointment-requests',
      title: 'Review appointment requests',
      description:
        'Appointment requests awaiting scheduling.',
      count: analytics.appointments.requested,
      priority: 'medium',
      page: 'Appointments'
    },
    {
      id: 'information-required',
      title: 'Applications requiring information',
      description:
        'Applications with outstanding information.',
      count: analytics.applications.informationRequired,
      priority: 'medium',
      page: 'New applications'
    },
    {
      id: 'consent-pending',
      title: 'Monitor pending consent',
      description:
        'Approved applications awaiting consent.',
      count: analytics.participation.consentPending,
      priority: 'medium',
      page: 'Approved patients'
    },
    {
      id: 'awaiting-response',
      title: 'Awaiting patient responses',
      description:
        'Research requests awaiting patient responses.',
      count: analytics.requests.awaitingResponse,
      priority: 'low',
      page: 'New applications'
    }
  ];

  return queue.sort((a, b) => {
    // Available data comes before unavailable data.
    if ((a.count === null) !== (b.count === null)) {
      return a.count === null ? 1 : -1;
    }

    // Outstanding activities come before zero counts.
    const activityDifference =
      Number((b.count ?? 0) > 0) -
      Number((a.count ?? 0) > 0);

    if (activityDifference !== 0) {
      return activityDifference;
    }

    const priorityDifference =
      PRIORITY_ORDER[a.priority] -
      PRIORITY_ORDER[b.priority];

    if (priorityDifference !== 0) {
      return priorityDifference;
    }

    return (b.count ?? 0) - (a.count ?? 0);
  });
}

export function calculateClinicalAnalytics(
  sources = {},
  trialId = ALL_TRIALS,
  now = new Date()
) {
  const applications = filterByTrial(
    sources.dashboard?.applications,
    trialId
  );

  const documents = filterByTrial(
    sources.dashboard?.documents,
    trialId
  );

  const tasks = filterByTrial(
    sources.tasks,
    trialId
  );

  const appointments = filterByTrial(
    sources.appointments,
    trialId
  );

  const approvedPatients = filterByTrial(
    sources.approvedPatients,
    trialId
  );

  const requests = filterByTrial(
    sources.requests,
    trialId
  );

  const analytics = {
    applications:
      calculateApplicationAnalytics(applications),

    documents:
      calculateDocumentAnalytics(documents),

    tasks:
      calculateTaskAnalytics(tasks),

    appointments:
      calculateAppointmentAnalytics(appointments, now),

    participation:
      calculateParticipationAnalytics(approvedPatients),

    requests:
      calculateRequestAnalytics(requests)
  };

  return {
    ...analytics,
    workQueue: buildWorkQueue(analytics)
  };
}