import React, { useEffect, useState, lazy, Suspense } from 'react';

import {
  Upload, FileText, Image, Eye,
  Download, Trash2, X, ShieldCheck
} from 'lucide-react';

import './medical-records.css';
import './scans-reports.css';

const PdfPreview = lazy(() => import('./PdfPreview'));

const API_URL =
  import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';

const categories = {
  blood_test: 'Blood test',
  xray: 'X-ray',
  ct_scan: 'CT scan',
  pft: 'Pulmonary function test',
  mri: 'MRI scan',
  prescription: 'Prescription',
  other: 'Other'
};

const emptyForm = {
  report_name: '',
  category: 'blood_test',
  report_date: ''
};

export default function ScansReports({ token, api }) {
  const [reports, setReports] = useState([]);
  const [form, setForm] = useState({ ...emptyForm });
  const [file, setFile] = useState(null);
  const [showForm, setShowForm] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [filter, setFilter] = useState('all');
  const [preview, setPreview] = useState(null);

  async function refresh() {
    try {
      const result = await api('/patient/reports', {
        token
      });

      setReports(result);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
  }, [token]);

  useEffect(() => {
    return () => {
      if (preview?.url) {
        URL.revokeObjectURL(preview.url);
      }
    };
  }, [preview]);

  function updateField(e) {
    const { name, value } = e.target;

    setForm(old => ({
      ...old,
      [name]: value
    }));
  }

  function openUpload() {
    setForm({ ...emptyForm });
    setFile(null);
    setError('');
    setSuccess('');
    setShowForm(true);
  }

  async function uploadReport(e) {
    e.preventDefault();

    if (busy) return;

    setError('');
    setSuccess('');

    if (!file) {
      setError('Please select a report file.');
      return;
    }

    if (![
      'application/pdf',
      'image/jpeg',
      'image/png'
    ].includes(file.type)) {
      setError('Only PDF, JPG and PNG files are supported.');
      return;
    }

    if (file.size > 10 * 1024 * 1024) {
      setError('File must not exceed 10 MiB.');
      return;
    }

    setBusy(true);

    try {
      const params = new URLSearchParams({
        report_name: form.report_name.trim(),
        category: form.category
      });

      if (form.report_date) {
        params.set('report_date', form.report_date);
      }

      const body = new FormData();
      body.append('file', file);

      const response = await fetch(
        `${API_URL}/patient/reports?${params}`,
        {
          method: 'POST',
          headers: {
            Authorization: `Bearer ${token}`
          },
          body
        }
      );

      const result = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof result.detail === 'string'
            ? result.detail
            : 'Report upload failed.'
        );
      }

      setSuccess('Report uploaded successfully.');
      setShowForm(false);
      setForm({ ...emptyForm });
      setFile(null);

      await refresh();

    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function getReportBlob(report) {
    const response = await fetch(
      `${API_URL}/patient/reports/${report.report_id}/file`,
      {
        headers: {
          Authorization: `Bearer ${token}`
        }
      }
    );

    if (!response.ok) {
      throw new Error('Unable to retrieve report.');
    }

    return await response.blob();
  }

  async function viewReport(report) {
    if (busy) return;

    setBusy(true);
    setError('');

    try {
      const blob = await getReportBlob(report);
      const url = URL.createObjectURL(blob);

      setPreview({
        url,
        name: report.report_name,
        type: report.content_type
      });

    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function downloadReport(report) {
    if (busy) return;

    setBusy(true);
    setError('');

    try {
      const blob = await getReportBlob(report);
      const url = URL.createObjectURL(blob);

      const link = document.createElement('a');

      link.href = url;
      link.download = report.filename || 'report';

      document.body.appendChild(link);
      link.click();
      link.remove();

      setTimeout(() => {
        URL.revokeObjectURL(url);
      }, 1000);

    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function deleteReport(report) {
    if (busy) return;

    if (!window.confirm(
      `Delete "${report.report_name}" permanently?`
    )) return;

    setBusy(true);
    setError('');
    setSuccess('');

    try {
      await api(
        `/patient/reports/${report.report_id}`,
        {
          token,
          method: 'DELETE'
        }
      );

      setSuccess('Report deleted successfully.');

      await refresh();

    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function formatSize(size) {
    if (size >= 1024 * 1024) {
      return `${(size / (1024 * 1024)).toFixed(2)} MB`;
    }

    return `${(size / 1024).toFixed(1)} KB`;
  }

  const visibleReports = reports.filter(
    report =>
      filter === 'all' ||
      report.category === filter
  );

  return (
    <div className="mr-container">

      <div className="mr-banner">
        <div>
          <h2>Your scans & reports</h2>
          <p>
            Upload and manage your personal medical reports.
          </p>
        </div>

        <button onClick={openUpload} disabled={busy}>
          <Upload size={18} /> Upload report
        </button>
      </div>

      <div className="mr-stats">

        <article>
          <FileText size={25} />
          <span>Total reports</span>
          <strong>{reports.length}</strong>
        </article>

        <article>
          <FileText size={25} />
          <span>PDF reports</span>
          <strong>
            {reports.filter(
              r => r.content_type === 'application/pdf'
            ).length}
          </strong>
        </article>

        <article>
          <Image size={25} />
          <span>Scan images</span>
          <strong>
            {reports.filter(
              r => r.content_type?.startsWith('image/')
            ).length}
          </strong>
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
          onSubmit={uploadReport}
        >
          <div className="mr-form-header">
            <h3>Upload medical report</h3>

            <button
              type="button"
              disabled={busy}
              onClick={() => setShowForm(false)}
              aria-label="Close upload form"
            >
              <X size={20} />
            </button>
          </div>

          <div className="mr-form-grid">

            <label>
              Report name
              <input
                name="report_name"
                value={form.report_name}
                onChange={updateField}
                placeholder="Example: Vitamin D report"
                minLength={2}
                maxLength={200}
                required
              />
            </label>

            <label>
              Report category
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
              Report date
              <input
                type="date"
                name="report_date"
                value={form.report_date}
                onChange={updateField}
              />
            </label>

          </div>

          <label className="sr-upload-area">
            <Upload size={32} />

            <strong>
              {file ? file.name : 'Select medical report'}
            </strong>

            <span>PDF, JPG or PNG — Maximum 10 MiB</span>

            <input
              type="file"
              accept=".pdf,.jpg,.jpeg,.png"
              onChange={e => {
                setFile(e.target.files?.[0] || null);
              }}
              required
            />
          </label>

          <button
            className="mr-save"
            type="submit"
            disabled={busy}
          >
            <Upload size={17} />
            {busy ? 'Uploading...' : 'Upload report'}
          </button>

        </form>
      )}

      <div className="mr-toolbar">
        <h3>Uploaded reports</h3>

        <select
          aria-label="Filter reports"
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
        <p>Loading reports...</p>
      ) : visibleReports.length === 0 ? (
        <div className="mr-empty">
          <FileText size={42} />
          <h3>No reports found</h3>
          <p>Upload your personal medical reports here.</p>
        </div>
      ) : (
        visibleReports.map(report => (
          <article
            className="mr-record"
            key={report.report_id}
          >

            <div className="mr-icon">
              {report.content_type === 'application/pdf'
                ? <FileText size={24} />
                : <Image size={24} />
              }
            </div>

            <div className="mr-record-info">

              <small>{categories[report.category]}</small>

              <h3>{report.report_name}</h3>

              <p>{report.filename}</p>

              <div className="mr-tags">
                <span>{formatSize(report.size)}</span>
                <span>
                  {report.report_date || 'Date not specified'}
                </span>
                <span>
                  {report.verification_status || 'unverified'}
                </span>
              </div>

            </div>

            <div className="mr-record-actions">

              <button
                disabled={busy}
                onClick={() => viewReport(report)}
                title="View report"
                aria-label="View report"
              >
                <Eye size={18} />
              </button>

              <button
                disabled={busy}
                onClick={() => downloadReport(report)}
                title="Download report"
                aria-label="Download report"
              >
                <Download size={18} />
              </button>

              <button
                disabled={busy}
                onClick={() => deleteReport(report)}
                title="Delete report"
                aria-label="Delete report"
              >
                <Trash2 size={18} />
              </button>

            </div>

          </article>
        ))
      )}

      <div className="mr-notice">
        <ShieldCheck size={22} />
        Personal reports are not automatically shared
        with clinical trial investigators.
        Upload fictional medical reports only.
      </div>

      {preview && (
        <div className="sr-overlay">
          <section
            className="sr-preview"
            role="dialog"
            aria-modal="true"
            aria-label="Medical report preview"
          >
            <header>
              <h3>{preview.name}</h3>

              <button
                onClick={() => setPreview(null)}
                aria-label="Close preview"
              >
                <X size={22} />
              </button>
            </header>

            <div className="sr-preview-content">

              {preview.type === 'application/pdf' ? (
                <Suspense fallback={
                  <div role="status" aria-busy="true" style={{ padding: '40px', textAlign: 'center', color: '#64748b' }}>
                    Loading PDF preview...
                  </div>
                }>
                  <PdfPreview url={preview.url} />
                </Suspense>
              ) : (
                <img
                  src={preview.url}
                  alt={preview.name}
                />
              )}

            </div>
          </section>
        </div>
      )}

    </div>
  );
}
