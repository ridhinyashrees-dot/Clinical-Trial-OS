
import React from 'react';

import {
  Users,
  ClipboardList,
  Clock,
  CheckCircle,
  XCircle,
  FileText,
  FlaskConical,
  CalendarDays,
  ListTodo,
  ShieldCheck,
  ArrowRight,
  ChevronRight,
  Building2,
  FileCheck,
  MessageCircle,
  Activity
} from 'lucide-react';

import {
  StatCard,
  StatusBadge,
  EmptyState,
  LoadingState,
  SectionHeader
} from '../components/common/DashboardUI';

import '../styles/research-dashboard.css';

export default function ResearchDashboard({
  user,
  data = {},
  onNavigate,
  onOpenRequests
}) {
  const counts = data.counts || {};

  const ready = Boolean(data.counts);

  const applications = Array.isArray(data.applications)
    ? data.applications
    : [];

  const documents = Array.isArray(data.documents)
    ? data.documents
    : [];

  const tasks = Array.isArray(data.tasks)
    ? data.tasks
    : [];

  const pendingStatuses = [
    'application_submitted',
    'pending_crc_review',
    'information_required'
  ];

  const reviewQueue = applications.filter(
    application => pendingStatuses.includes(application.status)
  );

  const total = applications.length;

  const distribution = [
    {
      label: 'Pending review',
      value: applications.filter(a =>
        ['application_submitted', 'pending_crc_review']
          .includes(a.status)
      ).length,
      color: '#d97706'
    },
    {
      label: 'Information required',
      value: applications.filter(
        a => a.status === 'information_required'
      ).length,
      color: '#7c3aed'
    },
    {
      label: 'Approved',
      value: applications.filter(
        a => a.status === 'approved'
      ).length,
      color: '#16a34a'
    },
    {
      label: 'Rejected',
      value: applications.filter(
        a => a.status === 'rejected'
      ).length,
      color: '#dc2626'
    }
  ];

  const classified = distribution.reduce(
    (sum, item) => sum + item.value,
    0
  );

  distribution.push({
    label: 'Other statuses',
    value: Math.max(0, total - classified),
    color: '#64748b'
  });

  const statistics = [
    {
      title: 'Total patients',
      value: counts.patients,
      icon: Users,
      description: 'Patients within authorized trial scope',
      page: 'Patient management'
    },
    {
      title: 'Applications',
      value: counts.applications,
      icon: ClipboardList,
      description: 'Submitted clinical trial applications',
      page: 'New applications'
    },
    {
      title: 'Pending review',
      value: counts.pending,
      icon: Clock,
      description: 'Applications awaiting review',
      page: 'New applications'
    },
    {
      title: 'Approved',
      value: counts.approved,
      icon: CheckCircle,
      description: 'Approved applications',
      page: 'Approved patients'
    },
    {
      title: 'Rejected',
      value: counts.rejected,
      icon: XCircle,
      description: 'Rejected applications',
      page: 'New applications'
    },
    {
      title: 'Documents',
      value: documents.length,
      icon: FileText,
      description: 'Trial document records',
      page: 'Missing documents'
    }
  ];

  const operations = [
    {
      title: 'Review applications',
      description: 'Review screening results and patient submissions.',
      icon: ClipboardList,
      page: 'New applications'
    },
    {
      title: 'Patient management',
      description: 'Access patients within your authorized trials.',
      icon: Users,
      page: 'Patient management'
    },
    {
      title: 'Document verification',
      description: 'Review submitted clinical trial documents.',
      icon: FileCheck,
      page: 'Missing documents'
    },
    {
      title: 'Trial management',
      description: 'Manage authorized clinical trial information.',
      icon: FlaskConical,
      page: 'Trial management'
    },
    {
      title: 'Appointments',
      description: 'Manage patient visits and scheduling.',
      icon: CalendarDays,
      page: 'Appointments'
    },
    {
      title: 'Follow-up coordination',
      description: 'Manage clinical coordination tasks.',
      icon: ListTodo,
      page: 'Follow-up tasks'
    },
    {
      title: 'Patient communication',
      description: 'Communicate with patients through trial workflows.',
      icon: MessageCircle,
      page: 'Patient communication'
    }
  ];

  return (
    <div className="ctos-research-dashboard">

      {/* Research workspace header */}
      <section className="ctos-research-hero">
        <div className="ctos-research-hero-copy">
          <span className="ctos-research-eyebrow">
            <Activity size={17} />
            CLINICAL RESEARCH WORKSPACE
          </span>

          <h1>Research operations overview</h1>

          <p>
            Manage clinical trial applications, patient
            coordination and research workflows from a
            unified workspace.
          </p>

          <button
            type="button"
            className="ctos-research-hero-button"
            onClick={() => onNavigate('New applications')}
          >
            Review applications
            <ArrowRight size={18} />
          </button>
        </div>

        <div className="ctos-research-identity">
          <span className="ctos-research-org-icon">
            <Building2 size={32} />
          </span>

          <small>RESEARCH ORGANIZATION</small>

          <strong>
            {user?.organization || 'Research workspace'}
          </strong>

          <span className="ctos-research-scope">
            <ShieldCheck size={16} />
            Authorized trial scope
          </span>
        </div>
      </section>

      {/* Research statistics */}
      {ready ? (
        <section className="ctos-research-stats">
          {statistics.map((stat, index) => (
            <div
              className={`ctos-research-stat-wrap ctos-research-stat-${index}`}
              key={stat.title}
            >
              <StatCard
                title={stat.title}
                value={stat.value}
                icon={stat.icon}
                description={stat.description}
                onClick={() => onNavigate(stat.page)}
              />
            </div>
          ))}
        </section>
      ) : (
        <LoadingState count={6} />
      )}

      <div className="ctos-research-two-column">

        {/* Application distribution */}
        <section className="ctos-research-panel">
          <SectionHeader
            title="Application status overview"
            description="Current distribution within authorized trials."
          />

          {!ready ? (
            <LoadingState count={1} />
          ) : total ? (
            <>
              <div className="ctos-research-total">
                <strong>{total}</strong>
                <span>Total applications</span>
              </div>

              <div
                className="ctos-distribution-bar"
                role="img"
                aria-label={distribution.map(
                  item => `${item.label}: ${item.value}`
                ).join(', ')}
              >
                {distribution
                  .filter(item => item.value > 0)
                  .map(item => (
                    <div
                      key={item.label}
                      style={{
                        width: `${item.value / total * 100}%`,
                        background: item.color
                      }}
                      title={`${item.label}: ${item.value}`}
                    />
                  ))}
              </div>

              <div className="ctos-distribution-legend">
                {distribution.map(item => (
                  <div
                    className="ctos-distribution-row"
                    key={item.label}
                  >
                    <span
                      className="ctos-distribution-dot"
                      style={{ background: item.color }}
                    />

                    <span>{item.label}</span>

                    <strong>{item.value}</strong>

                    <small>
                      {Math.round(item.value / total * 100)}%
                    </small>
                  </div>
                ))}
              </div>
            </>
          ) : (
            <EmptyState
              title="No applications available"
              description="Application statistics will appear when patients submit applications to your authorized trials."
              icon={ClipboardList}
            />
          )}

          <div className="ctos-research-task-summary">
            <ListTodo size={22} />

            <div>
              <strong>
                {ready ? tasks.length : '—'}
              </strong>
              <small>Coordination task records</small>
            </div>

            <button
              type="button"
              className="ctos-text-action"
              onClick={() => onNavigate('Follow-up tasks')}
            >
              View tasks
              <ArrowRight size={15} />
            </button>
          </div>
        </section>

        {/* Clinical operations */}
        <section className="ctos-research-panel">
          <SectionHeader
            title="Clinical operations"
            description="Access your clinical research workflows."
          />

          <div className="ctos-research-operations">
            {operations.map(operation => {
              const Icon = operation.icon;

              return (
                <button
                  type="button"
                  className="ctos-research-operation"
                  key={operation.title}
                  onClick={() => onNavigate(operation.page)}
                >
                  <span className="ctos-research-action-icon">
                    <Icon size={20} />
                  </span>

                  <span className="ctos-research-action-copy">
                    <strong>{operation.title}</strong>
                    <small>{operation.description}</small>
                  </span>

                  <ChevronRight size={17} />
                </button>
              );
            })}
          </div>
        </section>
      </div>

      {/* Application review queue */}
      <section className="ctos-research-panel">
        <SectionHeader
          title="Application review queue"
          description="Applications awaiting review or additional information."
        >
          <button
            type="button"
            className="ctos-text-action"
            onClick={() => onNavigate('New applications')}
          >
            View all applications
            <ArrowRight size={16} />
          </button>
        </SectionHeader>

        {!ready ? (
          <LoadingState count={1} />
        ) : reviewQueue.length ? (
          <>
            <div className="ctos-research-queue-summary">
              <Clock size={17} />
              {reviewQueue.length} application records
              requiring review or additional information
            </div>

            <div className="ctos-research-table-wrap">
              <table className="ctos-research-table">
                <thead>
                  <tr>
                    <th>Patient ID</th>
                    <th>Trial ID</th>
                    <th>Application status</th>
                    <th>Submitted</th>
                    <th>Actions</th>
                  </tr>
                </thead>

                <tbody>
                  {reviewQueue.slice(0, 8).map(application => (
                    <tr key={application.application_id}>
                      <td>
                        <strong>{application.patient_id}</strong>
                      </td>

                      <td>{application.trial_id}</td>

                      <td>
                        <StatusBadge status={application.status} />
                      </td>

                      <td>
                        {application.created_at
                          ? new Date(
                              application.created_at
                            ).toLocaleDateString()
                          : '—'}
                      </td>

                      <td>
                        <div className="ctos-research-table-actions">
                          <button
                            type="button"
                            className="ctos-research-review-button"
                            onClick={() =>
                              onNavigate('New applications')
                            }
                          >
                            Review
                            <ChevronRight size={14} />
                          </button>

                          <button
                            type="button"
                            className="ctos-research-request-button"
                            onClick={() =>
                              onOpenRequests(application)
                            }
                          >
                            <MessageCircle size={15} />
                            Requests
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : (
          <EmptyState
            title="No applications in the review queue"
            description="Applications awaiting review or additional information will appear here."
            icon={ClipboardList}
            actionLabel="View applications"
            onAction={() => onNavigate('New applications')}
          />
        )}
      </section>

      {/* Clinical governance */}
      <section className="ctos-research-governance">
        <span className="ctos-governance-icon">
          <ShieldCheck size={28} />
        </span>

        <div>
          <h3>Responsible clinical research</h3>

          <p>
            AI-assisted screening supports clinical review but
            does not determine final eligibility. Clinical
            decisions require authorized human review.
          </p>

          <div className="ctos-governance-labels">
            <span>
              <ShieldCheck size={14} />
              Trial-scoped access
            </span>

            <span>
              <Users size={14} />
              Human-led decisions
            </span>

            <span>
              <FlaskConical size={14} />
              Synthetic prototype data
            </span>
          </div>
        </div>
      </section>

    </div>
  );
}
