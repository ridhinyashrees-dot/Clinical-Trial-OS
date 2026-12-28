
import React, { useEffect, useState } from 'react';
import { User, Save, ShieldCheck } from 'lucide-react';
import './patient-profile.css';

export default function PatientProfile({ token, api, onSaved }) {
  const [profile, setProfile] = useState(null);
  const [form, setForm] = useState({
    age: '',
    gender: '',
    phone: ''
  });

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  useEffect(() => {
    let active = true;

    async function loadProfile() {
      try {
        const result = await api('/patient/profile', { token });

        if (!active) return;

        setProfile(result);
        setForm({
          age: result.age ?? '',
          gender: result.gender ?? '',
          phone: result.phone ?? ''
        });
      } catch (err) {
        if (active) setError(err.message);
      } finally {
        if (active) setLoading(false);
      }
    }

    loadProfile();

    return () => {
      active = false;
    };
  }, [token]);

  function updateField(e) {
    const { name, value } = e.target;

    setForm(old => ({
      ...old,
      [name]: value
    }));

    setSuccess('');
  }

  async function saveProfile(e) {
    e.preventDefault();

    setSaving(true);
    setError('');
    setSuccess('');

    try {
      const result = await api('/patient/profile', {
        token,
        method: 'PATCH',
        body: JSON.stringify({
          age: Number(form.age),
          gender: form.gender.trim(),
          phone: form.phone.trim()
        })
      });

      setProfile(result);
      setSuccess('Profile updated successfully.');

      if (onSaved) onSaved();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return <p>Loading your profile...</p>;
  }

  if (!profile) {
    return <p role="alert">{error || 'Profile unavailable.'}</p>;
  }

  return (
    <div className="pp-container">

      <div className="pp-banner">
        <div className="pp-avatar">
          <User size={36} />
        </div>

        <div>
          <h2>{profile.full_name}</h2>
          <p>{profile.patient_id}</p>
          <span>Patient account</span>
        </div>
      </div>

      <form className="pp-form" onSubmit={saveProfile}>

        <h3>Personal information</h3>

        <div className="pp-grid">

          <label>
            Full name
            <input value={profile.full_name || ''} readOnly />
          </label>

          <label>
            Patient ID
            <input value={profile.patient_id || ''} readOnly />
          </label>

          <label>
            Email address
            <input value={profile.email || ''} readOnly />
          </label>

          <label>
            Age
            <input
              name="age"
              type="number"
              min="1"
              max="120"
              required
              value={form.age}
              onChange={updateField}
            />
          </label>

          <label>
            Gender
            <input
              name="gender"
              value={form.gender}
              onChange={updateField}
            />
          </label>

          <label>
            Phone number
            <input
              name="phone"
              type="tel"
              required
              value={form.phone}
              onChange={updateField}
            />
          </label>

        </div>

        {error && (
          <div className="pp-error" role="alert">{error}</div>
        )}

        {success && (
          <div className="pp-success" role="status">{success}</div>
        )}

        <button
          className="pp-save"
          type="submit"
          disabled={saving}
        >
          <Save size={18} />
          {saving ? 'Saving...' : 'Save changes'}
        </button>

      </form>

      <div className="pp-privacy">
        <ShieldCheck size={22} />
        <p>
          Your profile is linked to your patient account.
          Use fictional patient information in this prototype.
        </p>
      </div>

    </div>
  );
}
