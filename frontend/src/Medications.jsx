
import React, { useEffect, useState } from 'react';

import {
  Pill, Plus, Pencil, Trash2,
  Activity, History, Save, X, ShieldCheck
} from 'lucide-react';

import './medical-records.css';

const emptyForm = {
  medicine_name: '',
  dosage: '',
  frequency: '',
  route: 'unknown',
  start_date: '',
  end_date: '',
  prescribed_by: '',
  reason: '',
  status: 'unknown',
  notes: ''
};

const routes = {
  oral: 'Oral',
  inhalation: 'Inhalation',
  injection: 'Injection',
  topical: 'Topical',
  other: 'Other',
  unknown: 'Unknown'
};

const statuses = {
  current: 'Current',
  completed: 'Completed',
  discontinued: 'Discontinued',
  unknown: 'Unknown'
};

export default function Medications({ token, api }) {

  const [medications, setMedications] = useState([]);
  const [form, setForm] = useState({ ...emptyForm });
  const [editing, setEditing] = useState(null);
  const [showForm, setShowForm] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [filter, setFilter] = useState('all');

  async function refresh() {
    try {
      const result = await api('/patient/medications', {
        token
      });

      setMedications(result);

    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
  }, [token]);

  function addMedication() {
    setEditing(null);
    setForm({ ...emptyForm });
    setShowForm(true);
    setError('');
    setSuccess('');
  }

  function editMedication(medication) {
    setEditing(medication.medication_id);

    setForm(
      Object.fromEntries(
        Object.entries(emptyForm).map(
          ([key, defaultValue]) => [
            key,
            medication[key] ?? defaultValue
          ]
        )
      )
    );

    setShowForm(true);
    setError('');
    setSuccess('');
  }

  function updateField(e) {
    const { name, value } = e.target;

    setForm(old => ({
      ...old,
      [name]: value
    }));
  }

  async function saveMedication(e) {
    e.preventDefault();

    if (busy) return;

    setError('');
    setSuccess('');

    if (form.medicine_name.trim().length < 2) {
      setError('Enter a valid medicine name.');
      return;
    }

    if (
      form.start_date &&
      form.end_date &&
      form.end_date < form.start_date
    ) {
      setError('End date cannot be before start date.');
      return;
    }

    setBusy(true);

    try {
      const path = editing
        ? `/patient/medications/${editing}`
        : '/patient/medications';

      await api(path, {
        token,
        method: editing ? 'PUT' : 'POST',
        body: JSON.stringify({
          ...form,
          medicine_name: form.medicine_name.trim(),
          start_date: form.start_date || null,
          end_date: form.end_date || null
        })
      });

      setSuccess(
        editing
          ? 'Medication record updated successfully.'
          : 'Medication record added successfully.'
      );

      setEditing(null);
      setForm({ ...emptyForm });
      setShowForm(false);

      await refresh();

    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function deleteMedication(medication) {
    if (busy) return;

    if (!window.confirm(
      `Delete the record for "${medication.medicine_name}"? This does not mean stopping the medicine.`
    )) return;

    setBusy(true);
    setError('');
    setSuccess('');

    try {
      await api(
        `/patient/medications/${medication.medication_id}`,
        {
          token,
          method: 'DELETE'
        }
      );

      setSuccess('Medication record deleted successfully.');

      await refresh();

    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const currentCount = medications.filter(
    m => m.status === 'current'
  ).length;

  const pastCount = medications.filter(
    m => ['completed', 'discontinued'].includes(m.status)
  ).length;

  const visibleMedications = medications.filter(
    medication =>
      filter === 'all' ||
      medication.status === filter
  );

  return (
    <div className="mr-container">

      <div className="mr-banner">
        <div>
          <h2>Your medications</h2>
          <p>
            Maintain your current and previous
            medication history.
          </p>
        </div>

        <button
          onClick={addMedication}
          disabled={busy}
        >
          <Plus size={18} />
          Add medication
        </button>
      </div>

      <div className="mr-stats">

        <article>
          <Pill size={25} />
          <span>Total medications</span>
          <strong>{medications.length}</strong>
        </article>

        <article>
          <Activity size={25} />
          <span>Current medications</span>
          <strong>{currentCount}</strong>
        </article>

        <article>
          <History size={25} />
          <span>Past medications</span>
          <strong>{pastCount}</strong>
        </article>

      </div>

      {error && (
        <div className="mr-error" role="alert">
          {error}
        </div>
      )}

      {success && (
        <div className="mr-success" role="status">
          {success}
        </div>
      )}

      {showForm && (
        <form
          className="mr-form"
          onSubmit={saveMedication}
        >

          <div className="mr-form-header">
            <h3>
              {editing
                ? 'Edit medication record'
                : 'Add medication record'}
            </h3>

            <button
              type="button"
              disabled={busy}
              onClick={() => setShowForm(false)}
              aria-label="Close form"
            >
              <X size={20} />
            </button>
          </div>

          <div className="mr-form-grid">

            <label>
              Medicine name
              <input
                name="medicine_name"
                value={form.medicine_name}
                onChange={updateField}
                minLength={2}
                maxLength={200}
                placeholder="Enter medicine name"
                required
              />
            </label>

            <label>
              Dosage
              <input
                name="dosage"
                value={form.dosage}
                onChange={updateField}
                maxLength={100}
                placeholder="As prescribed"
              />
            </label>

            <label>
              Frequency
              <input
                name="frequency"
                value={form.frequency}
                onChange={updateField}
                maxLength={200}
                placeholder="As prescribed"
              />
            </label>

            <label>
              Administration route
              <select
                name="route"
                value={form.route}
                onChange={updateField}
              >
                {Object.entries(routes).map(
                  ([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  )
                )}
              </select>
            </label>

            <label>
              Start date
              <input
                type="date"
                name="start_date"
                value={form.start_date}
                onChange={updateField}
              />
            </label>

            <label>
              End date
              <input
                type="date"
                name="end_date"
                value={form.end_date}
                onChange={updateField}
              />
            </label>

            <label>
              Prescribed by
              <input
                name="prescribed_by"
                value={form.prescribed_by}
                onChange={updateField}
                maxLength={200}
                placeholder="Clinician name"
              />
            </label>

            <label>
              Medication status
              <select
                name="status"
                value={form.status}
                onChange={updateField}
              >
                {Object.entries(statuses).map(
                  ([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  )
                )}
              </select>
            </label>

            <label>
              Reason for medication
              <input
                name="reason"
                value={form.reason}
                onChange={updateField}
                maxLength={500}
                placeholder="Reported reason"
              />
            </label>

          </div>

          <label>
            Additional notes
            <textarea
              name="notes"
              value={form.notes}
              onChange={updateField}
              maxLength={2000}
              rows={4}
              placeholder="Enter relevant medication history..."
            />
          </label>

          <button
            className="mr-save"
            type="submit"
            disabled={busy}
          >
            <Save size={17} />
            {busy ? 'Saving...' : 'Save medication'}
          </button>

        </form>
      )}

      <div className="mr-toolbar">

        <h3>Medication history</h3>

        <select
          aria-label="Filter medications"
          value={filter}
          onChange={e => setFilter(e.target.value)}
        >
          <option value="all">All medications</option>

          {Object.entries(statuses).map(
            ([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            )
          )}
        </select>

      </div>

      {loading ? (
        <p>Loading medications...</p>
      ) : visibleMedications.length === 0 ? (
        <div className="mr-empty">
          <Pill size={42} />
          <h3>No medication records found</h3>
          <p>
            Add your medication history using
            the Add medication button.
          </p>
        </div>
      ) : (
        visibleMedications.map(medication => (

          <article
            className="mr-record"
            key={medication.medication_id}
          >

            <div className="mr-icon">
              <Pill size={24} />
            </div>

            <div className="mr-record-info">

              <small>
                {routes[medication.route] || 'Unknown route'}
              </small>

              <h3>{medication.medicine_name}</h3>

              <p>
                <strong>Dosage:</strong>{' '}
                {medication.dosage || 'Not specified'}
              </p>

              <p>
                <strong>Frequency:</strong>{' '}
                {medication.frequency || 'Not specified'}
              </p>

              {medication.reason && (
                <p>
                  <strong>Reason:</strong>{' '}
                  {medication.reason}
                </p>
              )}

              {medication.prescribed_by && (
                <p>
                  <strong>Prescribed by:</strong>{' '}
                  {medication.prescribed_by}
                </p>
              )}

              <p>
                <strong>Start date:</strong>{' '}
                {medication.start_date || 'Not specified'}
              </p>

              <p>
                <strong>End date:</strong>{' '}
                {medication.end_date || 'Not specified'}
              </p>

              {medication.notes && (
                <p>
                  <strong>Notes:</strong>{' '}
                  {medication.notes}
                </p>
              )}

              <div className="mr-tags">

                <span>
                  {statuses[medication.status] || 'Unknown'}
                </span>

                <span>
                  {medication.verification_status || 'unverified'}
                </span>

              </div>

              <small>Patient-reported medication record</small>

            </div>

            <div className="mr-record-actions">

              <button
                disabled={busy}
                onClick={() => editMedication(medication)}
                title="Edit medication record"
                aria-label="Edit medication record"
              >
                <Pencil size={17} />
              </button>

              <button
                disabled={busy}
                onClick={() => deleteMedication(medication)}
                title="Delete medication record"
                aria-label="Delete medication record"
              >
                <Trash2 size={17} />
              </button>

            </div>

          </article>

        ))
      )}

      <div className="mr-notice">
        <ShieldCheck size={22} />
        This page records medication history only.
        Do not start, stop or change medication based
        on this application. Clinical verification is
        required. Use fictional information in this prototype.
      </div>

    </div>
  );
}
