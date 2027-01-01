
import React from 'react';

import {
  RefreshCw,
  ChevronRight
} from 'lucide-react';

import NotificationBell from '../NotificationBell';

export default function PortalHeader({
  isPatient,
  page,
  token,
  api,
  onRefresh
}) {
  const title =
    ['patient', 'admin', 'Overview'].includes(page)
      ? 'Overview'
      : page === 'discover'
        ? 'Clinical trials'
        : page === 'chat'
          ? 'AI assistant'
          : page;

  return (
    <header className="ctos-portal-header">
      <div className="ctos-header-breadcrumb">
        <span>
          {isPatient
            ? 'Patient workspace'
            : 'Research workspace'}
        </span>

        <ChevronRight size={15} aria-hidden="true" />

        <strong>{title}</strong>
      </div>

      <div className="ctos-header-actions">
        <NotificationBell
          token={token}
          api={api}
        />

        <button
          type="button"
          className="ctos-refresh-button"
          onClick={onRefresh}
          aria-label="Refresh dashboard data"
        >
          <RefreshCw size={16} aria-hidden="true" />
          <span>Refresh</span>
        </button>
      </div>
    </header>
  );
}
