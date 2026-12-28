
import React, { useEffect, useState } from 'react';

import {
  CalendarDays, CalendarCheck, Clock,
  Plus, X, Save, RefreshCw, ShieldCheck
} from 'lucide-react';

import './medical-records.css';

const appointmentTypes = {
  initial_consultation: 'Initial consultation',
  screening: 'Eligibility screening',
  document_verification: 'Document verification',
  follow_up: 'Follow-up visit',
  other: 'Other'
};

const statuses = {
  requested: 'Pending confirmation',
  confirmed: 'Confirmed',
  rescheduled: 'Rescheduled',
  declined: 'Declined',
  cancelled: 'Cancelled',
  completed: 'Completed'
};

const emptyForm = {
  application_id: '',
  appointment_type: 'initial_consultation',
  preferred_at: '',
  reason: ''
};

function formatDate(value) {
  if (!value) return 'Not scheduled';

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return 'Invalid date';
  }

  return date.toLocaleString('en-IN', {
    dateStyle: 'medium',
    timeStyle: 'short'
  });
}

function localInputDate(value) {
  if (!value) return '';

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return '';

  const local = new Date(
    date.getTime() -
    date.getTimezoneOffset() * 60000
  );

  return local.toISOString().slice(0, 16);
}

export default function Appointments({
  token,
  api,
  isPatient,
  applications = []
}) {

  const [appointments, setAppointments] = useState([]);
  const [form, setForm] = useState({ ...emptyForm });
  const [showForm, setShowForm] = useState(false);
  const [selected, setSelected] = useState(null);
  const [filter, setFilter] = useState('all');
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [review, setReview] = useState({
    decision: 'confirmed',
    scheduled_at: '',
    location: '',
    note: ''
  });

  const endpoint = isPatient
    ? '/patient/appointments'
    : '/admin/appointments';

  const activeApplications = applications.filter(
    a => ![
      'rejected',
      'withdrawn',
      'completed'
    ].includes(a.status)
  );

  async function refresh() {
    try {
      const result = await api(endpoint, { token });

      setAppointments(result);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();

    const interval = setInterval(refresh, 15000);

    return () => clearInterval(interval);
  }, [token, endpoint]);

  function updateField(e) {
    const { name, value } = e.target;

    setForm(old => ({
      ...old,
      [name]: value
    }));
  }

  function updateReview(e) {
    const { name, value } = e.target;

    setReview(old => ({
      ...old,
      [name]: value
    }));
  }

  function openRequest() {
    setForm({
      ...emptyForm,
      application_id:
        activeApplications[0]?.application_id || ''
    });

    setError('');
    setSuccess('');
    setShowForm(true);
  }

  async function requestAppointment(e) {
    e.preventDefault();

    if (busy) return;

    setError('');
    setSuccess('');

    const preferred = new Date(form.preferred_at);

    if (
      Number.isNaN(preferred.getTime()) ||
      preferred.getTime() <= Date.now()
    ) {
      setError('Select a valid future date and time.');
      return;
    }

    if (!form.application_id) {
      setError('Select a clinical trial application.');
      return;
    }

    setBusy(true);

    try {
      await api('/patient/appointments', {
        token,
        method: 'POST',
        body: JSON.stringify({
          ...form,
          preferred_at: preferred.toISOString(),
          reason: form.reason.trim()
        })
      });

      setSuccess(
        'Appointment requested. Awaiting doctor confirmation.'
      );

      setShowForm(false);
      setForm({ ...emptyForm });

      await refresh();

    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function cancelAppointment(appointment) {
    if (busy) return;

    if (!window.confirm(
      'Are you sure you want to cancel this appointment?'
    )) return;

    setBusy(true);
    setError('');
    setSuccess('');

    try {
      await api(
        `/patient/appointments/${appointment.appointment_id}/cancel`,
        {
          token,
          method: 'PATCH'
        }
      );

      setSuccess('Appointment cancelled successfully.');

      await refresh();

    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function openReview(appointment, decision) {
    setSelected(appointment);

    setReview({
      decision,
      scheduled_at: localInputDate(
        appointment.scheduled_at ||
        appointment.preferred_at
      ),
      location: appointment.location || '',
      note: ''
    });

    setError('');
    setSuccess('');
  }

  async function submitReview(e) {
    e.preventDefault();

    if (busy || !selected) return;

    setError('');
    setSuccess('');

    const needsSchedule = [
      'confirmed',
      'rescheduled'
    ].includes(review.decision);

    let scheduledAt = null;

    if (needsSchedule) {
      const date = new Date(review.scheduled_at);

      if (
        Number.isNaN(date.getTime()) ||
        date.getTime() <= Date.now()
      ) {
        setError('Select a valid future date and time.');
        return;
      }

      if (!review.location.trim()) {
        setError('Enter the appointment location.');
        return;
      }

      scheduledAt = date.toISOString();
    }

    setBusy(true);

    try {
      await api(
        `/admin/appointments/${selected.appointment_id}/review`,
        {
          token,
          method: 'PATCH',
          body: JSON.stringify({
            decision: review.decision,
            scheduled_at: scheduledAt,
            location: review.location.trim(),
            note: review.note.trim()
          })
        }
      );

      setSuccess(
        `Appointment ${review.decision} successfully.`
      );

      setSelected(null);

      await refresh();

    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const pendingCount = appointments.filter(
    a => a.status === 'requested'
  ).length;

  const upcomingCount = appointments.filter(
    a =>
      ['confirmed', 'rescheduled'].includes(a.status) &&
      new Date(a.scheduled_at).getTime() > Date.now()
  ).length;

  const completedCount = appointments.filter(
    a => a.status === 'completed'
  ).length;

  const visibleAppointments = appointments.filter(
    a => filter === 'all' || a.status === filter
  );

  return (
    <div className="mr-container">

      <div className="mr-banner">
        <div>
          <h2>
            {isPatient
              ? 'Your appointments'
              : 'Appointment management'}
          </h2>

          <p>
            {isPatient
              ? 'Request and track clinical trial appointments.'
              : 'Review and coordinate patient appointments.'}
          </p>
        </div>

        {isPatient ? (
          <button
            onClick={openRequest}
            disabled={busy || !activeApplications.length}
          >
            <Plus size={18} />
            Request appointment
          </button>
        ) : (
          <button onClick={refresh} disabled={busy}>
            <RefreshCw size={18} />
            Refresh
          </button>
        )}
      </div>

      {isPatient && !activeApplications.length && (
        <div className="mr-notice">
          <CalendarDays size={22} />
          Apply for a clinical trial before requesting
          a trial-related appointment.
        </div>
      )}

      <div className="mr-stats">

        <article>
          <Clock size={25} />
          <span>Pending confirmation</span>
          <strong>{pendingCount}</strong>
        </article>

        <article>
          <CalendarDays size={25} />
          <span>Upcoming appointments</span>
          <strong>{upcomingCount}</strong>
        </article>

        <article>
          <CalendarCheck size={25} />
          <span>Completed appointments</span>
          <strong>{completedCount}</strong>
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

      {isPatient && showForm && (
        <form
          className="mr-form"
          onSubmit={requestAppointment}
        >

          <div className="mr-form-header">
            <h3>Request appointment</h3>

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
              Clinical trial application

              <select
                name="application_id"
                value={form.application_id}
                onChange={updateField}
                required
              >
                <option value="">
                  Select application
                </option>

                {activeApplications.map(a => (
                  <option
                    key={a.application_id}
                    value={a.application_id}
                  >
                    {a.trial_title || a.trial_id}
                    {' — '}
                    {a.application_id}
                  </option>
                ))}
              </select>
            </label>

            <label>
              Appointment type

              <select
                name="appointment_type"
                value={form.appointment_type}
                onChange={updateField}
              >
                {Object.entries(appointmentTypes).map(
                  ([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  )
                )}
              </select>
            </label>

            <label>
              Preferred date and time

              <input
                type="datetime-local"
                name="preferred_at"
                min={localInputDate(new Date())}
                value={form.preferred_at}
                onChange={updateField}
                required
              />
            </label>

          </div>

          <label>
            Reason for appointment

            <textarea
              name="reason"
              value={form.reason}
              onChange={updateField}
              minLength={3}
              maxLength={1000}
              rows={4}
              required
              placeholder="Describe the purpose of your visit..."
            />
          </label>

          <button
            className="mr-save"
            type="submit"
            disabled={busy}
          >
            <CalendarDays size={18} />
            {busy ? 'Submitting...' : 'Submit request'}
          </button>

        </form>
      )}

      {!isPatient && selected && (
        <form
          className="mr-form"
          onSubmit={submitReview}
        >

          <div className="mr-form-header">

            <h3>Review appointment</h3>

            <button
              type="button"
              disabled={busy}
              onClick={() => setSelected(null)}
              aria-label="Close review"
            >
              <X size={20} />
            </button>

          </div>

          <p>
            <strong>Patient:</strong>{' '}
            {selected.patient_id}
          </p>

          <p>
            <strong>Trial:</strong>{' '}
            {selected.trial_id}
          </p>

          <p>
            <strong>Preferred time:</strong>{' '}
            {formatDate(selected.preferred_at)}
          </p>

          <p>
            <strong>Decision:</strong>{' '}
            {statuses[review.decision]}
          </p>

          {['confirmed', 'rescheduled'].includes(
            review.decision
          ) && (
            <div className="mr-form-grid">

              <label>
                Scheduled date and time

                <input
                  type="datetime-local"
                  name="scheduled_at"
                  min={localInputDate(new Date())}
                  value={review.scheduled_at}
                  onChange={updateReview}
                  required
                />
              </label>

              <label>
                Appointment location

                <input
                  name="location"
                  value={review.location}
                  onChange={updateReview}
                  maxLength={500}
                  placeholder="Hospital, department or room"
                  required
                />
              </label>

            </div>
          )}

          <label>
            Note to patient

            <textarea
              name="note"
              value={review.note}
              onChange={updateReview}
              maxLength={1000}
              rows={4}
              placeholder="Instructions or reason for the decision..."
            />
          </label>

          <button
            className="mr-save"
            type="submit"
            disabled={busy}
          >
            <Save size={18} />
            {busy ? 'Saving...' : 'Save decision'}
          </button>

        </form>
      )}

      <div className="mr-toolbar">

        <h3>Appointments</h3>

        <select
          value={filter}
          onChange={e => setFilter(e.target.value)}
          aria-label="Filter appointments"
        >
          <option value="all">All appointments</option>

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
        <p>Loading appointments...</p>
      ) : visibleAppointments.length === 0 ? (
        <div className="mr-empty">
          <CalendarDays size={42} />
          <h3>No appointments found</h3>
          <p>Appointments will appear here when requested.</p>
        </div>
      ) : (
        visibleAppointments.map(appointment => (

          <article
            className="mr-record"
            key={appointment.appointment_id}
          >

            <div className="mr-icon">
              <CalendarDays size={24} />
            </div>

            <div className="mr-record-info">

              <small>{appointment.appointment_id}</small>

              <h3>
                {appointmentTypes[
                  appointment.appointment_type
                ] || 'Appointment'}
              </h3>

              {!isPatient && (
                <p>
                  <strong>Patient:</strong>{' '}
                  {appointment.patient_id}
                </p>
              )}

              <p>
                <strong>Trial:</strong>{' '}
                {appointment.trial_id}
              </p>

              <p>
                <strong>Preferred time:</strong>{' '}
                {formatDate(appointment.preferred_at)}
              </p>

              <p>
                <strong>Scheduled time:</strong>{' '}
                {formatDate(appointment.scheduled_at)}
              </p>

              <p>
                <strong>Location:</strong>{' '}
                {appointment.location || 'Not assigned'}
              </p>

              <p>
                <strong>Reason:</strong>{' '}
                {appointment.reason}
              </p>

              {appointment.review_note && (
                <p>
                  <strong>Doctor note:</strong>{' '}
                  {appointment.review_note}
                </p>
              )}

              <div className="mr-tags">
                <span>
                  {statuses[appointment.status] ||
                    appointment.status}
                </span>
              </div>

              <div className="apt-actions">

                {isPatient && [
                  'requested',
                  'confirmed',
                  'rescheduled'
                ].includes(appointment.status) && (
                  <button
                    className="apt-danger"
                    disabled={busy}
                    onClick={() =>
                      cancelAppointment(appointment)
                    }
                  >
                    Cancel appointment
                  </button>
                )}

                {!isPatient && (
                  <>
                    {[
                      'requested',
                      'rescheduled'
                    ].includes(appointment.status) && (
                      <button
                        disabled={busy}
                        onClick={() =>
                          openReview(appointment, 'confirmed')
                        }
                      >
                        Confirm
                      </button>
                    )}

                    {[
                      'requested',
                      'confirmed',
                      'rescheduled'
                    ].includes(appointment.status) && (
                      <>
                        <button
                          disabled={busy}
                          onClick={() =>
                            openReview(
                              appointment,
                              'rescheduled'
                            )
                          }
                        >
                          Reschedule
                        </button>

                        <button
                          className="apt-danger"
                          disabled={busy}
                          onClick={() =>
                            openReview(
                              appointment,
                              'declined'
                            )
                          }
                        >
                          Decline
                        </button>
                      </>
                    )}

                    {[
                      'confirmed',
                      'rescheduled'
                    ].includes(appointment.status) &&
                      appointment.scheduled_at &&
                      new Date(
                        appointment.scheduled_at
                      ).getTime() <= Date.now() && (
                        <button
                          disabled={busy}
                          onClick={() =>
                            openReview(
                              appointment,
                              'completed'
                            )
                          }
                        >
                          Mark completed
                        </button>
                      )}
                  </>
                )}

              </div>

            </div>

          </article>

        ))
      )}

      <div className="mr-notice">
        <ShieldCheck size={22} />
        Appointment confirmation does not establish
        clinical trial eligibility or enrollment.
        Use fictional information in this prototype.
      </div>

    </div>
  );
}
