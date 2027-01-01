
import React, { useState } from 'react';

import {
  FlaskConical,
  UserRound,
  LogOut,
  Menu,
  X
} from 'lucide-react';

import {
  getNavigationForRole,
  getActiveNavigationPage
} from './navigation';

import '../styles/portal-layout.css';

export default function Sidebar({
  isPatient,
  user,
  patientId,
  page,
  onNavigate,
  onLogout
}) {
  const [expanded, setExpanded] = useState(false);

const groups = getNavigationForRole(user?.role);

const activePage = getActiveNavigationPage(page);
  function navigate(label) {
    setExpanded(false);
    onNavigate(label);
  }

  return (
    <aside
      className={`ctos-sidebar ${
        expanded ? 'ctos-sidebar-expanded' : ''
      }`}
      data-portal={isPatient ? 'patient' : 'research'}
    >
      <div className="ctos-sidebar-brand">
        <div className="ctos-brand-icon">
          <FlaskConical size={23} />
        </div>

        <div className="ctos-brand-copy">
          <strong>TrialOS</strong>
          <small>
            {isPatient
              ? 'Patient portal'
              : 'Research workspace'}
          </small>
        </div>

        <button
          type="button"
          className="ctos-mobile-toggle"
          onClick={() => setExpanded(value => !value)}
          aria-expanded={expanded}
          aria-controls="ctos-sidebar-navigation"
          aria-label={expanded ? 'Close menu' : 'Open menu'}
        >
          {expanded ? <X size={23} /> : <Menu size={23} />}
        </button>
      </div>

      <nav
        id="ctos-sidebar-navigation"
        className="ctos-sidebar-navigation"
        aria-label="Workspace navigation"
      >
        {groups.map(group => (
          <section
            className="ctos-nav-group"
            key={group.title}
          >
            <div className="ctos-nav-title">
              {group.title}
            </div>

            {group.items.map(([label, Icon]) => (
              <button
                type="button"
                key={label}
                className={`ctos-nav-link ${
                  activePage === label ? 'active' : ''
                }`}
                aria-current={
                  activePage === label ? 'page' : undefined
                }
                onClick={() => navigate(label)}
              >
                <Icon size={18} aria-hidden="true" />
                <span>{label}</span>
              </button>
            ))}
          </section>
        ))}
      </nav>

      <div className="ctos-sidebar-account">
        <div className="ctos-account-avatar">
          <UserRound size={20} />
        </div>

        <div className="ctos-account-info">
          <strong>
            {user?.full_name || user?.email || 'Account'}
          </strong>

          <small>
            {isPatient
              ? patientId || 'Patient'
              : user?.organization || 'Research team'}
          </small>
        </div>

        <button
          type="button"
          onClick={onLogout}
          className="ctos-logout-button"
          aria-label="Sign out"
          title="Sign out"
        >
          <LogOut size={19} />
        </button>
      </div>
    </aside>
  );
}
