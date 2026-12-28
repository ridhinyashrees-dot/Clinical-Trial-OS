
import React, { useState, useEffect } from 'react';
import {
  Bot, FileText, MessageCircle, Send,
  CheckCircle, RefreshCw, Upload, X
} from 'lucide-react';

import './request-assistant.css';

export default function PatientRequestAssistant({
  token, api, onClose
}) {
  const [requests, setRequests] = useState([]);
  const [selected, setSelected] = useState(null);
  const [message, setMessage] = useState('');
  const [messages, setMessages] = useState([]);
  const [proposed, setProposed] = useState(null);
  const [file, setFile] = useState(null);
  const [documentId, setDocumentId] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  async function refresh() {
    try {
      const result = await api('/patient/requests', {
        token
      });
      setRequests(Array.isArray(result) ? result : []);
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 10000);
    return () => clearInterval(timer);
  }, [token]);

  function selectRequest(request) {
    setSelected(request.request_id);
    setMessages([]);
    setMessage('');
    setProposed(null);
    setFile(null);
    setDocumentId(null);
    setError('');
    setSuccess('');
  }

  const current = requests.find(
    r => r.request_id === selected
  );

  async function sendMessage() {
    if (!message.trim() || !current || busy) return;

    const text = message.trim();
    setBusy(true);
    setError('');
    setProposed(null);
    setMessage('');

    setMessages(old => [
      ...old,
      { role: 'patient', text }
    ]);

    try {
      const result = await api(
        `/patient/requests/${selected}/chat`,
        {
          token,
          method: 'POST',
          body: JSON.stringify({ message: text })
        }
      );

      setMessages(old => [
        ...old,
        { role: 'assistant', text: result.reply }
      ]);

      if (result.proposed_answers?.length) {
        setProposed(result.proposed_answers[0].response);
      }
    } catch (err) {
      setError(err.message);
      setMessage(text);
    } finally {
      setBusy(false);
    }
  }

  async function submitResponse(response) {
    if (!response?.trim() || busy) return;

    setBusy(true);
    setError('');

    try {
      await api(`/patient/requests/${selected}/respond`, {
        token,
        method: 'POST',
        body: JSON.stringify({ response })
      });

      setProposed(null);
      setMessage('');
      setSuccess('Your response has been sent to your research team.');
      await refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function uploadDocument() {
    if ((!file && !documentId) || !current || busy) return;

    setBusy(true);
    setError('');

    try {
      let id = documentId;

      if (!id) {
        const form = new FormData();
        form.append('file', file);

        const result = await api(
          `/patient/documents?trial_id=${encodeURIComponent(current.trial_id)}&document_name=${encodeURIComponent(current.title)}`,
          {
            token,
            method: 'POST',
            body: form
          }
        );

        id = result.document_id;

        if (!id) {
          throw new Error('Document ID was not returned.');
        }

        setDocumentId(id);
      }

      await api(`/patient/requests/${selected}/respond`, {
        token,
        method: 'POST',
        body: JSON.stringify({
          document_id: id
        })
      });

      setSuccess('Document submitted to your research team.');
      setFile(null);
      setDocumentId(null);
      await refresh();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const pending = requests.filter(
    r => r.status === 'awaiting_response'
  ).length;

  return (
    <div className="pra-overlay">
      <section className="pra-panel">

        <header className="pra-header">
          <Bot size={30} />
          <div>
            <h2>Patient Care Assistant</h2>
            <p>Requests from your clinical research team</p>
          </div>
          <button onClick={onClose} aria-label="Close">
            <X size={22} />
          </button>
        </header>

        <div className="pra-summary">
          <strong>{pending} pending requests</strong>
          <button onClick={refresh}>
            <RefreshCw size={16} /> Refresh
          </button>
        </div>

        <div className="pra-layout">

          <aside className="pra-requests">
            {requests.length === 0 && (
              <p>No requests available.</p>
            )}

            {requests.map(request => (
              <button
                key={request.request_id}
                disabled={busy}
                className={`pra-request ${
                  selected === request.request_id
                    ? 'active' : ''
                }`}
                onClick={() => selectRequest(request)}
              >
                {request.kind === 'document'
                  ? <FileText size={20} />
                  : <MessageCircle size={20} />}

                <div>
                  <strong>{request.title}</strong>
                  <small>{request.trial_id}</small>
                  <small>
                    {request.status.replaceAll('_', ' ')}
                  </small>
                </div>
              </button>
            ))}
          </aside>

          <div className="pra-content">

            {error && (
              <div className="pra-error">{error}</div>
            )}

            {success && (
              <div className="pra-success">{success}</div>
            )}

            {!current ? (
              <div className="pra-empty">
                <Bot size={48} />
                <h3>How can I help you?</h3>
                <p>Select a request to continue.</p>
              </div>
            ) : (
              <>
                <h3>{current.title}</h3>
                <p>{current.description}</p>

                {current.status !== 'awaiting_response' ? (
                  <div className="pra-success">
                    <CheckCircle size={20} />
                    Your response has been submitted.
                    {current.response && (
                      <p>{current.response}</p>
                    )}
                  </div>
                ) : current.kind === 'document' ? (
                  <div className="pra-upload">
                    <Upload size={30} />
                    <h4>Upload requested document</h4>
                    <p>Accepted formats: PDF, JPG and PNG.</p>

                    <input
                      type="file"
                      accept=".pdf,.jpg,.jpeg,.png"
                      disabled={busy || !!documentId}
                      onChange={e => {
                        const chosen = e.target.files[0];

                        if (chosen?.size > 10 * 1024 * 1024) {
                          setError('Maximum file size is 10 MB.');
                          setFile(null);
                          e.target.value = '';
                          return;
                        }

                        setError('');
                        setFile(chosen || null);
                      }}
                    />

                    <button
                      disabled={busy || (!file && !documentId)}
                      onClick={uploadDocument}
                    >
                      <Upload size={16} />
                      {busy ? 'Submitting...' : 'Submit document'}
                    </button>
                  </div>
                ) : (
                  <>
                    <div className="pra-chat">
                      {messages.map((item, i) => (
                        <div
                          key={i}
                          className={`pra-message ${item.role}`}
                        >
                          <small>
                            {item.role === 'patient'
                              ? 'You' : 'AI Assistant'}
                          </small>
                          <p>{item.text}</p>
                        </div>
                      ))}

                      {busy && <p>Processing...</p>}
                    </div>

                    {proposed && (
                      <div className="pra-confirm">
                        <h4>Confirm your response</h4>
                        <p>{proposed}</p>
                        <button
                          disabled={busy}
                          onClick={() => submitResponse(proposed)}
                        >
                          Confirm and send
                        </button>
                        <button
                          disabled={busy}
                          onClick={() => {
                            setMessage(proposed);
                            setProposed(null);
                          }}
                        >
                          Edit
                        </button>
                      </div>
                    )}

                    <textarea
                      value={message}
                      maxLength={2000}
                      disabled={busy}
                      placeholder="Reply in English, Tamil or Tanglish..."
                      onChange={e => setMessage(e.target.value)}
                    />

                    <div className="pra-actions">
                      <button
                        disabled={busy || !message.trim()}
                        onClick={sendMessage}
                      >
                        <Send size={16} /> Ask AI
                      </button>

                      <button
                        disabled={busy || !message.trim()}
                        onClick={() => submitResponse(message)}
                      >
                        Send directly
                      </button>
                    </div>
                  </>
                )}
              </>
            )}
          </div>
        </div>

        <footer className="pra-footer">
          AI supports communication. Clinical decisions remain
          with authorized healthcare professionals.
          Use fictional patient information only.
        </footer>
      </section>
    </div>
  );
}
