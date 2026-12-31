
import React from 'react';
import {
  ArrowRight,
  Inbox,
  AlertCircle,
  RefreshCw,
  Activity
} from 'lucide-react';

import '../../styles/dashboard-ui.css';

export function StatCard({
  title,
  value,
  icon: Icon = Activity,
  description,
  onClick,
  loading = false
}) {
  return (
    <article className="ctos-stat-card">
      <div className="ctos-stat-icon">
        <Icon size={22} aria-hidden="true" />
      </div>

      <span className="ctos-stat-label">{title}</span>

      <strong className="ctos-stat-value">
        {loading ? '—' : value ?? '—'}
      </strong>

      {description && (
        <p className="ctos-stat-description">
          {description}
        </p>
      )}

      {onClick && (
        <button
          type="button"
          className="ctos-text-action"
          onClick={onClick}
          aria-label={`View ${title}`}
        >
          View details
          <ArrowRight size={15} aria-hidden="true" />
        </button>
      )}
    </article>
  );
}

const STATUS_TONES = {
  verified: 'success',
  completed: 'success',
  approved: 'success',
  enrolled: 'success',

  pending: 'warning',
  pending_review: 'warning',
  pending_crc_review: 'warning',
  pending_human_review: 'warning',
  needs_more_information: 'warning',
  information_required: 'warning',
  awaiting_response: 'warning',
  unverified: 'warning',

  application_submitted: 'info',
  in_progress: 'info',
  active_follow_up: 'info',
  confirmed: 'info',
  under_review: 'info',

  rejected: 'danger',
  overdue: 'danger',
  screening_error: 'danger',

  cancelled: 'neutral',
  withdrawn: 'neutral',
  not_started: 'neutral',
  unknown: 'neutral'
};

export function StatusBadge({ status }) {
  const normalized = String(status || 'unknown')
    .trim()
    .toLowerCase()
    .replace(/\s+/g, '_');

  const tone = STATUS_TONES[normalized] || 'neutral';

  const label = normalized
    .replace(/_/g, ' ')
    .replace(/^./, char => char.toUpperCase());

  return (
    <span className={`ctos-status ctos-status-${tone}`}>
      <span className="ctos-status-dot" aria-hidden="true" />
      {label}
    </span>
  );
}

export function EmptyState({
  title = 'Nothing to display',
  description,
  icon: Icon = Inbox,
  actionLabel,
  onAction
}) {
  return (
    <div className="ctos-empty-state">
      <div className="ctos-empty-icon">
        <Icon size={28} aria-hidden="true" />
      </div>

      <h3>{title}</h3>

      {description && <p>{description}</p>}

      {actionLabel && onAction && (
        <button
          type="button"
          className="ctos-primary-action"
          onClick={onAction}
        >
          {actionLabel}
          <ArrowRight size={16} aria-hidden="true" />
        </button>
      )}
    </div>
  );
}

export function LoadingState({
  count = 3,
  label = 'Loading dashboard information'
}) {
  return (
    <div
      className="ctos-loading-grid"
      role="status"
      aria-label={label}
      aria-busy="true"
    >
      {Array.from({ length: count }, (_, index) => (
        <div
          className="ctos-skeleton-card"
          key={index}
          aria-hidden="true"
        >
          <div className="ctos-skeleton ctos-skeleton-icon" />
          <div className="ctos-skeleton ctos-skeleton-title" />
          <div className="ctos-skeleton ctos-skeleton-value" />
          <div className="ctos-skeleton ctos-skeleton-line" />
        </div>
      ))}
    </div>
  );
}

export function ErrorState({
  title = 'Unable to load information',
  description = 'Please try again.',
  onRetry
}) {
  return (
    <div className="ctos-error-state" role="alert">
      <AlertCircle size={28} aria-hidden="true" />

      <h3>{title}</h3>
      <p>{description}</p>

      {onRetry && (
        <button
          type="button"
          className="ctos-primary-action"
          onClick={onRetry}
        >
          <RefreshCw size={16} aria-hidden="true" />
          Try again
        </button>
      )}
    </div>
  );
}

export function SectionHeader({
  title,
  description,
  children
}) {
  return (
    <header className="ctos-section-header">
      <div>
        <h2>{title}</h2>
        {description && <p>{description}</p>}
      </div>

      {children && (
        <div className="ctos-section-actions">
          {children}
        </div>
      )}
    </header>
  );
}
