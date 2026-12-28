
import React, {
  useState, useEffect, useRef, useCallback
} from 'react';

import {
  MessageCircle, Send, Search, RefreshCw,
  User, ShieldCheck, Bot
} from 'lucide-react';

import './medical-records.css';
import './patient-communication.css';

export default function PatientCommunication({
  token,
  api,
  isPatient,
  onAdminRequests,
  onPatientRequests
}) {
  const [conversations, setConversations] = useState([]);
  const [selected, setSelected] = useState('');
  const [messages, setMessages] = useState([]);
  const [search, setSearch] = useState('');
  const [draft, setDraft] = useState('');
  const [canSend, setCanSend] = useState(false);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [messageError, setMessageError] = useState('');
  const bottom = useRef(null);
  const listVersion = useRef(0);
  const messageVersion = useRef(0);
  const activeSelection = useRef('');

  const loadConversations = useCallback(async () => {
    const version = ++listVersion.current;

    try {
      const result = await api(
        '/care/conversations', { token }
      );

      if (version !== listVersion.current) return;

      setConversations(result);
      setError('');
    } catch (err) {
      if (version === listVersion.current) {
        setError(err.message);
      }
    } finally {
      if (version === listVersion.current) {
        setLoading(false);
      }
    }
  }, [token, api]);

  const loadMessages = useCallback(async () => {
    if (!selected) return;

    const version = ++messageVersion.current;

    try {
      const result = await api(
        `/care/conversations/${encodeURIComponent(selected)}/messages`,
        { token }
      );

      if (
        version !== messageVersion.current ||
        activeSelection.current !== selected
      ) return;

      setMessages(result.messages || []);
      setCanSend(Boolean(result.can_send));
      setMessageError('');
    } catch (err) {
      if (version === messageVersion.current) {
        setMessageError(err.message);
        setCanSend(false);
      }
    }
  }, [selected, token, api]);

  useEffect(() => {
    loadConversations();

    const timer = setInterval(
      loadConversations, 15000
    );

    return () => {
      clearInterval(timer);
      listVersion.current++;
    };
  }, [loadConversations]);

  useEffect(() => {
    loadMessages();

    const timer = setInterval(
      loadMessages, 15000
    );

    return () => {
      clearInterval(timer);
      messageVersion.current++;
    };
  }, [loadMessages]);

  const lastMessageId =
    messages[messages.length - 1]?.message_id;

  useEffect(() => {
    bottom.current?.scrollIntoView({
      behavior: 'smooth',
      block: 'nearest'
    });
  }, [lastMessageId, selected]);

  function selectConversation(id) {
    if (busy || id === selected) return;

    activeSelection.current = id;
    messageVersion.current++;

    setSelected(id);
    setMessages([]);
    setDraft('');
    setCanSend(false);
    setMessageError('');
  }

  async function sendMessage(event) {
    event.preventDefault();

    if (!selected || !draft.trim() ||
        !canSend || busy) return;

    setBusy(true);
    setMessageError('');

    try {
      await api(
        `/care/conversations/${encodeURIComponent(selected)}/messages`,
        {
          token,
          method: 'POST',
          body: JSON.stringify({
            message: draft.trim()
          })
        }
      );

      setDraft('');

      await Promise.all([
        loadMessages(),
        loadConversations()
      ]);

    } catch (err) {
      setMessageError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const current = conversations.find(
    c => c.application_id === selected
  );

  const filtered = conversations.filter(c =>
    [
      c.full_name,
      c.patient_id,
      c.trial_id,
      c.trial_title,
      c.application_id
    ].filter(Boolean).join(' ')
      .toLowerCase()
      .includes(search.toLowerCase().trim())
  );

  return (
    <div className="mr-container">

      <div className="mr-banner">
        <div>
          <h2>
            {isPatient
              ? 'Care team messages'
              : 'Patient communication'}
          </h2>
          <p>
            Trial-specific communication with
            your clinical care team.
          </p>
        </div>
      </div>

      <div className="mr-notice">
        <ShieldCheck size={18}/>
        Direct human messaging. Private AI
        assistant conversations are separate.
        Use fictional patient information only.
        Not an emergency communication service.
      </div>

      {error && (
        <div className="mr-error">{error}</div>
      )}

      <div className="pc-layout">

        <aside className="pc-sidebar">

          <div className="pc-sidebar-header">
            <h3>Conversations</h3>
            <button
              className="pc-icon-button"
              onClick={loadConversations}
              aria-label="Refresh conversations"
            >
              <RefreshCw size={18}/>
            </button>
          </div>

          <div className="pc-search">
            <Search size={17}/>
            <input
              value={search}
              onChange={e => setSearch(e.target.value)}
              placeholder="Search patient or trial"
              aria-label="Search conversations"
            />
          </div>

          {loading && <p>Loading...</p>}

          {!loading && filtered.length === 0 && (
            <div className="pc-empty">
              <MessageCircle size={32}/>
              <p>No matching conversations.</p>
              <small>
                Conversations are linked to
                trial applications.
              </small>
            </div>
          )}

          {filtered.map(c => (
            <button
              key={c.application_id}
              disabled={busy}
              className={
                'pc-conversation ' +
                (selected === c.application_id
                  ? 'pc-selected' : '')
              }
              onClick={() =>
                selectConversation(c.application_id)
              }
            >
              <div className="pc-avatar">
                <User size={20}/>
              </div>

              <div className="pc-conversation-info">
                <strong>
                  {isPatient
                    ? c.trial_title
                    : c.full_name || c.patient_id}
                </strong>

                <small>{c.trial_id}</small>

                <p>
                  {c.last_message?.text ||
                    'No messages yet'}
                </p>
              </div>
            </button>
          ))}

        </aside>

        <section className="pc-chat">

          {!current ? (
            <div className="pc-empty pc-chat-empty">
              <MessageCircle size={52}/>
              <h3>Select a conversation</h3>
              <p>
                Choose a trial application
                to view or send messages.
              </p>
            </div>
          ) : (
            <>
              <header className="pc-chat-header">

                <div className="pc-avatar">
                  <User size={22}/>
                </div>

                <div className="pc-chat-title">
                  <h3>
                    {isPatient
                      ? 'Clinical care team'
                      : current.full_name ||
                        current.patient_id}
                  </h3>

                  <small>
                    {current.trial_id}
                    {' · '}
                    {current.application_id}
                  </small>

                  {current.synthetic_trial && (
                    <small>Synthetic trial</small>
                  )}
                </div>

                <button
                  className="pc-icon-button"
                  onClick={loadMessages}
                  aria-label="Refresh messages"
                >
                  <RefreshCw size={18}/>
                </button>

              </header>

              <div className="pc-assistant-bar">

                {isPatient ? (
                  <button
                    onClick={() =>
                      onPatientRequests?.()
                    }
                  >
                    <Bot size={17}/>
                    Care requests
                  </button>
                ) : (
                  <button
                    disabled={!current.can_send}
                    onClick={() =>
                      onAdminRequests?.({
                        ...current,
                        status: current.application_status
                      })
                    }
                  >
                    <Bot size={17}/>
                    AI request assistant
                  </button>
                )}

              </div>

              <div className="pc-messages">

                {messages.length === 0 && (
                  <div className="pc-empty">
                    <p>No messages yet.</p>
                    <small>
                      Start a trial-related conversation.
                    </small>
                  </div>
                )}

                {messages.map(message => {
                  const mine =
                    message.sender_role ===
                    (isPatient ? 'patient' : 'admin');

                  return (
                    <div
                      key={message.message_id}
                      className={
                        'pc-message-row ' +
                        (mine ? 'pc-mine' : '')
                      }
                    >
                      <div className="pc-bubble">
                        <small>
                          {message.sender_role === 'admin'
                            ? 'Clinical coordinator'
                            : 'Patient'}
                        </small>

                        <p>{message.text}</p>

                        <time>
                          {new Date(
                            message.created_at
                          ).toLocaleString('en-IN')}
                        </time>
                      </div>
                    </div>
                  );
                })}

                <div ref={bottom}/>

              </div>

              {messageError && (
                <div className="mr-error">
                  {messageError}
                </div>
              )}

              {!canSend && (
                <div className="pc-readonly">
                  Messaging is unavailable or read-only.
                </div>
              )}

              <form
                className="pc-compose"
                onSubmit={sendMessage}
              >
                <textarea
                  rows={2}
                  maxLength={2000}
                  value={draft}
                  disabled={!canSend || busy}
                  onChange={e => setDraft(e.target.value)}
                  placeholder="Type your message..."
                  aria-label="Message"
                />

                <button
                  type="submit"
                  disabled={
                    !canSend || busy || !draft.trim()
                  }
                >
                  <Send size={19}/>
                  {busy ? 'Sending...' : 'Send'}
                </button>
              </form>
            </>
          )}

        </section>

      </div>

      <small className="pc-caption">
        Messages refresh every 15 seconds.
        Showing up to the latest 100 messages.
      </small>

    </div>
  );
}
