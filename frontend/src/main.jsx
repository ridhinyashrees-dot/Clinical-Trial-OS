import React, { Component, Suspense, lazy, useEffect, useState, useRef } from 'react';
import { createRoot } from 'react-dom/client';
import {
  Activity,
  BarChart3,
  ArrowLeft,
  ArrowRight,
  Bell,
  Bot,
  CalendarDays,
  CheckCircle,
  ClipboardCheck,
  ClipboardList,
  Eye,
  EyeOff,
  Mail,
  FileText,
  FlaskConical,
  FolderKanban,
  LayoutDashboard,
  LockKeyhole,
  LogOut,
  MessageCircle,
  Menu,
  Search,
  Send,
  Settings,
  ShieldCheck,
  Upload,
  User,
  UserRound,
  Users
} from 'lucide-react';
import './style.css';
import './landing-video.css';
import './auth-page.css';
import './patient-dashboard.css';
import './dashboard-theme.css';
import './styles/tokens.css';
import { canNavigate } from './layouts/navigation';
import AdminRequestAssistant from './AdminRequestAssistant';
import PatientRequestAssistant from './PatientRequestAssistant';
import PatientProfile from './PatientProfile';
import MedicalRecords from './MedicalRecords';
import ScansReports from './ScansReports';
import Medications from './Medications';
import Appointments from './Appointments';
import TrialDocuments from './TrialDocuments';
import NotificationBell from './NotificationBell';
import TrialApplications from './TrialApplications';
import PatientManagement from './PatientManagement';
import TrialManagement from './TrialManagement';
import ApprovedPatients from './ApprovedPatients';
import FollowUpTasks from './FollowUpTasks';
import PatientCommunication from './PatientCommunication';
import AccountSettings from './AccountSettings';

const PrivacySecurityCenter = lazy(() => import('./components/security/PrivacySecurityCenter'));
const PatientDashboard = lazy(() => import('./dashboards/PatientDashboard'));
const ResearchDashboard = lazy(() => import('./dashboards/ResearchDashboard'));
const ClinicalOperationsCenter = lazy(() => import('./dashboards/ClinicalOperationsCenter'));

function PageLoading() {
  return (
    <div role="status" aria-busy="true" className="portal-page-loading">
      <div>
        <FlaskConical size={36} />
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

const icons = [Activity, User, FileText, MessageCircle, FlaskConical];

const patientNavIcons = {
  Overview: LayoutDashboard,
  'Analytics & Work Queue': BarChart3,
  Profile: UserRound,
  'Medical records': FileText,
  'Scans & reports': ClipboardList,
  Medications: Activity,
  Appointments: CalendarDays,
  'Clinical trials': Search,
  'AI Discovery': Search,
  'My applications': ClipboardCheck,
  Documents: FolderKanban,
  'Care team messages': MessageCircle,
  'AI assistant': Bot,
  Settings
};
const patientNavLabels = {
  Overview: 'Dashboard',
  'Clinical trials': 'Clinical Trials',
  'AI Discovery': 'AI Discovery',
  'Medical records': 'Medical Records',
  'Scans & reports': 'Scans & Reports',
  'My applications': 'Applications',
  'Care team messages': 'Care Team Messages',
  'AI assistant': 'Research Assistant'
};
const patientSectionHeadings = {
  Overview: 'OVERVIEW',
  'Analytics & Work Queue': 'WORKSPACE',
  'Clinical trials': 'DISCOVER',
  Profile: 'MY HEALTH',
  'My applications': 'MY ACTIVITY',
  'AI assistant': 'COMMUNICATION',
  Documents: 'ACCOUNT'
};

function maskPatientId(value) {
  if (!value) return '';
  const patientId = String(value);
  const prefix = patientId.includes('-') ? patientId.split('-')[0] : 'PAT';
  return `${prefix}-••••••••-${patientId.slice(-4)}`;
}

let initializedGoogleClientId = '';
let activeGoogleCredentialHandler = null;

function GoogleIdentityButton({ onCredential, onUnavailable }) {
  const hostRef = useRef(null);
  const latestCallbackRef = useRef(onCredential);
  const latestUnavailableRef = useRef(onUnavailable);
  latestCallbackRef.current = onCredential;
  latestUnavailableRef.current = onUnavailable;

  useEffect(() => {
    const clientId = import.meta.env.VITE_GOOGLE_CLIENT_ID;
    if (!clientId) {
      latestUnavailableRef.current?.(
        'Google sign-in is not configured. Set VITE_GOOGLE_CLIENT_ID in frontend/.env.'
      );
      return;
    }

    let cancelled = false;
    let timer;
    let observer;
    let renderedWidth = 0;
    const dispatchCredential = response =>
      latestCallbackRef.current?.(response);
    activeGoogleCredentialHandler = dispatchCredential;

    const renderButton = () => {
      const host = hostRef.current;
      const gis = window.google?.accounts?.id;
      if (cancelled || !host || !gis) return;

      if (initializedGoogleClientId !== clientId) {
        gis.initialize({
          client_id: clientId,
          callback: response => activeGoogleCredentialHandler?.(response)
        });
        initializedGoogleClientId = clientId;
      }

      const width = Math.max(
        200,
        Math.min(340, Math.floor(host.getBoundingClientRect().width))
      );
      if (width === renderedWidth && host.childElementCount > 0) return;
      renderedWidth = width;
      host.replaceChildren();
      gis.renderButton(host, {
        type: 'standard',
        theme: 'outline',
        size: 'large',
        text: 'continue_with',
        shape: 'rectangular',
        width
      });
    };

    let attempts = 0;
    const waitForGoogle = () => {
      if (cancelled) return;
      if (window.google?.accounts?.id) {
        renderButton();
        if (window.ResizeObserver && hostRef.current) {
          observer = new ResizeObserver(() => renderButton());
          observer.observe(hostRef.current);
        }
        return;
      }
      attempts += 1;
      if (attempts >= 100) {
        latestUnavailableRef.current?.(
          'Google sign-in could not load. Check your connection and try again.'
        );
        return;
      }
      timer = window.setTimeout(waitForGoogle, 100);
    };

    waitForGoogle();
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
      observer?.disconnect();
      if (activeGoogleCredentialHandler === dispatchCredential) {
        activeGoogleCredentialHandler = null;
      }
      hostRef.current?.replaceChildren();
    };
  }, []);

  return <div ref={hostRef} className="google-signin-button" />;
}

function App() {
  const googleCredentialRef = useRef('');
  const [token, setToken] = useState(localStorage.getItem('ctos-token') || '');
  const [user, setUser] = useState(null);
  const [page, setPage] = useState('home');
  const [role, setRole] = useState('patient');
  const [data, setData] = useState({});
  const [notificationItems, setNotificationItems] = useState([]);
  const [showPatientId, setShowPatientId] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [busy, setBusy] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [googleProfile, setGoogleProfile] = useState(null);
  const [googleDetails, setGoogleDetails] = useState({ full_name: '', age: '', gender: '', phone: '' });
  const [disease, setDisease] = useState('');
  const [trials, setTrials] = useState([]);
  const [hasSearched, setHasSearched] = useState(false);
  const [conv, setConv] = useState(null);
  const [messages, setMessages] = useState([]);
  const [message, setMessage] = useState('');
  const [chatLoading, setChatLoading] = useState(false);
  const [sending, setSending] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [showAllActivity, setShowAllActivity] = useState(false);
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
    if (page === 'login' || page === 'register') {
      window.scrollTo(0, 0);
    }
  }, [page]);

  useEffect(() => {
    if (page !== 'home') return;
    const cards = [...document.querySelectorAll('.feature-card')];
    if (!cards.length) return;

    if (!('IntersectionObserver' in window)) {
      cards.forEach(card => card.classList.add('is-visible'));
      return;
    }

    cards.forEach(card => card.classList.add('motion-ready'));
    const observer = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add('is-visible');
        observer.unobserve(entry.target);
      });
    }, { threshold: 0.16 });
    cards.forEach(card => observer.observe(card));

    return () => observer.disconnect();
  }, [page]);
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

  async function handleGoogleCredential({ credential }) {
    if (!credential) {
      setError('Google sign-in did not return valid credentials.');
      return;
    }
    googleCredentialRef.current = credential;
    setError('');
    setBusy(true);
    try {
      const result = await api('/auth/google', {
        method: 'POST',
        body: JSON.stringify({ credential, role })
      });
      if (result.needs_profile) {
        setGoogleProfile(result);
        setGoogleDetails({ full_name: result.full_name || '', age: '', gender: '', phone: '' });
      } else {
        await finishGoogleSignIn(result);
      }
    } catch (e) {
      setError(e.message || 'Google authentication failed.');
    } finally {
      setBusy(false);
    }
  }

  async function finishGoogleSignIn(result) {
    localStorage.setItem('ctos-token', result.access_token);
    setToken(result.access_token);
    const current = await api('/auth/me', { token: result.access_token });
    setUser(current);
    setGoogleProfile(null);
    setPage(current.role);
  }

  async function completeGoogleRegistration() {
    setError('');
    setBusy(true);
    try {
      const result = await api('/auth/google', {
        method: 'POST',
        body: JSON.stringify({
          credential: googleCredentialRef.current,
          role: 'patient',
          full_name: googleDetails.full_name,
          age: Number(googleDetails.age),
          gender: googleDetails.gender || null,
          phone: googleDetails.phone
        })
      });
      if (result.needs_profile) {
        setError('Please provide your age and phone number to finish registration.');
        return;
      }
      await finishGoogleSignIn(result);
    } catch (e) {
      setError(e.message || 'Google registration failed.');
    } finally {
      setBusy(false);
    }
  }

  function navigateLandingSection(sectionId) {
    setPage('home');
    if (sectionId) {
      window.setTimeout(() => {
        document.getElementById(sectionId)?.scrollIntoView({
          behavior: 'smooth',
          block: 'start'
        });
      }, 60);
    } else {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  }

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
  setNotificationItems([]);
  setShowPatientId(false);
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

async function send(messageOverride) {
  const text = (messageOverride ?? message).trim();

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
      <main className={`landing${page === 'home' ? ' landing-home' : ' auth-page'}`}>
        {page === 'home' ? (
          <header className="landing-nav">
            <a className="brand">
              <span className="brand-mark project-logo">
                <img src="/assets/clinical-trial-os-logo.jpg" alt="" />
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
        ) : (
          <header className="auth-topbar">
            <a className="brand" href="#home" onClick={event => { event.preventDefault(); setPage('home'); }}>
              <span className="brand-mark project-logo">
                <img src="/assets/clinical-trial-os-logo.jpg" alt="" />
              </span>
              <b>Clinical-Trial-OS</b>
            </a>
            <button type="button" className="auth-back-home" onClick={() => setPage('home')}>
              <ArrowLeft size={17} /> Back to Home
            </button>
          </header>
        )}

        {page === 'home' ? (
          <>
            <section className="hero hero-video-background">
              <video
                className="hero-video"
                autoPlay
                muted
                loop
                playsInline
                preload="metadata"
                aria-hidden="true"
                tabIndex={-1}
              >
                <source src="/landing-background.mp4" type="video/mp4" />
              </video>
              <div className="hero-video-overlay" aria-hidden="true" />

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

            </section>

            <section className="feature-section" id="about">
              <div className="section-intro">
                <span className="eyebrow">ONE CONNECTED WORKFLOW</span>
                <h2>Four agents. One thoughtful experience.</h2>
                <p>
                  Existing Clinical-Trial-OS agents support the workflow
                  behind the scenes.
                </p>
              </div>

              <div className="feature-grid" id="services">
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

            <footer className="landing-footer" id="contact">
              <b>Clinical-Trial-OS</b>
              <span>
                Built to connect patients and research teams with clarity.
              </span>
              <span>Prototype · Synthetic trial listings</span>
            </footer>
          </>
        ) : (
          <section className="auth-layout auth-split auth-model">
            <div className="auth-aside auth-visual">
              <div className="auth-brand-copy">
                <span className="auth-eyebrow">PATIENT-CENTERED RESEARCH</span>
                <h1>A clearer path to clinical research.</h1>
                <p>Explore studies, understand your next steps, and stay connected with your care team.</p>
              </div>
              <img
                className="auth-illustration"
                src="/assets/login-illustration.jpg"
                alt="Human and robotic hands working together around a digital heart"
              />
              <div className="auth-feature-list" aria-label="Platform features">
                <span><Search size={17} /> Find Trials</span>
                <span><ClipboardCheck size={17} /> Check Eligibility</span>
                <span><MessageCircle size={17} /> Stay Connected</span>
              </div>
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

              <div className="auth-card-heading">
                <span className="auth-eyebrow">CLINICAL-TRIAL-OS</span>
                <h2>{page === 'register' ? 'Create your account' : 'Welcome Back'}</h2>
                <p>{page === 'register' ? 'Create your secure account to get started.' : 'Sign in to your Clinical-Trial-OS account.'}</p>
              </div>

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
                <span className="auth-email-wrap">
                  <input
                    name="email"
                    type="email"
                    autoComplete="email"
                    required
                  />
                  <Mail className="auth-field-icon" size={18} aria-hidden="true" />
                </span>
              </label>

              <label>
                Password
                <span className="auth-password-wrap">
                  <input
                    name="password"
                    type={showPassword ? 'text' : 'password'}
                    minLength="10"
                    autoComplete={
                      page === 'login'
                        ? 'current-password'
                        : 'new-password'
                    }
                    required
                  />
                  <LockKeyhole className="auth-field-icon auth-lock-icon" size={18} aria-hidden="true" />
                  <button
                    className="password-visibility"
                    type="button"
                    onClick={() => setShowPassword(value => !value)}
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                    aria-pressed={showPassword}
                  >
                    {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                  </button>
                </span>
              </label>

              <button className="primary-button" disabled={busy}>
                {busy
                  ? 'Please wait…'
                  : page === 'register'
                    ? 'Create account'
                    : 'Sign in'}
              </button>

              {role === 'patient' && ['login', 'register'].includes(page) && (
                <>
                  <div className="auth-divider" aria-hidden="true"><span>OR</span></div>
                  {googleProfile ? (
                    <div className="google-profile">
                      <p>Complete your patient profile for {googleProfile.email}.</p>
                      <label>Full name<input required minLength="2" value={googleDetails.full_name} onChange={e => setGoogleDetails({ ...googleDetails, full_name: e.target.value })} /></label>
                      <label>Age<input type="number" min="1" max="120" required value={googleDetails.age} onChange={e => setGoogleDetails({ ...googleDetails, age: e.target.value })} /></label>
                      <label>Gender <span>(optional)</span><input value={googleDetails.gender} onChange={e => setGoogleDetails({ ...googleDetails, gender: e.target.value })} /></label>
                      <label>Phone<input type="tel" minLength="5" required value={googleDetails.phone} onChange={e => setGoogleDetails({ ...googleDetails, phone: e.target.value })} /></label>
                      <button type="button" className="google-complete-button" disabled={busy || googleDetails.full_name.trim().length < 2 || !googleDetails.age || googleDetails.phone.trim().length < 5} onClick={completeGoogleRegistration}>{busy ? 'Please wait…' : 'Complete patient registration'}</button>
                    </div>
                  ) : (
                    <div className="google-signin-wrap">
                      <GoogleIdentityButton
                        onCredential={handleGoogleCredential}
                        onUnavailable={setError}
                      />
                    </div>
                  )}
                </>
              )}

              <button
                className="link-button"
                type="button"
                onClick={() =>
                  setPage(page === 'login' ? 'register' : 'login')
                }
              >
                {page === 'login'
                  ? "Don't have an account? Register"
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
      setError('This page is not available for your current role.');
      return;
    }
    if (label === 'Overview') {
      setPage(isPatient ? 'patient' : 'admin');
      refresh();
      return;
    }
    if (label === 'AI assistant') {
      if (isPatient) openChat(null, 'GENERAL');
      else {
        setPage('New applications');
        setSuccess('Select a patient application to access the research assistant.');
      }
      return;
    }
    if (label === 'Clinical trials') {
      setTrials([]);
      setHasSearched(false);
      setPage('discover');
      return;
    }
    setPage(label);
  }
  const patientRecord = data.patient || null;
  const patientApplications = Array.isArray(data.applications)
    ? data.applications
    : [];
  const hasCompleteProfile = Boolean(
    patientRecord?.full_name &&
    patientRecord?.email &&
    patientRecord?.age &&
    patientRecord?.phone
  );
  const screenedApplications = patientApplications.filter(application =>
    application.screening_status &&
    !['not_started', 'screening_error'].includes(
      String(application.screening_status).toLowerCase()
    )
  );
  const screeningNeedsRetry = patientApplications.some(application =>
    String(application.screening_status || '').toLowerCase() === 'screening_error'
  );
  const patientActivity = [
    ...patientApplications.flatMap(application => {
      const applicationActivity = application.created_at
        ? [{
            kind: 'application',
            title: 'Application submitted',
            detail: `Trial ${application.trial_id} · ${String(application.status || 'submitted').replaceAll('_', ' ')}`,
            at: application.created_at
          }]
        : [];
      const screeningStatus = String(application.screening_status || '').toLowerCase();
      const screeningActivity =
        screeningStatus && screeningStatus !== 'not_started'
          ? [{
              kind: 'screening',
              title: 'Preliminary screening updated',
              detail: `Trial ${application.trial_id} · ${screeningStatus.replaceAll('_', ' ')}`,
              at: application.screened_at || application.updated_at || application.created_at
            }]
          : [];
      return [...applicationActivity, ...screeningActivity];
    }),
    ...notificationItems.map(notification => ({
      kind: 'notification',
      title: notification.title || 'Notification',
      detail: notification.message || '',
      at: notification.created_at
    }))
  ]
    .sort((left, right) => {
      const leftTime = Date.parse(left.at || '') || 0;
      const rightTime = Date.parse(right.at || '') || 0;
      return rightTime - leftTime;
    })
    .slice(0, showAllActivity ? 999 : 4);

  const patientJourney = [
    {
      title: 'Complete Profile',
      detail: 'Keep your contact and basic profile information current.',
      status: patientRecord
        ? hasCompleteProfile ? 'Complete' : 'Needs details'
        : 'Loading',
      complete: hasCompleteProfile,
      onClick: () => setPage('Profile')
    },
    {
      title: 'Discover Clinical Trials',
      detail: 'Search trial listings relevant to your interests.',
      status: patientApplications.length ? 'Started' : patientRecord ? 'Not started' : 'Loading',
      complete: patientApplications.length > 0,
      onClick: () => setPage('discover')
    },
    {
      title: 'Preliminary Screening',
      detail: 'Review preliminary results with your trial applications.',
      status: screenedApplications.length
        ? 'Results available'
        : screeningNeedsRetry
          ? 'Needs retry'
          : patientApplications.length ? 'Awaiting results' : patientRecord ? 'Not started' : 'Loading',
      complete: screenedApplications.length > 0,
      onClick: () => setPage('discover')
    },
    {
      title: 'Track Applications',
      detail: 'Follow submitted applications and review status updates.',
      status: patientApplications.length
        ? `${patientApplications.length} tracked`
        : patientRecord ? 'Not started' : 'Loading',
      complete: patientApplications.length > 0,
      onClick: () => setPage('My applications')
    }
  ];
  const completedJourneySteps = patientJourney.filter(step => step.complete).length;

  const nav = isPatient
    ? [
        'Overview',
        'Analytics & Work Queue',
        'Clinical trials',
        'AI Discovery',
        'Profile',
        'Medical records',
        'Scans & reports',
        'Medications',
        'My applications',
        'Appointments',
        'AI assistant',
        'Care team messages',
        'Documents',
        'Privacy & Security',
        'Settings'
      ]
    : [
        'Overview',
        'New applications',
        'Patient management',
        'Missing documents',
        'Trial management',
        'Approved patients',
        'Appointments',
        'Follow-up tasks',
        'Patient communication',
        'AI assistant',
        'Analytics & Work Queue',
        'Research Dashboard',
        'Privacy & Security',
        'Settings'
      ];

  // Patient AI research assistant workspace
  if (page === 'chat' && isPatient) {
    const suggestions = [
      { title: 'Find Clinical Trials', description: 'Discover trials for your health condition.', prompt: 'Find clinical trials for my health condition.', Icon: Search },
      { title: 'Check Eligibility', description: 'Understand your preliminary eligibility.', prompt: 'Help me understand my preliminary eligibility for clinical trials.', Icon: ClipboardCheck },
      { title: 'Ongoing Research', description: 'Explore currently recruiting clinical studies.', prompt: 'Tell me about ongoing clinical trials.', Icon: FlaskConical },
      { title: 'Learn About Trials', description: 'Understand how clinical trials work.', prompt: 'What are clinical trials?', Icon: MessageCircle }
    ];
    const hasMessages = visibleMessages.length > 0;

    return (
      <div className="patient-chat-page">
        <main className="assistant-main">
         <section className="assistant-shell">
          <header className="portal-top assistant-top">
            <div className="assistant-brand"><span className="brand-mark project-logo"><img src="/assets/clinical-trial-os-logo.jpg" alt=""/></span><b>Clinical-Trial-OS</b></div>
            <div className="assistant-header-actions"><button className="assistant-back-button" onClick={() => { setPage('patient'); setError(''); }}><ArrowLeft size={16}/> Back to Dashboard</button><span className="assistant-profile-avatar"><User size={17}/></span></div>
          </header>

          <section className={`assistant-workspace${!hasMessages && !chatLoading && !sending ? ' is-empty' : ''}`}>
            {error && <div className="assistant-error" role="alert">{error}<button onClick={() => setError('')} aria-label="Dismiss error">×</button></div>}

            {!hasMessages && !chatLoading && !sending ? (
              <div className="assistant-empty-content">
                <div className="assistant-welcome">
                  <h1>Hello! Welcome to Your <span>Clinical Research Assistant</span></h1>
                  <h2>How can I help you today?</h2>
                  <p>Explore clinical trials, understand eligibility criteria and discover research opportunities with intelligent AI assistance.</p>
                </div>
                <div className="assistant-suggestions" aria-label="Suggested questions">
                  {suggestions.map(({title, description, prompt, Icon}) => <button key={title} onClick={() => send(prompt)} disabled={sending || !conv}><span className="assistant-suggestion-icon"><Icon size={17}/></span><span className="assistant-suggestion-copy"><strong>{title}</strong><small>{description}</small></span></button>)}
                </div>
                {isGeneralChat && sessionStart > 0 && <button className="assistant-history-empty-link" onClick={() => setShowHistory(true)}>View saved conversation history</button>}
                {isGeneralChat && <button className="assistant-sync-button assistant-empty-sync" onClick={synchronizeScreening} disabled={screeningSyncing || sending || !conv?.conversation_id}>{screeningSyncing ? 'Sharing...' : 'Share screening information'}</button>}
              </div>
            ) : (
              <>
                <div className="assistant-thread-toolbar">
                  <span>{showHistory ? 'Conversation history' : 'Your conversation'}</span>
                  <div>
                    {isGeneralChat && sessionStart > 0 && <button className="assistant-history-button" onClick={() => setShowHistory(value => !value)}>{showHistory ? 'Current conversation' : 'View chat history'}</button>}
                    {isGeneralChat && <button className="assistant-sync-button" onClick={synchronizeScreening} disabled={screeningSyncing || sending || chatLoading || !conv?.conversation_id}>{screeningSyncing ? 'Sharing...' : 'Share screening information'}</button>}
                  </div>
                </div>
                <div className="assistant-messages" ref={chatBoxRef} aria-live="polite">
                  {chatLoading ? <div className="assistant-connecting">Opening your conversation...</div> : visibleMessages.map(m => <article key={m.message_id} className={`assistant-message${m.sender_role === 'patient' ? ' patient-message' : ''}`}>
                    {m.sender_role !== 'patient' && <span className="assistant-message-avatar"><FlaskConical size={16}/></span>}
                    <div className="assistant-message-body"><small>{m.sender_role === 'patient' ? 'You' : m.sender_role === 'agent3' ? 'Clinical AI Assistant' : 'Research Coordinator'}</small><p>{m.text}</p>{m.created_at && <time>{new Date(m.created_at).toLocaleTimeString('en-IN',{hour:'2-digit',minute:'2-digit',hour12:true})}</time>}</div>
                  </article>)}
                  {sending && <div className="assistant-typing"><span/><span/><span/>Clinical AI Assistant is responding...</div>}
                </div>
              </>
            )}
            <form className="assistant-composer" onSubmit={event => {event.preventDefault(); send();}}>
              <textarea value={message} onChange={event => setMessage(event.target.value)} placeholder="Ask anything about clinical trials..." disabled={chatLoading || sending || !conv} rows={1} onKeyDown={event => {if (event.key === 'Enter' && !event.shiftKey) {event.preventDefault(); send();}}}/>
              <button type="submit" aria-label="Send message" disabled={chatLoading || sending || !conv || !message.trim()}><Send size={18}/></button>
            </form>
            <div className="assistant-privacy"><span>Your health information is handled securely.</span><span>Powered by Gemini</span></div>
          </section>
         </section>
        </main>
      </div>
    );
  }

  // Administrator patient-specific conversation screen
  if (page === 'chat' && !isPatient) {
    return (
      <div className="portal">
        <aside className="sidebar">
          <div className="side-brand">
            <span className="brand-mark project-logo">
              <img src="/assets/clinical-trial-os-logo.jpg" alt="" />
            </span>
            <b>Clinical-Trial-OS</b>
          </div>

          <button
            className="side-link"
            onClick={() => setPage(user.role)}
          >
            ← Back to dashboard
          </button>
        </aside>

        <main className="portal-main">
          <header className="portal-top">
            <b>
              Patient-specific conversation
              <small>{conv?.trial_id}</small>
            </b>

            <button onClick={logout}>
              Sign out <LogOut size={16} />
            </button>
          </header>

          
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
      <div className={`portal${isPatient ? ' patient-portal' : ''}`}>
        <aside className="sidebar">
          <div className="side-brand">
            <span className="brand-mark project-logo">
              <img src="/assets/clinical-trial-os-logo.jpg" alt="" />
            </span>
            <div>
              <b>Clinical-Trial-OS</b>
              <small>PATIENT PORTAL</small>
            </div>
          </div>

          <div className="workspace">WORKSPACE</div>

          <nav>
            {nav.map((label, i) => {
              const Icon = isPatient ? patientNavIcons[label] || Activity : icons[i % icons.length];

              return (
                <button
                  className={`side-link ${
                    (label === 'Clinical trials' || label === 'AI Discovery') ? 'active' : ''
                  }`}
                  key={label}
                  onClick={() => {
                    if (label === 'AI assistant') {
                      openChat(null, 'GENERAL');
                    } else if (label === 'Overview') {
    setError('');
    setSuccess('');
    setPage(isPatient ? 'patient' : 'admin');
                } else if (label === 'Clinical trials' || label === 'AI Discovery') {
                      setPage('discover');
                    } else {
                      setPage(
                        label === 'Overview' ? 'patient' : label
                      );
                    }
                  }}
                >
                  <Icon size={17} />
                  {isPatient ? patientNavLabels[label] || label : label}
                </button>
              );
            })}
          </nav>

          <div className="side-account">
            <div className="avatar">
              <User />
            </div>

            <div>
              <b>{user.full_name || user.email}</b>
              <small>
                {(isPatient && data.patient?.patient_id
                  ? maskPatientId(data.patient.patient_id)
                  : data.patient?.patient_id) || user.role}
              </small>
            </div>

            <button onClick={logout} aria-label="Sign out">
              <LogOut size={17} />
            </button>
          </div>
        </aside>

        <main className="portal-main">
          <header className="portal-top">
            <div className="crumb">
              Workspace <span>/</span> <b>Clinical trials</b>
            </div>

            <button
              className="outline-button"
              onClick={() => setPage('patient')}
            >
              Back to dashboard
            </button>
          </header>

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
                        <span className="badge">Synthetic listing</span>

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
    <div className={`portal${isPatient ? ' patient-portal' : ''}${sidebarCollapsed ? ' sidebar-collapsed' : ''}${mobileNavOpen ? ' nav-open' : ''}`}>
      <aside className="sidebar">
        <div className="side-brand">
          <span className="brand-mark project-logo">
            <img src="/assets/clinical-trial-os-logo.jpg" alt="" />
          </span>

          <div>
            <b>Clinical-Trial-OS</b>
            <small>
              {isPatient ? 'PATIENT PORTAL' : 'CRC WORKSPACE'}
            </small>
          </div>
        </div>

        <div className="workspace">OVERVIEW</div>

        <nav>
          {nav.map((label, i) => {
            const Icon = isPatient ? patientNavIcons[label] || Activity : icons[i % icons.length];
            const sectionTitle = isPatient ? patientSectionHeadings[label] : '';

            return (
              <React.Fragment key={label}>
              {sectionTitle && <div className="patient-sidebar-section">{sectionTitle}</div>}
              <button
                className={`side-link ${
                  (page === 'patient' || page === 'admin'
                    ? i === 0
                    : page === 'discover'
                      ? label === 'Clinical trials' || label === 'AI Discovery'
                      : page === 'chat'
                        ? label === 'AI assistant'
                  
                        : page === label)
                    ? 'active'
                    : ''
                }`}
                onClick={() => {
                  setMobileNavOpen(false);
                  handleNavigation(label);
                }}
              >
                <Icon size={17} />
                {isPatient ? patientNavLabels[label] || label : label}
              </button>
              </React.Fragment>
            );
          })}
        </nav>

        <div className="side-account">
          <div className="avatar">
            <User />
          </div>

          <div>
            <b>{user.full_name || user.email}</b>
            <small>
              {(isPatient && data.patient?.patient_id
                ? maskPatientId(data.patient.patient_id)
                : data.patient?.patient_id) ||
                user.organization ||
                user.role}
            </small>
          </div>

          <button onClick={logout} aria-label="Sign out">
            <LogOut size={17} />
          </button>
        </div>
        {isPatient && <button className="patient-sidebar-toggle" onClick={() => setSidebarCollapsed(value => !value)} aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}><ArrowRight size={17}/></button>}
      </aside>

      <main className="portal-main">
        <header className="portal-top">
          {isPatient && <button className="patient-mobile-menu" onClick={() => setMobileNavOpen(value => !value)} aria-label="Toggle navigation"><Menu size={19} /></button>}
          <div className="crumb">
            Workspace <span>/</span>{' '}
            <b>
              {page === 'patient' || page === 'admin'
                ? isPatient
                  ? 'Patient dashboard'
                  : 'Administrator dashboard'
                : page}
            </b>
          </div>

          <div className="portal-header-actions">
            {isPatient && <button className="patient-chat-shortcut" onClick={() => openChat(null, 'GENERAL')} aria-label="Open AI Chat"><MessageCircle size={18} /><span>AI Chat</span></button>}
            <NotificationBell
              token={token}
              api={api}
              onNotificationsChange={setNotificationItems}
            />

            <button className="outline-button" onClick={refresh}>
              Refresh data
            </button>
          </div>
        </header>

        <div className="portal-content">
          <div className="welcome">
            <div>
              <span className="eyebrow">PATIENT WORKSPACE</span>

              <h1>
                {isPatient
                  ? 'Welcome back!'
                  : 'Trial workspace overview'}
              </h1>

              <p>
                {isPatient
                  ? 'Your journey to finding relevant clinical research opportunities starts here.'
                  : 'Applications and coordination within your authorized trial scope.'}
              </p>

              {isPatient && (
                <div className="welcome-actions">
                  <button className="patient-primary-action" onClick={() => setPage('discover')}>
                    <Search size={17} /> Explore Clinical Trials
                  </button>
                  <button className="patient-secondary-action" onClick={() => setPage('Profile')}>
                    <UserRound size={17} /> Complete Profile
                  </button>
                </div>
              )}
            </div>

            {isPatient && (
              <div className="patient-id">
                <div>
                  <small>YOUR PATIENT ID</small>
                  <b>
                    {patientRecord?.patient_id
                      ? showPatientId
                        ? patientRecord.patient_id
                        : maskPatientId(patientRecord.patient_id)
                      : 'Loading'}
                  </b>
                </div>
                {patientRecord?.patient_id && (
                  <button
                    type="button"
                    className="patient-id-toggle"
                    onClick={() => setShowPatientId(value => !value)}
                    aria-label={showPatientId ? 'Hide patient ID' : 'Show patient ID'}
                    aria-pressed={showPatientId}
                  >
                    {showPatientId ? <EyeOff size={17} /> : <Eye size={17} />}
                  </button>
                )}
              </div>
            )}
          </div>

          {error && (
            <div className="toast error inline">{error}</div>
          )}

          {success && (
            <div className="toast success inline">{success}</div>
          )}

          {isPatient && page === 'patient' ? (
            <>
              <section className="patient-overview-grid" aria-label="Patient dashboard shortcuts">
                {[
                  {
                    title: 'Trial Discovery',
                    description: 'Explore research opportunities.',
                    Icon: Search,
                    action: () => setPage('discover'),
                    label: 'Open trial discovery'
                  },
                  {
                    title: 'Eligibility Screening',
                    description: 'Understand your preliminary eligibility.',
                    Icon: ClipboardCheck,
                    action: () => setPage('discover'),
                    label: 'Open preliminary screening workflow'
                  },
                  {
                    title: 'My Applications',
                    description: 'Track your application progress.',
                    Icon: FolderKanban,
                    action: () => setPage('My applications'),
                    label: 'View my applications'
                  },
                  {
                    title: 'Research Assistant',
                    description: 'Get AI-powered help.',
                    Icon: Bot,
                    action: () => openChat(null, 'GENERAL'),
                    label: 'Open research assistant',
                    disabled: chatLoading
                  }
                ].map(({ title, description, Icon, action, label, disabled }) => (
                  <button
                    type="button"
                    className="patient-overview-card"
                    key={title}
                    onClick={action}
                    aria-label={label}
                    disabled={disabled}
                  >
                    <span className="patient-overview-icon"><Icon size={21} /></span>
                    <span className="patient-overview-copy">
                      <strong>{title}</strong>
                      <small>{description}</small>
                    </span>
                    <ArrowRight className="patient-overview-arrow" size={18} />
                  </button>
                ))}
              </section>

              <section className="patient-discovery-feature">
                <div className="patient-discovery-copy">
                  <h2>Find Clinical Trials Relevant to You</h2>
                  <p>
                    Tell our AI assistant about your diagnosed condition and explore potentially relevant clinical trials.
                  </p>
                </div>
                <button className="patient-primary-action" onClick={() => setPage('discover')}>
                  Start Trial Discovery <ArrowRight size={17} />
                </button>
              </section>

              <section className="patient-lower-grid">
                <section className="patient-panel patient-journey">
                  <div className="patient-panel-heading">
                    <div>
                      <h2>Your Clinical Research Journey</h2>
                    </div>
                    <span className="journey-progress-label">
                      {patientRecord
                        ? `${completedJourneySteps} of ${patientJourney.length} steps supported by your record`
                        : 'Loading your progress'}
                    </span>
                  </div>

                  <ol className="journey-list">
                    {patientJourney.map((step, index) => (
                      <li className={step.complete ? 'journey-step complete' : 'journey-step'} key={step.title}>
                        <span className="journey-step-marker" aria-hidden="true">
                          {index + 1}
                        </span>
                        <button type="button" className="journey-step-content" onClick={step.onClick}>
                          <span className="journey-step-topline">
                            <strong>{step.title}</strong>
                            <small>{step.status}</small>
                          </span>
                          <span>{step.detail}</span>
                        </button>
                      </li>
                    ))}
                  </ol>
                </section>

                <section className="patient-panel patient-activity">
                  <div className="patient-panel-heading">
                    <div>
                      <h2>Recent Activity</h2>
                    </div>
                    <button className="patient-activity-view-all" onClick={() => setShowAllActivity(value => !value)}>{showAllActivity ? 'Show less' : 'View All'} <ArrowRight size={15}/></button>
                  </div>

                  {patientActivity.length ? (
                    <ul className="activity-list">
                      {patientActivity.map((item, index) => {
                        const ActivityIcon = item.kind === 'notification'
                          ? Bell
                          : item.kind === 'screening' ? ClipboardCheck : FlaskConical;
                        const timestamp = Date.parse(item.at || '');
                        return (
                          <li className="activity-item" key={`${item.kind}-${item.title}-${item.at || index}`}>
                            <span className="activity-icon"><ActivityIcon size={16} /></span>
                            <div>
                              <strong>{item.title}</strong>
                              <p>{item.detail}</p>
                              {Number.isFinite(timestamp) && timestamp > 0 && (
                                <time dateTime={new Date(timestamp).toISOString()}>
                                  {new Date(timestamp).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' })}
                                </time>
                              )}
                            </div>
                          </li>
                        );
                      })}
                    </ul>
                  ) : (
                    <div className="patient-activity-empty">
                      <span><Activity size={19} /></span>
                      <strong>No recent activity yet</strong>
                      <p>Applications, screening updates, and notifications will appear here when available.</p>
                    </div>
                  )}

                  <button className="patient-care-requests" onClick={() => setShowPatientRequests(true)}>
                    <MessageCircle size={16} /> Open care requests
                  </button>
                </section>
              </section>
            </>
          ) : !isPatient && page === 'admin' ? (
            <>
              <div className="metric-grid">
                {Object.entries(data.counts || {}).map(
                  ([label, value]) => (
                    <article className="metric-card" key={label}>
                      <span>
                        <Users size={18} />
                      </span>
                      <small>{label.replaceAll('_', ' ')}</small>
                      <b>{value}</b>
                    </article>
                  )
                )}
              </div>

              <section className="content-card">
                <div className="card-heading">
                  <div>
                    <h2>Applications for review</h2>
                    <p>
                      Records shown only within your authorized trials.
                    </p>
                  </div>
                </div>

                {data.applications?.length ? (
                  data.applications.map(a => (
                    <article
                      className="record-row admin-row"
                      key={a.application_id}
                    >
                      <span className="record-icon">
                        <Users />
                      </span>

                      <div className="record-main">
                        <b>
                          {a.patient_id} <i>·</i> {a.trial_id}
                        </b>
                        <small>Submitted {a.created_at}</small>
                      </div>

                      <span className="status-pill">
                        {a.status.replaceAll('_', ' ')}
                      </span>

                      <button
                        className="icon-action"
                        onClick={() =>
                          review(a.application_id, 'approved')
                        }
                      >
                        <CheckCircle size={16} /> Approve
                      </button>

                      <button
                        className="quiet-action"
                        onClick={() =>
                          review(a.application_id, 'rejected')
                        }
                      >
                        Reject
                      </button>

                      <button
                        className="icon-action"
                        onClick={() =>
  setSelectedRequestApplication(a)
}
                      >
                        <MessageCircle size={16} /> AI Assistant
                      </button>
<button
  className="icon-action"
  onClick={() => setSelectedRequestApplication(a)}
>
  <FileText size={16} />
  Request document
</button>
                    </article>
                  ))
                ) : (
                  <div className="empty-state">
                    <span className="empty-symbol">
                      <Users />
                    </span>
                    <b>No applications in your authorized scope</b>
                    <p>
                      New applications will appear here after patients
                      submit them.
                    </p>
                  </div>
                )}
              </section>
                    </>
          ) : null}
          <Suspense fallback={<PageLoading />}>
            {isPatient && page === 'Analytics & Work Queue' ? (
              <PatientDashboard
                user={user}
                data={data}
                onNavigate={handleNavigation}
                onOpenAssistant={() => openChat(null, 'GENERAL')}
                onOpenRequests={() => setShowPatientRequests(true)}
                chatLoading={chatLoading}
              />
            ) : !isPatient && page === 'Research Dashboard' ? (
              <ResearchDashboard
                user={user}
                data={data}
                onNavigate={handleNavigation}
                onOpenRequests={setSelectedRequestApplication}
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
            ) : null}
          </Suspense>
          {page !== 'discover' &&
            page !== 'patient' &&
            page !== 'admin' &&
            page !== 'chat' &&
            page !== 'Analytics & Work Queue' &&
            page !== 'Research Dashboard' &&
            page !== 'Privacy & Security' && (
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
        </div>
      </main>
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
            Your account data remains protected. Refresh the page to try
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
