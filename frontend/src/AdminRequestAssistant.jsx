
import React, { useEffect, useState } from 'react';
import {
  Bot,
  Send,
  FileText,
  MessageCircle,
  CheckCircle,
  Clock,
  X,
  RefreshCw,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';

import './request-assistant.css';

export default function AdminRequestAssistant({
  application,
  token,
  api,
  onClose,
}) {
  const [instruction, setInstruction] = useState('');
  const [messages, setMessages] = useState([]);
  const [drafts, setDrafts] = useState([]);
  const [requests, setRequests] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  async function refreshRequests() {
    try {
      const result = await api('/admin/requests', { token });

      setRequests(
        result.filter(
          item =>
            item.application_id === application.application_id
        )
      );
    } catch (err) {
      setError(err.message || 'Unable to load requests.');
    }
  }

  useEffect(() => {
    refreshRequests();

    const timer = setInterval(refreshRequests, 10000);

    return () => clearInterval(timer);
  }, [application.application_id, token]);

  async function interpret(e) {
    e.preventDefault();

    const text = instruction.trim();

    if (!text || busy) return;

    setBusy(true);
    setError('');
    setSuccess('');
    setInstruction('');

    setMessages(previous => [
      ...previous,
      { role: 'admin', text },
    ]);

    try {
      const result = await api(
        `/admin/applications/${application.application_id}/requests/interpret`,
        {
          token,
          method: 'POST',
          body: JSON.stringify({
            instruction: text,
          }),
        }
      );

      setMessages(previous => [
        ...previous,
        {
          role: 'assistant',
          text: result.clarification || result.summary,
        },
      ]);

      setDrafts(previous => [
        ...previous,
        ...(result.requests || []),
      ]);

      await refreshRequests();

    } catch (err) {
      setError(err.message || 'AI interpretation failed.');
      setInstruction(text);
    } finally {
      setBusy(false);
    }
  }

  async function confirmRequests(items) {
    if (!items.length || busy) return;

    setBusy(true);
    setError('');
    setSuccess('');

    let confirmed = 0;

    try {
      for (const item of items) {
        await api(
          `/admin/requests/${item.request_id}/confirm`,
          {
            token,
            method: 'POST',
          }
        );

        confirmed += 1;

        setDrafts(previous =>
          previous.filter(
            draft => draft.request_id !== item.request_id
          )
        );
      }

      setSuccess(
        `${confirmed} request(s) sent to the patient successfully.`
      );

      setMessages(previous => [
        ...previous,
        {
          role: 'assistant',
          text:
            `${confirmed} confirmed request(s) have been sent. ` +
            'I will track the patient responses here.',
        },
      ]);

    } catch (err) {
      setError(
        `${confirmed} request(s) confirmed. ` +
        (err.message || 'Unable to send remaining requests.')
      );
    } finally {
      await refreshRequests();
      setBusy(false);
    }
  }

  async function reviewResponse(requestId) {
    if (busy) return;

    setBusy(true);
    setError('');
    setSuccess('');

    try {
      await api(
        `/admin/requests/${requestId}/review`,
        {
          token,
          method: 'POST',
        }
      );

      setSuccess('Patient response marked as reviewed.');
      await refreshRequests();

    } catch (err) {
      setError(err.message || 'Unable to review response.');
    } finally {
      setBusy(false);
    }
  }

  const awaiting = requests.filter(
    item => item.status === 'awaiting_response'
  );

  const received = requests.filter(
    item => item.status === 'response_received'
  );

  const reviewed = requests.filter(
    item => item.status === 'reviewed'
  );

  const savedDrafts = requests.filter(
    item => item.status === 'draft'
  );

  const allDrafts = Array.from(
    new Map(
      [...savedDrafts, ...drafts].map(
        item => [item.request_id, item]
      )
    ).values()
  );

  function statusLabel(status) {
    return {
      draft: 'Awaiting confirmation',
      awaiting_response: 'Awaiting patient',
      response_received: 'Response received',
      reviewed: 'Reviewed',
    }[status] || status;
  }

  return (
    <div className="ra-overlay">
      <section
        className="ra-modal"
        role="dialog"
        aria-modal="true"
        aria-label="Research coordinator AI assistant"
      >
        <header className="ra-header">
          <div className="ra-brand-icon">
            <Bot size={28} />
          </div>

          <div className="ra-header-text">
            <h2>Research Coordinator AI</h2>
            <p>Intelligent patient coordination</p>
          </div>

          <button
            type="button"
            className="ra-close"
            onClick={onClose}
            disabled={busy}
            aria-label="Close assistant"
          >
            <X size={22} />
          </button>
        </header>

        <div className="ra-patient-banner">
          <ShieldCheck size={23} />

          <div>
            <strong>Selected patient application</strong>
            <p>
              {application.patient_id} · {application.trial_id}
            </p>
            <small>{application.application_id}</small>
          </div>
        </div>

        <div className="ra-stats">
          <div className="ra-stat ra-purple">
            <strong>{allDrafts.length}</strong>
            <span>Drafts</span>
          </div>

          <div className="ra-stat ra-orange">
            <strong>{awaiting.length}</strong>
            <span>Awaiting patient</span>
          </div>

          <div className="ra-stat ra-blue">
            <strong>{received.length}</strong>
            <span>Responses</span>
          </div>

          <div className="ra-stat ra-green">
            <strong>{reviewed.length}</strong>
            <span>Reviewed</span>
          </div>
        </div>

        <div className="ra-body">
          <div className="ra-chat">
            <div className="ra-welcome">
              <Sparkles size={23} />

              <div>
                <h3>How can I help you coordinate?</h3>

                <p>
                  Ask me to collect missing medical information
                  or request relevant documents from this patient.
                </p>
              </div>
            </div>

            {messages.length === 0 && (
              <div className="ra-suggestions">
                {[
                  'Request the latest laboratory report.',
                  'Ask about current medication history.',
                  'Request missing documents and symptom details.',
                ].map(text => (
                  <button
                    key={text}
                    type="button"
                    disabled={busy}
                    onClick={() => setInstruction(text)}
                  >
                    {text}
                  </button>
                ))}
              </div>
            )}

            {messages.map((item, index) => (
              <div
                key={index}
                className={`ra-message ${item.role}`}
              >
                <small>
                  {item.role === 'admin'
                    ? 'Research Coordinator'
                    : 'AI Assistant'}
                </small>

                <p>{item.text}</p>
              </div>
            ))}

            {busy && (
              <div className="ra-thinking">
                <RefreshCw
                  size={17}
                  className="ra-spin"
                />
                Processing your request...
              </div>
            )}

            {error && (
              <div className="ra-error">{error}</div>
            )}

            {success && (
              <div className="ra-success">{success}</div>
            )}

            <form
              className="ra-composer"
              onSubmit={interpret}
            >
              <textarea
                value={instruction}
                onChange={e =>
                  setInstruction(e.target.value)
                }
                placeholder="Tell the AI what information you need from this patient..."
                maxLength={2000}
                rows={3}
                disabled={busy}
              />

              <button
                type="submit"
                disabled={busy || !instruction.trim()}
                className="ra-primary"
              >
                <Send size={17} />
                Generate requests
              </button>
            </form>
          </div>

          <div className="ra-tracking">
            <div className="ra-section-heading">
              <h3>Request tracking</h3>

              <button
                type="button"
                className="ra-refresh"
                onClick={refreshRequests}
                aria-label="Refresh requests"
              >
                <RefreshCw size={18} />
              </button>
            </div>

            {allDrafts.length > 0 && (
              <div className="ra-draft-section">
                <h4>AI-generated request preview</h4>

                <p>
                  Verify each request before sending it to the patient.
                </p>

                {allDrafts.map(item => (
                  <article
                    className="ra-request-card"
                    key={item.request_id}
                  >
                    <div className="ra-request-title">
                      {item.kind === 'document'
                        ? <FileText size={21} />
                        : <MessageCircle size={21} />}

                      <div>
                        <strong>{item.title}</strong>
                        <small>
                          {item.kind === 'document'
                            ? 'Document request'
                            : 'Medical query'}
                        </small>
                      </div>
                    </div>

                    <p>{item.description}</p>

                    <button
                      type="button"
                      className="ra-secondary"
                      disabled={busy}
                      onClick={() => confirmRequests([item])}
                    >
                      Confirm this request
                    </button>
                  </article>
                ))}

                <button
                  type="button"
                  className="ra-primary"
                  disabled={busy}
                  onClick={() => confirmRequests(allDrafts)}
                >
                  <CheckCircle size={18} />
                  Confirm & send all requests
                </button>
              </div>
            )}

            {requests
              .filter(item => item.status !== 'draft')
              .map(item => (
                <article
                  className="ra-request-card"
                  key={item.request_id}
                >
                  <div className="ra-request-title">
                    {item.kind === 'document'
                      ? <FileText size={21} />
                      : <MessageCircle size={21} />}

                    <div>
                      <strong>{item.title}</strong>
                      <small>{item.request_id}</small>
                    </div>
                  </div>

                  <span
                    className={`ra-status ${item.status}`}
                  >
                    {item.status === 'awaiting_response'
                      ? <Clock size={14} />
                      : <CheckCircle size={14} />}

                    {statusLabel(item.status)}
                  </span>

                  <p>{item.description}</p>

                  {item.response && (
                    <div className="ra-response">
                      <small>Patient response</small>
                      <p>{item.response}</p>
                    </div>
                  )}

                  {item.document_id && (
                    <div className="ra-response">
                      <small>Linked document ID</small>
                      <p>{item.document_id}</p>
                    </div>
                  )}

                  {item.status === 'response_received' && (
                    <button
                      type="button"
                      className="ra-secondary"
                      disabled={busy}
                      onClick={() =>
                        reviewResponse(item.request_id)
                      }
                    >
                      Mark as reviewed
                    </button>
                  )}
                </article>
              ))}

            {!requests.length && !drafts.length && (
              <div className="ra-empty">
                <FileText size={35} />
                <p>No requests yet.</p>
                <small>
                  Generate your first patient request
                  using the AI assistant.
                </small>
              </div>
            )}
          </div>
        </div>

        <footer className="ra-footer">
          <ShieldCheck size={17} />
          AI-assisted coordination only.
          Final clinical decisions remain with authorized reviewers.
        </footer>
      </section>
    </div>
  );
}
