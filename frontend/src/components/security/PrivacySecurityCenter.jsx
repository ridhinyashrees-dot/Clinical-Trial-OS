import React, { useEffect, useState } from 'react';

import {
  ShieldCheck,
  ShieldAlert,
  LockKeyhole,
  UserRound,
  FileCheck,
  Bot,
  History,
  KeyRound,
  Clock,
  Database,
  ArrowRight,
  CheckCircle2,
  Info,
  Users,
  FlaskConical,
  RefreshCw
} from 'lucide-react';

import '../../styles/privacy-security.css';

function SecurityStatus({ type = 'info', children }) {
  return (
    <span className={`ctos-security-status ctos-security-${type}`}>
      {type === 'available' ? (
        <CheckCircle2 size={13} />
      ) : type === 'planned' ? (
        <Clock size={13} />
      ) : (
        <Info size={13} />
      )}
      {children}
    </span>
  );
}

function SecurityItem({
  title,
  description,
  status,
  type = 'info'
}) {
  return (
    <div className="ctos-security-item">
      <div className="ctos-security-item-copy">
        <strong>{title}</strong>
        <p>{description}</p>
      </div>

      <SecurityStatus type={type}>
        {status}
      </SecurityStatus>
    </div>
  );
}

function SecurityPanel({
  icon: Icon,
  title,
  description,
  children
}) {
  return (
    <section className="ctos-security-panel">
      <div className="ctos-security-panel-heading">
        <div className="ctos-security-panel-icon">
          <Icon size={23} />
        </div>

        <div>
          <h2>{title}</h2>
          <p>{description}</p>
        </div>
      </div>

      <div className="ctos-security-panel-body">
        {children}
      </div>
    </section>
  );
}

function formatDate(value) {
  if (!value) return 'Not recorded';

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return 'Not available';
  }

  return date.toLocaleDateString('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric'
  });
}

const agents = [
  {
    number: '01',
    name: 'Trial Discovery Agent',
    description:
      'Identifies potentially relevant clinical trials.'
  },
  {
    number: '02',
    name: 'Eligibility Screening Agent',
    description:
      'Performs preliminary screening against trial criteria.'
  },
  {
    number: '03',
    name: 'Patient Communication Agent',
    description:
      'Collects information and explains screening results.'
  },
  {
    number: '04',
    name: 'Coordination Agent',
    description:
      'Supports document requests, appointments and follow-up tasks.'
  }
];

export default function PrivacySecurityCenter({
  user,
  token,
  api,
  onNavigate
}) {
  const [account, setAccount] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reload, setReload] = useState(0);

  const isPatient = user?.role === 'patient';
  const isResearch = user?.role === 'admin';

  useEffect(() => {
    let active = true;

    async function loadAccount() {
      setLoading(true);
      setError('');
      setAccount(null);

      try {
        const result = await api('/auth/settings', {
          token
        });

        if (active) {
          setAccount(result);
        }
      } catch {
        if (active) {
          setError(
            'Account information could not be loaded.'
          );
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    loadAccount();

    return () => {
      active = false;
    };
  }, [token, api, reload]);

  if (!isPatient && !isResearch) {
    return (
      <div className="ctos-security-error" role="alert">
        This workspace is not available for your role.
      </div>
    );
  }

  return (
    <div className="ctos-security-center">

      {/* Hero */}

      <section className="ctos-security-hero">
        <div className="ctos-security-hero-copy">
          <span className="ctos-security-eyebrow">
            <ShieldCheck size={17} />
            TRUST & TRANSPARENCY
          </span>

          <h1>Privacy & Security Centre</h1>

          <p>
            Understand how your account, clinical
            information and AI-assisted workflows
            are managed within TrialOS.
          </p>

          <button
            type="button"
            className="ctos-security-hero-button"
            onClick={() => onNavigate?.('Settings')}
          >
            <KeyRound size={17} />
            Manage account settings
            <ArrowRight size={17} />
          </button>
        </div>

        <div className="ctos-security-hero-visual">
          <ShieldCheck size={64} strokeWidth={1.4} />

          <strong>
            {isPatient
              ? 'Patient workspace'
              : 'Research workspace'}
          </strong>

          <small>Clinical research prototype</small>
        </div>
      </section>

      {/* Prototype notice */}

      <div className="ctos-security-notice">
        <ShieldAlert size={23} />

        <div>
          <strong>Prototype environment</strong>

          <p>
            TrialOS is currently a demonstration system.
            Use fictional patient information only.
            Production security and regulatory compliance
            have not been established.
          </p>
        </div>
      </div>

      {/* Account information */}

      <SecurityPanel
        icon={UserRound}
        title="Your account"
        description="Information retrieved from your account settings."
      >
        {loading ? (
          <div role="status">
            Loading account information...
          </div>
        ) : error ? (
          <div className="ctos-security-error" role="alert">
            <p>{error}</p>

            <button
              type="button"
              className="ctos-security-link"
              onClick={() => setReload(value => value + 1)}
            >
              <RefreshCw size={16} />
              Try again
            </button>
          </div>
        ) : account ? (
          <div className="ctos-security-account-grid">
            <div>
              <small>Account role</small>
              <strong>
                {account.role === 'patient'
                  ? 'Patient'
                  : account.role === 'admin'
                    ? 'Research administrator'
                    : 'Unknown'}
              </strong>
            </div>

            <div>
              <small>Account created</small>
              <strong>
                {formatDate(account.created_at)}
              </strong>
            </div>

            <div>
              <small>Last password change</small>
              <strong>
                {formatDate(account.password_changed_at)}
              </strong>
            </div>

            {isResearch && (
              <>
                <div>
                  <small>Organization</small>
                  <strong>
                    {account.organization || 'Not recorded'}
                  </strong>
                </div>

                <div>
                  <small>Authorization status</small>
                  <strong>
                    {account.authorization_status ||
                      'Not recorded'}
                  </strong>
                </div>
              </>
            )}
          </div>
        ) : (
          <p>Account information is unavailable.</p>
        )}
      </SecurityPanel>

      <div className="ctos-security-grid">

        {/* Account protection */}

        <SecurityPanel
          icon={LockKeyhole}
          title="Account protection"
          description="Current authentication capabilities."
        >
          <SecurityItem
            title="Password hashing"
            description="Passwords are processed using salted Scrypt hashing."
            status="Implemented"
            type="available"
          />

          <SecurityItem
            title="Signed authentication tokens"
            description="The current token implementation uses HMAC-SHA256 signatures."
            status="Implemented"
            type="available"
          />

          <SecurityItem
            title="Token expiration"
            description="Current authentication tokens have a 12-hour lifetime."
            status="Implemented"
            type="available"
          />

          <SecurityItem
            title="Multi-factor authentication"
            description="Additional identity verification has not been confirmed in this version."
            status="Not verified"
          />

          <SecurityItem
            title="Session management"
            description="Session history and immediate token revocation require further implementation."
            status="Planned"
            type="planned"
          />

          <button
            type="button"
            className="ctos-security-link"
            onClick={() => onNavigate?.('Settings')}
          >
            Manage password
            <ArrowRight size={16} />
          </button>
        </SecurityPanel>

        {/* Medical data privacy */}

        <SecurityPanel
          icon={Database}
          title="Medical data privacy"
          description="Clinical information and access boundaries."
        >
          {isPatient ? (
            <>
              <SecurityItem
                title="Personal medical records"
                description="Your medical records, medications and reports are associated with your patient account."
                status="Available"
                type="available"
              />

              <SecurityItem
                title="Patient information sharing"
                description="Review information before sharing it through clinical trial workflows."
                status="User guidance"
              />

              <SecurityItem
                title="Medical record verification"
                description="Patient-entered information must not be treated as independently verified clinical evidence."
                status="Review required"
              />

              <button
                type="button"
                className="ctos-security-link"
                onClick={() => onNavigate?.('Medical records')}
              >
                View medical records
                <ArrowRight size={16} />
              </button>
            </>
          ) : (
            <>
              <SecurityItem
                title="Trial-scoped access"
                description="Research administrator access is designed around authorized clinical trials."
                status="Implemented"
                type="available"
              />

              <SecurityItem
                title="Purpose-limited access"
                description="Use patient information only for authorized research and coordination activities."
                status="User guidance"
              />

              <SecurityItem
                title="Staff-specific permissions"
                description="Separate investigator, coordinator and organization administrator permissions require further development."
                status="Planned"
                type="planned"
              />

              <button
                type="button"
                className="ctos-security-link"
                onClick={() => onNavigate?.('Trial management')}
              >
                View assigned trials
                <ArrowRight size={16} />
              </button>
            </>
          )}
        </SecurityPanel>

        {/* Consent */}

        <SecurityPanel
          icon={FileCheck}
          title="Consent & permissions"
          description="Clinical participation and informed consent."
        >
          <SecurityItem
            title="Voluntary participation"
            description="Applying for a clinical trial does not establish informed consent or enrollment."
            status="Clinical principle"
          />

          <SecurityItem
            title="Clinical consent workflow"
            description="Consent documentation must be reviewed through the appropriate clinical workflow."
            status="Human review"
          />

          <SecurityItem
            title="Consent history"
            description="A dedicated, versioned consent and data-sharing permission centre is not yet available."
            status="Planned"
            type="planned"
          />

          <button
            type="button"
            className="ctos-security-link"
            onClick={() =>
              onNavigate?.(
                isPatient
                  ? 'My applications'
                  : 'Approved patients'
              )
            }
          >
            View participation workflow
            <ArrowRight size={16} />
          </button>
        </SecurityPanel>

        {/* Audit history */}

        <SecurityPanel
          icon={History}
          title="Data access history"
          description="Transparency and accountability."
        >
          <div className="ctos-security-empty">
            <History size={38} strokeWidth={1.5} />

            <h3>Access history is not available yet</h3>

            <p>
              A dedicated audit interface is planned
              to help authorized users review relevant
              account and information access events.
            </p>

            <SecurityStatus type="planned">
              Planned feature
            </SecurityStatus>
          </div>
        </SecurityPanel>

      </div>

      {/* AI transparency */}

      <SecurityPanel
        icon={Bot}
        title="AI transparency"
        description="Understand the responsibilities and limitations of the four-agent system."
      >
        <div className="ctos-security-agent-grid">
          {agents.map(agent => (
            <article
              className="ctos-security-agent"
              key={agent.number}
            >
              <span className="ctos-security-agent-number">
                AGENT {agent.number}
              </span>

              <h3>{agent.name}</h3>

              <p>{agent.description}</p>
            </article>
          ))}
        </div>

        <div className="ctos-security-ai-notice">
          <Users size={25} />

          <div>
            <strong>Human clinical oversight</strong>

            <p>
              AI-generated matching and screening
              results are preliminary. Final clinical
              eligibility and participation decisions
              remain with authorized human reviewers.
            </p>
          </div>
        </div>

        <div className="ctos-security-ai-notice">
          <Info size={25} />

          <div>
            <strong>AI data processing</strong>

            <p>
              Some AI-assisted workflows may use
              an external language model when enabled.
              Do not enter real patient identifiers
              or confidential medical information
              into this prototype.
            </p>
          </div>
        </div>
      </SecurityPanel>

      {/* Footer */}

      <footer className="ctos-security-footer">
        <FlaskConical size={18} />

        <span>
          TrialOS — Clinical research prototype.
          This page describes current capabilities
          and planned improvements, not a security
          certification.
        </span>
      </footer>

    </div>
  );
}