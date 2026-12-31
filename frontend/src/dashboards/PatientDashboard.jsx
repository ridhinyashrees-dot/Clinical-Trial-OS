
import React from 'react';

import {
  ArrowRight,
  FlaskConical,
  FileText,
  CalendarDays,
  ClipboardList,
  UserRound,
  HeartPulse,
  Bot,
  ShieldCheck,
  ChevronRight,
  Search,
  FolderOpen,
  MessageCircle
} from 'lucide-react';

import {
  StatCard,
  StatusBadge,
  EmptyState,
  SectionHeader,
  LoadingState
} from '../components/common/DashboardUI';

import '../styles/patient-dashboard.css';

export default function PatientDashboard({
  user,
  data = {},
  onNavigate,
  onOpenAssistant,
  onOpenRequests,
  chatLoading = false
}) {
  const patient = data.patient || {};

  const applications = Array.isArray(data.applications)
    ? data.applications
    : [];

  const documents = Array.isArray(data.documents)
    ? data.documents
    : [];

  const appointments = Array.isArray(data.appointments)
    ? data.appointments
    : [];

  const patientName =
    patient.full_name ||
    user?.full_name ||
    'Patient';

  const ready = Boolean(data.patient);

  const actions = [
    {
      title: 'Review your health profile',
      description: 'Keep your personal and health information updated.',
      icon: UserRound,
      page: 'Profile'
    },
    {
      title: 'Explore clinical trials',
      description: 'Discover potential research opportunities.',
      icon: Search,
      page: 'Clinical trials'
    },
    {
      title: 'Manage medical records',
      description: 'Review your saved medical information.',
      icon: HeartPulse,
      page: 'Medical records'
    },
    {
      title: 'Check care requests',
      description: 'Review requests from your research team.',
      icon: ClipboardList,
      action: onOpenRequests
    }
  ];

  const journey = [
    {
      title: 'Trial discovery',
      description: 'Explore potential clinical trials.'
    },
    {
      title: 'Preliminary screening',
      description: 'Understand possible matching criteria.'
    },
    {
      title: 'Application and review',
      description: 'Research professionals review your application.'
    },
    {
      title: 'Consent and enrollment',
      description: 'Complete the required approved procedures.'
    },
    {
      title: 'Follow-up',
      description: 'Coordinate visits and ongoing participation.'
    }
  ];

  return (
    <div className="ctos-patient-dashboard">

      {/* Welcome section */}
      <section className="ctos-patient-hero">
        <div className="ctos-hero-content">
          <span className="ctos-hero-eyebrow">
            <HeartPulse size={17} />
            YOUR RESEARCH JOURNEY
          </span>

          <h1>Welcome, {patientName}</h1>

          <p>
            Manage your health information, discover clinical
            trials and stay connected with your research team.
          </p>

          <button
            type="button"
            className="ctos-hero-button"
            onClick={() => onNavigate('Clinical trials')}
          >
            Explore clinical trials
            <ArrowRight size={18} />
          </button>
        </div>

        <div className="ctos-hero-identity">
          <div className="ctos-hero-avatar">
            <UserRound size={34} />
          </div>

          <small>PATIENT ID</small>
          <strong>{patient.patient_id || '—'}</strong>

          <button
            type="button"
            onClick={() => onNavigate('Profile')}
          >
            View profile
            <ChevronRight size={15} />
          </button>
        </div>
      </section>

      {/* Dashboard statistics */}
      {ready ? (
        <section className="ctos-patient-stats">
          <StatCard
            title="Applications"
            value={applications.length}
            icon={FlaskConical}
            description="Your submitted trial applications"
            onClick={() => onNavigate('My applications')}
          />

          <StatCard
            title="Documents"
            value={documents.length}
            icon={FileText}
            description="Trial document records"
            onClick={() => onNavigate('Documents')}
          />

          <StatCard
            title="Appointments"
            value={appointments.length}
            icon={CalendarDays}
            description="Your appointment records"
            onClick={() => onNavigate('Appointments')}
          />

          <StatCard
            title="Care requests"
            value="View"
            icon={ClipboardList}
            description="Requests from your research team"
            onClick={onOpenRequests}
          />
        </section>
      ) : (
        <LoadingState count={4} />
      )}

      <div className="ctos-patient-two-column">

        {/* Quick actions */}
        <section className="ctos-patient-panel">
          <SectionHeader
            title="Your next steps"
            description="Useful actions for managing your research journey."
          />

          <div className="ctos-patient-actions">
            {actions.map(action => {
              const Icon = action.icon;

              return (
                <button
                  type="button"
                  className="ctos-patient-action"
                  key={action.title}
                  onClick={() => {
                    if (action.action) {
                      action.action();
                    } else {
                      onNavigate(action.page);
                    }
                  }}
                >
                  <span className="ctos-action-icon">
                    <Icon size={21} />
                  </span>

                  <span className="ctos-action-copy">
                    <strong>{action.title}</strong>
                    <small>{action.description}</small>
                  </span>

                  <ChevronRight size={18} />
                </button>
              );
            })}
          </div>
        </section>

        {/* Journey guide */}
        <section className="ctos-patient-panel">
          <SectionHeader
            title="Clinical trial journey"
            description="Understand the typical participation process."
          />

          <div className="ctos-journey">
            {journey.map((step, index) => (
              <div
                className="ctos-journey-step"
                key={step.title}
              >
                <span className="ctos-journey-number">
                  {index + 1}
                </span>

                <div>
                  <strong>{step.title}</strong>
                  <p>{step.description}</p>
                </div>
              </div>
            ))}
          </div>

          <p className="ctos-journey-note">
            This is a general guide, not your individual
            enrollment status.
          </p>
        </section>
      </div>

      {/* AI assistant */}
      <section className="ctos-patient-assistant">
        <div className="ctos-assistant-symbol">
          <Bot size={34} />
        </div>

        <div className="ctos-assistant-copy">
          <span>YOUR AI ASSISTANT</span>

          <h2>Need help with your clinical trial journey?</h2>

          <p>
            Ask questions, understand preliminary screening
            information and receive guidance about next steps.
          </p>
        </div>

        <button
          type="button"
          onClick={onOpenAssistant}
          disabled={chatLoading}
        >
          <MessageCircle size={18} />
          {chatLoading ? 'Opening...' : 'Open AI assistant'}
          <ArrowRight size={17} />
        </button>
      </section>

      {/* Recent applications */}
      <section className="ctos-patient-panel">
        <SectionHeader
          title="Recent applications"
          description="Track your submitted clinical trial applications."
        >
          <button
            type="button"
            className="ctos-text-action"
            onClick={() => onNavigate('My applications')}
          >
            View all
            <ArrowRight size={16} />
          </button>
        </SectionHeader>

        {!ready ? (
          <LoadingState count={1} />
        ) : applications.length ? (
          <div className="ctos-patient-records">
            {applications.slice(0, 5).map(application => (
              <article
                className="ctos-patient-record"
                key={application.application_id}
              >
                <span className="ctos-action-icon">
                  <FlaskConical size={21} />
                </span>

                <div className="ctos-record-copy">
                  <strong>
                    {application.trial_title ||
                      application.trial_id}
                  </strong>

                  <small>
                    {application.application_id}
                  </small>
                </div>

                <StatusBadge status={application.status} />

                <button
                  type="button"
                  className="ctos-record-button"
                  onClick={() => onNavigate('My applications')}
                >
                  View
                  <ChevronRight size={15} />
                </button>
              </article>
            ))}
          </div>
        ) : (
          <EmptyState
            title="No applications yet"
            description="Explore the trial dataset to discover potential research opportunities."
            icon={FlaskConical}
            actionLabel="Explore trials"
            onAction={() => onNavigate('Clinical trials')}
          />
        )}
      </section>

      {/* Recent documents */}
      <section className="ctos-patient-panel">
        <SectionHeader
          title="Recent documents"
          description="Review your clinical trial document records."
        >
          <button
            type="button"
            className="ctos-text-action"
            onClick={() => onNavigate('Documents')}
          >
            View all
            <ArrowRight size={16} />
          </button>
        </SectionHeader>

        {!ready ? (
          <LoadingState count={1} />
        ) : documents.length ? (
          <div className="ctos-patient-records">
            {documents.slice(0, 5).map(document => (
              <article
                className="ctos-patient-record"
                key={document.document_id}
              >
                <span className="ctos-action-icon">
                  <FileText size={21} />
                </span>

                <div className="ctos-record-copy">
                  <strong>
                    {document.document_name || 'Document'}
                  </strong>

                  <small>
                    {document.filename || 'Trial document record'}
                  </small>
                </div>

                <StatusBadge status={document.status} />
              </article>
            ))}
          </div>
        ) : (
          <EmptyState
            title="No documents yet"
            description="Your clinical trial documents will appear here."
            icon={FolderOpen}
            actionLabel="Manage documents"
            onAction={() => onNavigate('Documents')}
          />
        )}
      </section>

      {/* Clinical safety notice */}
      <section className="ctos-patient-safety">
        <ShieldCheck size={25} />

        <div>
          <strong>Human-led clinical decisions</strong>

          <p>
            AI screening is preliminary. Final eligibility and
            enrollment decisions require authorized human review.
            Bundled trial listings are synthetic prototype data.
          </p>
        </div>
      </section>

    </div>
  );
}
