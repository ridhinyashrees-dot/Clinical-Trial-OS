
import React, { useEffect, useState } from 'react';
import {
  Plus, Pencil, Trash2, Activity,
  ShieldCheck, ClipboardList, X, Save
} from 'lucide-react';

import './medical-records.css';

const categories = {
  condition: 'Medical condition',
  allergy: 'Allergy',
  medical_history: 'Medical history',
  surgery: 'Surgery',
  hospitalization: 'Hospitalization',
  other: 'Other'
};

const emptyForm = {
  category: 'condition',
  title: '',
  description: '',
  record_date: '',
  status: 'unknown'
};

export default function MedicalRecords({ token, api }) {
  const [records, setRecords] = useState([]);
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
      const result = await api('/patient/medical-records', {
        token
      });

      setRecords(result);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
  }, [token]);

  function addRecord() {
    setEditing(null);
    setForm({ ...emptyForm });
    setShowForm(true);
    setError('');
    setSuccess('');
  }

  function editRecord(record) {
    setEditing(record.record_id);

    setForm({
      category: record.category,
      title: record.title,
      description: record.description || '',
      record_date: record.record_date || '',
      status: record.status || 'unknown'
    });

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

  async function saveRecord(e) {
    e.preventDefault();

    if (busy) return;

    setBusy(true);
    setError('');
    setSuccess('');

    try {
      const path = editing
        ? `/patient/medical-records/${editing}`
        : '/patient/medical-records';

      await api(path, {
        token,
        method: editing ? 'PUT' : 'POST',
        body: JSON.stringify({
          ...form,
          title: form.title.trim(),
          record_date: form.record_date || null
        })
      });

      setSuccess(
        editing
          ? 'Medical record updated successfully.'
          : 'Medical record added successfully.'
      );

      setShowForm(false);
      setEditing(null);
      setForm({ ...emptyForm });

      await refresh();

    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function deleteRecord(record) {
    if (busy) return;

    if (!window.confirm(
      `Delete "${record.title}" from your medical records?`
    )) return;

    setBusy(true);
    setError('');
    setSuccess('');

    try {
      await api(
        `/patient/medical-records/${record.record_id}`,
        {
          token,
          method: 'DELETE'
        }
      );

      setSuccess('Medical record deleted successfully.');

      await refresh();

    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const visibleRecords = records.filter(
    record =>
      filter === 'all' ||
      record.category === filter
  );

  return (
    <div className="mr-container">

      <div className="mr-banner">
        <div>
          <h2>Your medical history</h2>
          <p>
            Manage your health conditions, allergies
            and previous medical history.
          </p>
        </div>

        <button
          onClick={addRecord}
          disabled={busy}
        >
          <Plus size={18} /> Add record
        </button>
      </div>

      <div className="mr-stats">

        <article>
          <Activity size={25} />
          <span>Medical conditions</span>
          <strong>
            {records.filter(
              r => r.category === 'condition'
            ).length}
          </strong>
        </article>

        <article>
          <ShieldCheck size={25} />
          <span>Allergies</span>
          <strong>
            {records.filter(
              r => r.category === 'allergy'
            ).length}
          </strong>
        </article>

        <article>
          <ClipboardList size={25} />
          <span>Total records</span>
          <strong>{records.length}</strong>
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
          onSubmit={saveRecord}
        >
          <div className="mr-form-header">
            <h3>
              {editing ? 'Edit record' : 'Add medical record'}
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
              Record category
              <select
                name="category"
                value={form.category}
                onChange={updateField}
              >
                {Object.entries(categories).map(
                  ([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  )
                )}
              </select>
            </label>

            <label>
              Record title
              <input
                name="title"
                value={form.title}
                onChange={updateField}
                minLength={2}
                maxLength={200}
                placeholder="Example: Asthma"
                required
              />
            </label>

            <label>
              Record date
              <input
                type="date"
                name="record_date"
                value={form.record_date}
                onChange={updateField}
              />
            </label>

            <label>
              Status
              <select
                name="status"
                value={form.status}
                onChange={updateField}
              >
                <option value="active">Active</option>
                <option value="resolved">Resolved</option>
                <option value="unknown">Unknown</option>
              </select>
            </label>

          </div>

          <label>
            Description
            <textarea
              name="description"
              value={form.description}
              onChange={updateField}
              maxLength={3000}
              placeholder="Enter relevant medical history..."
              rows={4}
            />
          </label>

          <button
            className="mr-save"
            type="submit"
            disabled={busy}
          >
            <Save size={17} />
            {busy ? 'Saving...' : 'Save record'}
          </button>

        </form>
      )}

      <div className="mr-toolbar">
        <h3>Medical records</h3>

        <select
          aria-label="Filter records"
          value={filter}
          onChange={e => setFilter(e.target.value)}
        >
          <option value="all">All categories</option>

          {Object.entries(categories).map(
            ([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            )
          )}
        </select>
      </div>

      {loading ? (
        <p>Loading medical records...</p>
      ) : visibleRecords.length === 0 ? (
        <div className="mr-empty">
          <ClipboardList size={42} />
          <h3>No medical records found</h3>
          <p>Add a record to maintain your medical history.</p>
        </div>
      ) : (
        visibleRecords.map(record => (
          <article
            className="mr-record"
            key={record.record_id}
          >

            <div className="mr-icon">
              <Activity size={24} />
            </div>

            <div className="mr-record-info">

              <small>
                {categories[record.category]}
              </small>

              <h3>{record.title}</h3>

              <p>{record.description || 'No description'}</p>

              <div className="mr-tags">
                <span>{record.status}</span>
                <span>
                  {record.record_date || 'Date not specified'}
                </span>
                <span>
                  {record.verification_status || 'unverified'}
                </span>
              </div>

              <small>Patient-reported information</small>

            </div>

            <div className="mr-record-actions">
              <button
                disabled={busy}
                onClick={() => editRecord(record)}
                aria-label="Edit record"
              >
                <Pencil size={17} />
              </button>

              <button
                disabled={busy}
                onClick={() => deleteRecord(record)}
                aria-label="Delete record"
              >
                <Trash2 size={17} />
              </button>
            </div>

          </article>
        ))
      )}

      <div className="mr-notice">
        <ShieldCheck size={22} />
        Patient-reported records require clinical verification.
        Use fictional medical information in this prototype.
      </div>

    </div>
  );
}
