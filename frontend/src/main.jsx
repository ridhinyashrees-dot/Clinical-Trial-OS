import React, {
  Component,
  useEffect,
  useState,
  useRef,
  lazy,
  Suspense
} from 'react';
import { createRoot } from 'react-dom/client';
import {
  Activity,
  ArrowRight,
  CheckCircle,
  FlaskConical,
  MessageCircle,
  ShieldCheck,
  Users
} from 'lucide-react';
import './styles/tokens.css';
import { canNavigate } from './layouts/navigation';
import './style.css';
import Sidebar from './layouts/Sidebar';
import PortalHeader from './layouts/PortalHeader';
import NotificationBell from './NotificationBell';

const PrivacySecurityCenter = lazy(() => import('./components/security/PrivacySecurityCenter'));
const PatientDashboard = lazy(() => import('./dashboards/PatientDashboard'));
const ResearchDashboard = lazy(() => import('./dashboards/ResearchDashboard'));
const ClinicalOperationsCenter = lazy(() => import('./dashboards/ClinicalOperationsCenter'));
const AdminRequestAssistant = lazy(() => import('./AdminRequestAssistant'));
const PatientRequestAssistant = lazy(() => import('./PatientRequestAssistant'));
const PatientProfile = lazy(() => import('./PatientProfile'));
const MedicalRecords = lazy(() => import('./MedicalRecords'));
const ScansReports = lazy(() => import('./ScansReports'));
const Medications = lazy(() => import('./Medications'));
const Appointments = lazy(() => import('./Appointments'));
const TrialDocuments = lazy(() => import('./TrialDocuments'));
const TrialApplications = lazy(() => import('./TrialApplications'));
const PatientManagement = lazy(() => import('./PatientManagement'));
const TrialManagement = lazy(() => import('./TrialManagement'));
const ApprovedPatients = lazy(() => import('./ApprovedPatients'));
const FollowUpTasks = lazy(() => import('./FollowUpTasks'));
const PatientCommunication = lazy(() => import('./PatientCommunication'));
const AccountSettings = lazy(() => import('./AccountSettings'));

function PageLoading() {
  return (
    <div role="status" aria-busy="true" style={{ minHeight: '240px', display: 'grid', placeItems: 'center', padding: '24px' }}>
      <div style={{ textAlign: 'center' }}>
        <FlaskConical size={36} color="#0f766e" />
        <h3>Loading workspace</h3>
        <p>Preparing your clinical workspace...</p>
      </div>
    </div>
  );
}

const API = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';

async function api(path, { token, ...options } = {}) {
  const r = await fetch(API + path, {
    ...options,
    headers: {
      ...(options.body instanceof FormData
        ? {}
        : { 'Content-Type': 'application/json' }),
      ...(token ? { Authorization: `Bearer ${token}` } : {})
    }
  });

  let d = {};
  try {
    d = await r.json();
  } catch {}

  if (!r.ok) {
    throw Error(d.detail || `Request failed (${r.status})`);
  }

  return d;
}


function App() {
  const [token, setToken] = useState(localStorage.getItem('ctos-token') || '');
  const [user, setUser] = useState(null);
  const [page, setPage] = useState('home');
  const [role, setRole] = useState('patient');
  const [data, setData] = useState({});
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [busy, setBusy] = useState(false);
  const [disease, setDisease] = useState('');
  const [trials, setTrials] = useState([]);
  const [hasSearched, setHasSearched] = useState(false);
  const [conv, setConv] = useState(null);
  const [messages, setMessages] = useState([]);
  const [message, setMessage] = useState('');
  const [chatLoading, setChatLoading] = useState(false);
  const [sending, setSending] = useState(false);
  const [screeningSyncing, setScreeningSyncing] =
  useState(false);
  const [sessionStart, setSessionStart] = useState(0);
const [showHistory, setShowHistory] = useState(false);
const chatBoxRef = useRef(null);
const [selectedRequestApplication, setSelectedRequestApplication] =
  useState(null);
const [showPatientRequests, setShowPatientRequests] =
  useState(false);
const isGeneralChat =
  user?.role === 'patient' &&
  conv?.trial_id === 'GENERAL';

const visibleMessages =
  isGeneralChat && !showHistory
    ? messages.slice(sessionStart)
    : messages;

useEffect(() => {
  const box = chatBoxRef.current;

  if (page === 'chat' && box) {
    box.scrollTop = showHistory ? 0 : box.scrollHeight;
  }
}, [messages, page, showHistory, chatLoading]);
  useEffect(() => {
    if (token) {
      api('/auth/me', { token })
        .then(u => {
          setUser(u);
          setPage(u.role);
        })
        .catch(() => {
          localStorage.removeItem('ctos-token');
          setToken('');
        });
    }
  }, []);

  async function refresh() {
    if (!user) return;

    try {
      setData(
        await api(
          user.role === 'patient'
            ? '/patient/dashboard'
            : '/admin/dashboard',
          { token }
        )
      );
    } catch (e) {
      setError(e.message);
    }
  }

  useEffect(() => {
    refresh();
  }, [user]);

  async function submitAuth(e) {
    e.preventDefault();
    setError('');
    setBusy(true);

    try {
      const v = Object.fromEntries(new FormData(e.currentTarget));

      if (page === 'register') {
        const body =
          role === 'patient'
            ? {
                full_name: v.full_name,
                email: v.email,
                password: v.password,
                age: +v.age,
                gender: v.gender || null,
                phone: v.phone
              }
            : {
                full_name: v.full_name,
                email: v.email,
                password: v.password,
                organization: v.organization,
                designation: v.designation
              };

        const r = await api(`/auth/register/${role}`, {
          method: 'POST',
          body: JSON.stringify(body)
        });

        setSuccess(
          role === 'admin'
            ? `Registration received. Authorization status: ${r.authorization_status}.`
            : `Registration complete. Your Patient ID is ${r.patient_id}. Please log in.`
        );

        setPage('login');
      } else {
        const r = await api('/auth/login', {
          method: 'POST',
          body: JSON.stringify({
            email: v.email,
            password: v.password,
            role
          })
        });

        localStorage.setItem('ctos-token', r.access_token);
        setToken(r.access_token);

        const u = await api('/auth/me', { token: r.access_token });

        setUser(u);
        setPage(u.role);
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

function logout() {
  api('/auth/logout', {
    token,
    method: 'POST'
  }).catch(() => {});

  localStorage.removeItem('ctos-token');

  setToken('');
  setUser(null);
  setData({});
  setConv(null);
  setMessages([]);
  setMessage('');
  setTrials([]);
  setDisease('');
  setHasSearched(false);
  setError('');
  setSuccess('');
  setChatLoading(false);
  setSending(false);
  setSelectedRequestApplication(null);
  setShowPatientRequests(false);
  setSessionStart(0);
  setShowHistory(false);
  setPage('home');
}

  // Agent 1 + Agent 2 trial discovery request
  async function discover(e) {
    e.preventDefault();

    const query = disease.trim();

    if (!query) {
      setError('Enter a disease or condition to search.');
      return;
    }

    setError('');
    setSuccess('');
    setBusy(true);
    setHasSearched(false);
    setTrials([]);

    try {
      const r = await api(
        `/patient/trials?disease=${encodeURIComponent(query)}`,
        { token }
      );

      const reports = Array.isArray(r?.reports) ? r.reports : [];

      setTrials(reports);
      setHasSearched(true);
      setPage('discover');
    } catch (err) {
      setError(err.message || 'Unable to search trials. Please try again.');
      setTrials([]);
      setHasSearched(false);
    } finally {
      setBusy(false);
    }
  }

  async function apply(id) {
    try {
      await api('/patient/applications', {
        token,
        method: 'POST',
        body: JSON.stringify({ trial_id: id })
      });

      setSuccess(
        `Application submitted for ${id}. Awaiting human CRC review.`
      );

      refresh();
    } catch (e) {
      setError(e.message);
    }
  }
async function openChat(patient, trial) {
  if (!user || chatLoading || sending) return;

  if (user.role === 'admin' && (!patient || !trial || trial === 'GENERAL')) {
    setError('Please select a patient and trial from Applications for review.');
    return;
  }

  setError('');
  setSuccess('');
  setChatLoading(true);
setConv(null);
setMessages([]);
setMessage('');
setSessionStart(0);
setShowHistory(false);
setPage('chat');

  try {
    const c =
      user.role === 'patient'
        ? await api('/patient/conversations', {
            token,
            method: 'POST',
            body: JSON.stringify({
              trial_id: trial || 'GENERAL'
            })
          })
        : await api(`/admin/patients/${patient}/conversations`, {
            token,
            method: 'POST',
            body: JSON.stringify({
              trial_id: trial
            })
          });

    if (!c.conversation_id) {
      throw new Error('Conversation ID was not received.');
    }

    const full = await api(
      `/conversations/${c.conversation_id}`,
      { token }
    );

const savedMessages = Array.isArray(full.messages)
  ? full.messages
  : [];

setConv(c);
setMessages(savedMessages);

if (user.role === 'patient' && trial === 'GENERAL') {
  setSessionStart(savedMessages.length);
  setShowHistory(false);
} else {
  setSessionStart(0);
  setShowHistory(true);
}

  } catch (e) {
    setError(e.message || 'Unable to open conversation.');
  } finally {
    setChatLoading(false);
  }
}

async function send() {
  const text = message.trim();

  if (!text || sending || chatLoading) return;

  if (!conv?.conversation_id) {
    setError('Conversation is not ready. Please reopen the AI assistant.');
    return;
  }

  setError('');
  setSending(true);

  try {
    await api(
      `/conversations/${conv.conversation_id}/messages`,
      {
        token,
        method: 'POST',
        body: JSON.stringify({
          message: text
        })
      }
    );

    setMessage('');

    const c = await api(
      `/conversations/${conv.conversation_id}`,
      { token }
    );

    setMessages(c.messages || []);

  } catch (e) {
    setError(e.message || 'Unable to send message.');
  } finally {
    setSending(false);
  }
}

async function synchronizeScreening() {
  if (screeningSyncing || sending || chatLoading) {
    return;
  }

  if (!conv?.conversation_id) {
    setError('Please open the AI assistant first.');
    return;
  }

  if (conv.trial_id !== 'GENERAL') {
    setError('Open your general AI assistant conversation.');
    return;
  }

  const confirmed = window.confirm(
    'Share your collected medical screening details ' +
    'with the screening system?\n\n' +
    'Your preliminary screening results may be ' +
    'shared with authorized research teams for your ' +
    'pending applications.\n\n' +
    'Your private chat history will not be shared. ' +
    'Final clinical decisions require human review.'
  );

  if (!confirmed) return;

  setScreeningSyncing(true);
  setError('');

  try {
    const result = await api(
      '/patient/screening/synchronize',
      {
        token,
        method: 'POST',
        body: JSON.stringify({
          conversation_id: conv.conversation_id,
          confirm: true
        })
      }
    );

    window.alert(
      'Screening information saved successfully.\n\n' +
      'Applications updated: ' +
      result.updated_applications +
      '\n\nFinal decisions require human review.'
    );

    await refresh();

  } catch (err) {
    setError(
      err.message ||
      'Unable to synchronize screening information.'
    );
  } finally {
    setScreeningSyncing(false);
  }
}

  async function upload(e, trial) {
    e.preventDefault();

    const form = new FormData(e.currentTarget);

    try {
      await api(
        `/patient/documents?trial_id=${encodeURIComponent(trial)}&document_name=${encodeURIComponent(form.get('document_name'))}`,
        {
          token,
          method: 'POST',
          body: form
        }
      );

      setSuccess(
        'Document metadata saved. Review status is visible below.'
      );

      refresh();
    } catch (err) {
      setError(err.message);
    }
  }

  async function review(id, decision) {
    try {
      await api(`/admin/applications/${id}/review`, {
        token,
        method: 'POST',
        body: JSON.stringify({ decision })
      });

      refresh();
    } catch (e) {
      setError(e.message);
    }
  }

  // Landing page and authentication
  if (!user && ['home', 'login', 'register'].includes(page)) {
    return (
      <main className="landing">
        <header className="landing-nav">
          <a className="brand">
            <span className="brand-mark">
              <FlaskConical />
            </span>
            <b>Clinical-Trial-OS</b>
          </a>

          <div>
            <button
              className="link-button"
              onClick={() => {
                setRole('patient');
                setPage('login');
              }}
            >
              Patient login
            </button>

            <button
              className="outline-button"
              onClick={() => {
                setRole('admin');
                setPage('login');
              }}
            >
              Administrator login
            </button>
          </div>
        </header>

        {page === 'home' ? (
          <>
            <section className="hero">
              <div className="hero-copy">
                <span className="badge">
                  A clearer path to clinical research
                </span>

                <h1>
                  Clinical trials,
                  <br />
                  <em>coordinated with care.</em>
                </h1>

                <p>
                  Discover research opportunities, understand preliminary
                  screening, and stay connected with your clinical research
                  team.
                </p>

                <div className="hero-actions">
                  <button
                    onClick={() => {
                      setRole('patient');
                      setPage('register');
                    }}
                  >
                    Create patient account <ArrowRight size={17} />
                  </button>

                  <button
                    className="outline-button"
                    onClick={() => {
                      setRole('admin');
                      setPage('register');
                    }}
                  >
                    Register as administrator
                  </button>
                </div>

                <small className="synthetic-note">
                  <ShieldCheck size={15} />
                  Trial listings are synthetic demonstrations.
                </small>
              </div>

              <div className="hero-art">
                <div className="orbit orbit-one" />
                <div className="orbit orbit-two" />

                <div className="assistant">
                  <MessageCircle size={54} />
                  <i />
                </div>

                <div className="float-card card-a">
                  <FlaskConical /> Trial discovery <b>Agent 1</b>
                </div>

                <div className="float-card card-b">
                  <CheckCircle /> Human-led review
                </div>

                <div className="art-caption">
                  Your research journey, supported at every step.
                </div>
              </div>
            </section>

            <section className="feature-section">
              <div className="section-intro">
                <span className="eyebrow">ONE CONNECTED WORKFLOW</span>
                <h2>Four agents. One thoughtful experience.</h2>
                <p>
                  Existing Clinical-Trial-OS agents support the workflow
                  behind the scenes.
                </p>
              </div>

              <div className="feature-grid">
                {[
                  [
                    FlaskConical,
                    'Intelligent discovery',
                    'Find potentially relevant trial listings.'
                  ],
                  [
                    Activity,
                    'Preliminary screening',
                    'Review criteria and missing information, not a final eligibility decision.'
                  ],
                  [
                    MessageCircle,
                    'Patient communication',
                    'Agent 3 helps collect information and explain results.'
                  ],
                  [
                    Users,
                    'Trial coordination',
                    'Agent 4 supports administrative follow-up after CRC approval.'
                  ]
                ].map(([Icon, title, body], i) => (
                  <article className="feature-card" key={title}>
                    <span className={`feature-icon tint-${i}`}>
                      <Icon />
                    </span>
                    <small>AGENT 0{i + 1}</small>
                    <h3>{title}</h3>
                    <p>{body}</p>
                  </article>
                ))}
              </div>
            </section>

            <footer className="landing-footer">
              <b>Clinical-Trial-OS</b>
              <span>
                Built to connect patients and research teams with clarity.
              </span>
              <span>Prototype · Synthetic trial listings</span>
            </footer>
          </>
        ) : (
          <section className="auth-layout">
            <div className="auth-aside">
              <span className="badge">SECURE WORKSPACE</span>

              <h1>
                {page === 'register'
                  ? 'Start your account'
                  : 'Welcome back'}
              </h1>

              <p>
                {role === 'patient'
                  ? 'Manage your trial applications and communicate with your research team.'
                  : 'Access your authorized trial workspace. Administrator accounts require authorization.'}
              </p>
            </div>

            <form className="auth-card" onSubmit={submitAuth}>
              <div className="role-switch">
                <button
                  type="button"
                  className={role === 'patient' ? 'selected' : ''}
                  onClick={() => setRole('patient')}
                >
                  Patient
                </button>

                <button
                  type="button"
                  className={role === 'admin' ? 'selected' : ''}
                  onClick={() => setRole('admin')}
                >
                  Trial administrator
                </button>
              </div>

              <h2>
                {page === 'register' ? 'Create an account' : 'Sign in'}
              </h2>

              {page === 'register' ? (
                <>
                  <label>
                    Full name
                    <input
                      name="full_name"
                      autoComplete="name"
                      required
                    />
                  </label>

                  {role === 'patient' ? (
                    <>
                      <label>
                        Age
                        <input
                          name="age"
                          type="number"
                          min="1"
                          max="120"
                          required
                        />
                      </label>

                      <label>
                        Gender <span>(optional)</span>
                        <input name="gender" />
                      </label>

                      <label>
                        Phone
                        <input
                          name="phone"
                          type="tel"
                          required
                        />
                      </label>
                    </>
                  ) : (
                    <>
                      <label>
                        Hospital or organization
                        <input name="organization" required />
                      </label>

                      <label>
                        Designation
                        <input name="designation" required />
                      </label>
                    </>
                  )}
                </>
              ) : null}

              <label>
                Email
                <input
                  name="email"
                  type="email"
                  autoComplete="email"
                  required
                />
              </label>

              <label>
                Password
                <input
                  name="password"
                  type="password"
                  minLength="10"
                  autoComplete={
                    page === 'login'
                      ? 'current-password'
                      : 'new-password'
                  }
                  required
                />
              </label>

              <button className="primary-button" disabled={busy}>
                {busy
                  ? 'Please wait…'
                  : page === 'register'
                    ? 'Create account'
                    : 'Sign in'}
              </button>

              <button
                className="link-button"
                type="button"
                onClick={() =>
                  setPage(page === 'login' ? 'register' : 'login')
                }
              >
                {page === 'login'
                  ? 'New here? Create an account'
                  : 'Already registered? Sign in'}
              </button>
            </form>
          </section>
        )}

        {(error || success) && (
          <div className={error ? 'toast error' : 'toast success'}>
            {error || success}
            <button
              onClick={() => {
                setError('');
                setSuccess('');
              }}
            >
              ×
            </button>
          </div>
        )}
      </main>
    );
  }

  const isPatient = user.role === 'patient';
function handleNavigation(label) {
  setError('');
  setSuccess('');

  if (!canNavigate(user?.role, label)) {
    setError(
      'This page is not available for your current role.'
    );
    return;
  }

  if (label === 'Overview') {
    setPage(isPatient ? 'patient' : 'admin');
    refresh();
    return;
  }

  if (label === 'AI assistant') {
    if (page === 'chat') return;

    if (isPatient) {
      openChat(null, 'GENERAL');
    } else {
      setPage('New applications');

      setSuccess(
        'Select a patient application to access the research assistant.'
      );
    }

    return;
  }

  if (label === 'Clinical trials') {
    if (page === 'discover') return;

    setTrials([]);
    setHasSearched(false);
    setPage('discover');
    return;
  }

  if (page === label) return;

  setPage(label);
}

// Patient-specific and administrator conversation screen
if (page === 'chat') {
  return (
    <div
      className="portal ctos-portal"
      data-portal={isPatient ? 'patient' : 'research'}
    >
      <Sidebar
        isPatient={isPatient}
        user={user}
        patientId={data.patient?.patient_id}
        page={page}
        onNavigate={handleNavigation}
        onLogout={logout}
      />

      <main className="portal-main">
        <PortalHeader
          isPatient={isPatient}
          page={page}
          token={token}
          api={api}
          onRefresh={refresh}
        />
          
<section className="chat-panel">
  <div
    className="chat-heading"
    style={{ flexWrap: 'wrap', gap: '12px' }}
  >
    <span className="assistant small">
      <MessageCircle />
    </span>

    <div style={{ flex: 1 }}>
      <b>Clinical-Trial-OS Assistant</b>

      <small>
        {isPatient && conv?.trial_id === 'GENERAL'
          ? 'Private AI assistant · Preliminary screening'
          : 'Messages are linked to this patient and trial'}
      </small>
    </div>

    {isPatient && conv?.trial_id === 'GENERAL' && (
      <button
        type="button"
        onClick={synchronizeScreening}
        disabled={
          screeningSyncing ||
          sending ||
          chatLoading ||
          !conv?.conversation_id
        }
        style={{
          background: '#0f766e',
          color: '#ffffff',
          border: 'none',
          borderRadius: '10px',
          padding: '10px 16px',
          fontWeight: 600,
          cursor: screeningSyncing || sending || chatLoading
            ? 'not-allowed'
            : 'pointer',
          opacity: screeningSyncing || sending || chatLoading
            ? 0.6
            : 1
        }}
      >
        {screeningSyncing
          ? 'Synchronizing...'
          : 'Share screening information'}
      </button>
    )}
  </div>

            {isGeneralChat && sessionStart > 0 && (
  <div
    style={{
      display: 'flex',
      justifyContent: 'flex-end',
      padding: '12px 24px',
      background: '#ffffff',
    }}
  >
    <button
      type="button"
      onClick={() => setShowHistory(prev => !prev)}
      style={{
        background: '#eef2ff',
        color: '#4f46e5',
        border: '1px solid #c7d2fe',
        padding: '10px 18px',
        borderRadius: '12px',
        cursor: 'pointer',
        fontSize: '14px',
        fontWeight: 600,
      }}
    >
      {showHistory ? '← Current chat' : 'View chat history'}
    </button>
  </div>
)}

<div className="chat-messages" ref={chatBoxRef}>
  {chatLoading ? (
    <div className="empty-state">
      Connecting to your assistant...
    </div>
  ) : visibleMessages.length > 0 ? (
    visibleMessages.map(m => (
      <article
        key={m.message_id}
        className={`message ${
          m.sender_role === 'patient' ? 'mine' : ''
        }`}
      >
        <small>
          {m.sender_role === 'patient'
            ? user.role === 'patient'
              ? 'You'
              : 'Patient'
            : m.sender_role === 'agent3'
              ? 'Clinical AI Assistant'
              : 'Research Coordinator'}
        </small>

        <p
          style={{
            whiteSpace: 'pre-wrap',
            overflowWrap: 'anywhere',
            lineHeight: '1.8',
            fontSize: '15px',
          }}
        >
          {m.text}
        </p>

        <time>
          {m.created_at &&
            new Date(m.created_at).toLocaleTimeString('en-IN', {
              hour: '2-digit',
              minute: '2-digit',
              hour12: true,
            })}
        </time>
      </article>
    ))
  ) : isGeneralChat ? (
    <div
      style={{
        textAlign: 'center',
        padding: '36px 20px',
        maxWidth: '650px',
        margin: 'auto',
      }}
    >
      <div
        style={{
          width: '72px',
          height: '72px',
          margin: '0 auto 20px',
          borderRadius: '24px',
          background: 'linear-gradient(135deg,#4f46e5,#06b6d4)',
          display: 'grid',
          placeItems: 'center',
          color: 'white',
        }}
      >
        <MessageCircle size={34} />
      </div>

      <h2
        style={{
          color: '#172554',
          fontSize: '28px',
          marginBottom: '10px',
        }}
      >
        Hello, {data.patient?.full_name?.split(' ')[0] || 'there'}! 👋
      </h2>

      <p style={{ color: '#64748b', lineHeight: 1.7 }}>
        I'm your clinical trial assistant.
        How can I help you today?
      </p>

      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))',
          gap: '12px',
          marginTop: '25px',
        }}
      >
        {[
          {
            title: '🔍 Find clinical trials',
            text: 'I want to find clinical trials for my condition.',
          },
          {
            title: '📋 Explore trial details',
            text: 'Can you explain my previous trial matches?',
          },
          {
            title: '💬 Continue screening',
            text: 'I want to continue my previous screening.',
          },
          {
            title: '🩺 Update health details',
            text: 'I want to update my health information.',
          },
        ].map(item => (
          <button
            key={item.title}
            type="button"
            onClick={() => setMessage(item.text)}
            style={{
              padding: '18px',
              background: '#f0f9ff',
              color: '#164e63',
              border: '1px solid #bae6fd',
              borderRadius: '15px',
              fontWeight: 600,
              cursor: 'pointer',
              fontSize: '14px',
            }}
          >
            {item.title}
          </button>
        ))}
      </div>

      <p
        style={{
          marginTop: '24px',
          fontSize: '12px',
          color: '#64748b',
        }}
      >
        Synthetic trial data · Preliminary screening only.
        Final eligibility requires clinical review.
      </p>
    </div>
  ) : (
    <div className="empty-state">
      Start a conversation with your research team.
    </div>
  )}

  {sending && (
    <div
      style={{
        padding: '16px',
        color: '#0891b2',
        fontWeight: 500,
      }}
    >
      {isGeneralChat
        ? 'AI Assistant is thinking...'
        : 'Sending message...'}
    </div>
  )}
</div>
            {error && (
  <div className="toast error inline" role="alert">
    {error}
    <button onClick={() => setError('')}>
      ×
    </button>
  </div>
)}

{chatLoading && (
  <div className="empty-state" role="status">
    Opening your conversation...
  </div>
)}

{sending && (
  <div className="empty-state" role="status">
    {user.role === 'patient'
      ? 'AI Assistant is processing your message...'
      : 'Sending your message...'}
  </div>
)}

<div className="chat-compose">
  <input
    value={message}
    onChange={e => setMessage(e.target.value)}
    placeholder={
      chatLoading
        ? 'Loading conversation...'
        : 'Write a message...'
    }
    disabled={chatLoading || sending || !conv}
    onKeyDown={e => {
      if (e.key === 'Enter') {
        e.preventDefault();
        send();
      }
    }}
  />

  <button
    onClick={send}
    disabled={
      chatLoading ||
      sending ||
      !conv ||
      !message.trim()
    }
  >
    {sending ? 'Please wait...' : 'Send'}
    <ArrowRight size={16} />
  </button>
</div>
          </section>
        </main>
      </div>
    );
  }

// Separate Clinical Trials discovery screen
if (page === 'discover') {
  return (
    <div
      className="portal ctos-portal"
      data-portal={isPatient ? 'patient' : 'research'}
    >
      <Sidebar
        isPatient={isPatient}
        user={user}
        patientId={data.patient?.patient_id}
        page={page}
        onNavigate={handleNavigation}
        onLogout={logout}
      />

      <main className="portal-main">
        <PortalHeader
          isPatient={isPatient}
          page={page}
          token={token}
          api={api}
          onRefresh={refresh}
        />

        <div className="portal-content">
          <section className="content-card discover-screen">
            <div className="card-heading">
              <div>
                <h2>Discover potential trials</h2>
                <p>
                  Search the trial dataset by disease. Matching results
                  include preliminary screening information, not a
                  clinical eligibility decision.
                </p>
              </div>
            </div>

            <form
              className="discover-form"
              onSubmit={discover}
            >
              <input
                value={disease}
                onChange={e => {
                  setDisease(e.target.value);
                  if (error) setError('');
                }}
                placeholder="Enter a disease or condition (e.g. COPD, Asthma)"
                aria-label="Disease or condition"
                required
              />

              <button type="submit" disabled={busy}>
                {busy ? 'Searching…' : 'Search trials'}
              </button>
            </form>

            {error && (
              <div className="toast error inline" role="alert">
                {error}
                <button
                  type="button"
                  onClick={() => setError('')}
                >
                  ×
                </button>
              </div>
            )}

            {success && (
              <div className="toast success inline" role="status">
                {success}
                <button
                  type="button"
                  onClick={() => setSuccess('')}
                >
                  ×
                </button>
              </div>
            )}

            {busy && (
              <div className="empty-state" role="status">
                <b>Searching the trial dataset…</b>
                <p>
                  Please wait while matching records and preliminary
                  screening reports are retrieved.
                </p>
              </div>
            )}

            {!busy && hasSearched && trials.length === 0 && (
              <div className="empty-state">
                <b>No matching trial records found</b>
                <p>
                  Try another disease name or check the spelling.
                  No trial reports were returned for “{disease.trim()}”.
                </p>
              </div>
            )}

            {!busy && !hasSearched && !error && (
              <div className="empty-inline">
                <FlaskConical />
                <span>
                  <b>Ready to search</b>
                  <small>
                    Enter a disease above to view matching trial records.
                  </small>
                </span>
              </div>
            )}

            {!busy && trials.length > 0 && (
              <>
                <div className="card-heading trial-results-heading">
                  <div>
                    <h2>Matching trial reports</h2>
                    <p>
                      {trials.length} matching record
                      {trials.length === 1 ? '' : 's'} returned for{' '}
                      {disease.trim()}.
                    </p>
                  </div>
                </div>

                <div className="trial-grid">
                  {trials.map(t => (
                    <article
                      className="trial-card"
                      key={t.trial_id}
                    >
                      <span className="badge">
                        Synthetic listing
                      </span>

                      <h3>
                        {t.trial_title || 'Untitled trial'}
                      </h3>

                      <small>
                        {t.disease || disease} · {t.trial_id}
                      </small>

                      <p>
                        <b>Relevance score:</b>{' '}
                        {t.relevance_score ?? 'Not available'}
                      </p>

                      {Array.isArray(t.relevance_reasons) &&
                        t.relevance_reasons.length > 0 && (
                          <p>
                            <b>Why this appeared:</b>{' '}
                            {t.relevance_reasons.join('; ')}
                          </p>
                        )}

                      <p className="screening-note">
                        <b>Preliminary screening:</b>{' '}
                        {t.screening_status || 'Not available'}.{' '}
                        {t.screening_summary ||
                          'No screening summary returned.'}
                      </p>

                      {Array.isArray(t.missing_information) &&
                        t.missing_information.length > 0 && (
                          <div>
                            <b>Missing information</b>
                            <ul>
                              {t.missing_information.map(
                                (item, i) => (
                                  <li key={i}>{item}</li>
                                )
                              )}
                            </ul>
                          </div>
                        )}

                      {t.manual_review_required && (
                        <p className="screening-note">
                          <b>Human review required:</b> Review the
                          listed criteria before any clinical decision.
                        </p>
                      )}

                      <small>
                        Source validation:{' '}
                        {t.verification_status || 'Not available'}.{' '}
                        {t.source_validation_message || ''}
                      </small>

                      <small>
                        {t.synthetic_data_notice ||
                          'Bundled trial records are synthetic demonstrations, not verified clinical-trial registrations.'}
                      </small>

                      <button onClick={() => apply(t.trial_id)}>
                        Submit application
                      </button>
                    </article>
                  ))}
                </div>
              </>
            )}

            {trials.length > 0 && (
              <p className="synthetic-note">
                Prototype only. These synthetic records are
                demonstrations, not verified registrations or clinical
                eligibility decisions. A qualified investigator/CRC must
                review any application.
              </p>
            )}
          </section>
        </div>
      </main>
    </div>
  );
}

// Patient and administrator dashboards
return (
  <div
    className="portal ctos-portal"
    data-portal={isPatient ? 'patient' : 'research'}
  >
    <Sidebar
      isPatient={isPatient}
      user={user}
      patientId={data.patient?.patient_id}
      page={page}
      onNavigate={handleNavigation}
      onLogout={logout}
    />

    <main className="portal-main">
      <PortalHeader
        isPatient={isPatient}
        page={page}
        token={token}
        api={api}
        onRefresh={refresh}
      />

        <div className="portal-content">
          <Suspense fallback={<PageLoading />}>
          {!((isPatient && page === 'patient') ||
   (!isPatient && page === 'admin')) && (
  <div className="welcome">
            <div>
              <span className="eyebrow">CLINICAL-TRIAL-OS</span>

              <h1>
                {isPatient
                  ? `Welcome, ${user.full_name || 'there'}`
                  : 'Trial workspace overview'}
              </h1>

              <p>
                {isPatient
                  ? 'Your research journey and next steps, all in one place.'
                  : 'Applications and coordination within your authorized trial scope.'}
              </p>
            </div>

            {isPatient && (
              <div className="patient-id">
                <small>PATIENT ID</small>
                <b>{data.patient?.patient_id || '—'}</b>
              </div>
            )}
          </div>
          )}
          {error && (
            <div className="toast error inline">{error}</div>
          )}

          {success && (
            <div className="toast success inline">{success}</div>
          )}

{isPatient && page === 'patient' ? (
  <PatientDashboard
    user={user}
    data={data}
    onNavigate={handleNavigation}
    onOpenAssistant={() => openChat(null, 'GENERAL')}
    onOpenRequests={() => setShowPatientRequests(true)}
    chatLoading={chatLoading}
  />
) : !isPatient && page === 'admin' ? (
  <ResearchDashboard
    user={user}
    data={data}
    onNavigate={handleNavigation}
    onOpenRequests={setSelectedRequestApplication}
  />
) : null}
          {page !== 'discover' &&
            page !== 'patient' &&
            page !== 'admin' &&
            page !== 'chat' && (
              <section className="content-card">
                <div className="card-heading">
                  <div>
                    <h2>{page}</h2>
                    <p>
                      {isPatient
                        ? 'Your patient workspace information.'
                        : 'Your authorized clinical-trial workspace.'}
                    </p>
                  </div>
                </div>

                {isPatient && page === 'Profile' ? (
  <PatientProfile
    token={token}
    api={api}
    onSaved={refresh}
  />
) : isPatient && page === 'Medical records' ? (
  <MedicalRecords
    token={token}
    api={api}
  />
) : isPatient && page === 'Scans & reports' ? (
  <ScansReports
    token={token}
    api={api}
  />
) : isPatient && page === 'Medications' ? (
  <Medications
    token={token}
    api={api}
  />
) : page === 'Appointments' ? (
  <Appointments
    token={token}
    api={api}
    isPatient={isPatient}
    applications={data.applications || []}
  />
) : (
  (isPatient && page === 'Documents') ||
  (!isPatient && page === 'Missing documents')
) ? (
  <TrialDocuments
    token={token}
    api={api}
    user={user}
    isPatient={isPatient}
    onPatientRequests={() =>
      setShowPatientRequests(true)
    }
    onAdminRequests={application =>
      setSelectedRequestApplication(application)
    }
  />
)  : (
  (isPatient && page === 'My applications') ||
  (!isPatient && page === 'New applications')
) ? (
  <TrialApplications
    token={token}
    api={api}
    isPatient={isPatient}
    onDiscover={() => setPage('discover')}
    onPatientRequests={() =>
      setShowPatientRequests(true)
    }
    onAdminRequests={application =>
      setSelectedRequestApplication(application)
    }
    onSaved={refresh}
  />
) : !isPatient && page === 'Patient management' ? (
  <PatientManagement
    token={token}
    api={api}
    onAdminRequests={application =>
      setSelectedRequestApplication(application)
    }
  />
) : !isPatient && page === 'Trial management' ? (
  <TrialManagement
    token={token}
    api={api}
    onAdminRequests={application =>
      setSelectedRequestApplication(application)
    }
  />
) : !isPatient && page === 'Approved patients' ? (
  <ApprovedPatients
    token={token}
    api={api}
    onAdminRequests={application =>
      setSelectedRequestApplication(application)
    }
    onSaved={refresh}
  />
) : !isPatient && page === 'Follow-up tasks' ? (
  <FollowUpTasks
    token={token}
    api={api}
    onSaved={refresh}
  />
) : (
  (isPatient && page === 'Care team messages') ||
  (!isPatient && page === 'Patient communication')
) ? (
  <PatientCommunication
    token={token}
    api={api}
    isPatient={isPatient}
    onPatientRequests={() =>
      setShowPatientRequests(true)
    }
    onAdminRequests={application =>
      setSelectedRequestApplication(application)
    }
  />
) : !isPatient && page === 'Analytics & Work Queue' ? (
  <ClinicalOperationsCenter
    user={user}
    token={token}
    api={api}
    onNavigate={handleNavigation}
  />
) : page === 'Privacy & Security' ? (
  <PrivacySecurityCenter
    user={user}
    token={token}
    api={api}
    onNavigate={handleNavigation}
  />
) : page === 'Settings' ? (
  <AccountSettings
    token={token}
    api={api}
    onLogout={logout}
  />
) : page === 'Documents' ||
    page === 'Missing documents' ? (
                  <>
                    {(data.documents || []).length ? (
                      (data.documents || []).map(d => (
                        <div
                          className="record-row"
                          key={d.document_id}
                        >
                          <div className="record-main">
                            <b>{d.document_name}</b>
                            <small>
                              {d.filename || 'Requested document'}
                            </small>
                          </div>

                          <span className="status-pill">
                            {d.status.replaceAll('_', ' ')}
                          </span>
                        </div>
                      ))
                    ) : (
                      <div className="empty-state">
                        <b>No document records</b>
                        <p>
                          Document requests and uploads will appear here.
                        </p>
                      </div>
                    )}
                  </>
                ) : (
                  <div className="empty-state">
                    <b>
                      {page} is ready for the next integration step
                    </b>
                    <p>
                      This section does not yet have a dedicated backend
                      API. No sample medical or appointment data is being
                      fabricated.
                    </p>
                  </div>
                )}
              </section>
            )}
          </Suspense>
        </div>
      </main>
      <Suspense fallback={<PageLoading />}>
     {selectedRequestApplication && user?.role === 'admin' && (
        <AdminRequestAssistant
          key={selectedRequestApplication.application_id}
          application={selectedRequestApplication}
          token={token}
          api={api}
          onClose={() => setSelectedRequestApplication(null)}
        />
      )}
       {showPatientRequests && user?.role === 'patient' && (
        <PatientRequestAssistant
          token={token}
          api={api}
          onClose={() => setShowPatientRequests(false)}
        />
      )}
      </Suspense>

    </div>
  );
}



class AppErrorBoundary extends Component {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(error, info) {
    console.error(
      'Clinical-Trial-OS interface error',
      error,
      info
    );
  }

  render() {
    return this.state.failed ? (
      <main className="fatal-error">
        <div className="fatal-card">
          <ShieldCheck size={36} />
          <h1>We hit a display problem</h1>
          <p>
            A display error occurred. Refresh the page to try
            again.
          </p>
          <button onClick={() => window.location.reload()}>
            Refresh page
          </button>
        </div>
      </main>
    ) : (
      this.props.children
    );
  }
}

createRoot(document.getElementById('root')).render(
  <AppErrorBoundary>
    <App />
  </AppErrorBoundary>
);