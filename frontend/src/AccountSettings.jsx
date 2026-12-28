
import React, { useState, useEffect } from 'react';

import {
  User, ShieldCheck, Languages,
  Lock, LogOut, Save, CheckCircle
} from 'lucide-react';

import './medical-records.css';
import './account-settings.css';

export default function AccountSettings({
  token,
  api,
  onLogout
}) {
  const [account, setAccount] = useState(null);
  const [language, setLanguage] = useState('english');

  const [currentPassword, setCurrentPassword] =
    useState('');

  const [newPassword, setNewPassword] =
    useState('');

  const [confirmPassword, setConfirmPassword] =
    useState('');

  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;

    async function load() {
      try {
        const result = await api(
          '/auth/settings',
          { token }
        );

        if (!active) return;

        setAccount(result);
        setLanguage(result.language || 'english');

      } catch (err) {
        if (active) setError(err.message);
      } finally {
        if (active) setLoading(false);
      }
    }

    load();

    return () => {
      active = false;
    };
  }, [token, api]);

  async function savePreferences(event) {
    event.preventDefault();

    if (busy) return;

    setBusy(true);
    setError('');
    setSuccess('');

    try {
      await api('/auth/settings', {
        token,
        method: 'PATCH',
        body: JSON.stringify({ language })
      });

      setSuccess('Language preference saved.');

    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function changePassword(event) {
    event.preventDefault();

    if (busy) return;

    setError('');
    setSuccess('');

    if (newPassword.length < 10) {
      setError(
        'Password must contain at least 10 characters.'
      );
      return;
    }

    if (newPassword !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    if (currentPassword === newPassword) {
      setError(
        'New password must be different.'
      );
      return;
    }

    setBusy(true);

    try {
      await api('/auth/change-password', {
        token,
        method: 'POST',
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword
        })
      });

      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');

      window.alert(
        'Password changed successfully. ' +
        'Please sign in with your new password.'
      );

      onLogout();

    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mr-container">

      <div className="mr-banner">
        <div>
          <h2>Account settings</h2>
          <p>
            Manage your account, preferences
            and security.
          </p>
        </div>
      </div>

      {error && (
        <div className="mr-error">{error}</div>
      )}

      {success && (
        <div className="as-success">
          <CheckCircle size={18}/>
          {success}
        </div>
      )}

      {loading ? (
        <p>Loading account settings...</p>
      ) : account ? (
        <>
          <section className="as-card">

            <div className="as-heading">
              <div className="as-icon">
                <User size={24}/>
              </div>
              <div>
                <h3>Account information</h3>
                <p>Your registered account details.</p>
              </div>
            </div>

            <div className="as-grid">
              {[
                ['Full name', account.full_name],
                ['Email', account.email],
                ['Account ID', account.user_id],
                ['Role', account.role],
                ['Organization', account.organization],
                ['Designation', account.designation],
                [
                  'Authorization',
                  account.authorization_status
                ]
              ].filter(([, value]) =>
                value
              ).map(([label, value]) => (
                <div key={label}>
                  <small>{label}</small>
                  <strong>{value}</strong>
                </div>
              ))}
            </div>

          </section>

          <section className="as-card">

            <div className="as-heading">
              <div className="as-icon">
                <Languages size={24}/>
              </div>
              <div>
                <h3>Language preference</h3>
                <p>
                  Save your preferred
                  communication language.
                </p>
              </div>
            </div>

            <form
              className="as-form"
              onSubmit={savePreferences}
            >
              <label>
                Preferred language
                <select
                  value={language}
                  disabled={busy}
                  onChange={e =>
                    setLanguage(e.target.value)
                  }
                >
                  <option value="english">
                    English
                  </option>
                  <option value="tamil">
                    தமிழ் — Tamil
                  </option>
                  <option value="tanglish">
                    Tanglish
                  </option>
                </select>
              </label>

              <button
                className="as-primary"
                disabled={busy}
                type="submit"
              >
                <Save size={17}/>
                Save preferences
              </button>
            </form>

            <small className="as-muted">
              This saves your preference.
              Automatic interface translation
              is not currently enabled.
            </small>

          </section>

          <section className="as-card">

            <div className="as-heading">
              <div className="as-icon">
                <Lock size={24}/>
              </div>
              <div>
                <h3>Change password</h3>
                <p>Keep your account secure.</p>
              </div>
            </div>

            <form
              className="as-form"
              onSubmit={changePassword}
            >
              <label>
                Current password
                <input
                  type="password"
                  autoComplete="current-password"
                  required
                  maxLength={256}
                  disabled={busy}
                  value={currentPassword}
                  onChange={e =>
                    setCurrentPassword(e.target.value)
                  }
                />
              </label>

              <label>
                New password
                <input
                  type="password"
                  autoComplete="new-password"
                  required
                  minLength={10}
                  maxLength={256}
                  disabled={busy}
                  value={newPassword}
                  onChange={e =>
                    setNewPassword(e.target.value)
                  }
                />
              </label>

              <label>
                Confirm new password
                <input
                  type="password"
                  autoComplete="new-password"
                  required
                  minLength={10}
                  maxLength={256}
                  disabled={busy}
                  value={confirmPassword}
                  onChange={e =>
                    setConfirmPassword(e.target.value)
                  }
                />
              </label>

              <button
                className="as-primary"
                disabled={busy}
                type="submit"
              >
                <ShieldCheck size={18}/>
                {busy
                  ? 'Please wait...'
                  : 'Update password'}
              </button>
            </form>

          </section>

          <section className="as-card">

            <div className="as-heading">
              <div className="as-icon">
                <ShieldCheck size={24}/>
              </div>
              <div>
                <h3>Account security</h3>
                <p>
                  Role-based access and authenticated
                  account management.
                </p>
              </div>
            </div>

            <div className="as-security">
              <span>Password hashing enabled</span>
              <span>Role-based authorization</span>
              <span>Trial-scoped administrator access</span>
              <span>Bearer token authentication</span>
            </div>

            <button
              className="as-logout"
              disabled={busy}
              onClick={() => {
                if (window.confirm('Sign out now?')) {
                  onLogout();
                }
              }}
            >
              <LogOut size={18}/>
              Sign out
            </button>

          </section>
        </>
      ) : (
        <div className="mr-empty">
          Account settings could not be loaded.
        </div>
      )}

    </div>
  );
}
