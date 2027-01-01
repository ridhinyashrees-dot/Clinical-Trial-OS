
import React, { useEffect, useState } from 'react';

import {
  Bell, X, Check, RefreshCw
} from 'lucide-react';

import './notifications.css';

export default function NotificationBell({
  token,
  api,
  onNotificationsChange
}) {

  const [open, setOpen] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const [unread, setUnread] = useState(0);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function refresh() {
    try {
      const result = await api('/notifications', {
        token
      });

      const items = result.notifications || [];
      setNotifications(items);
      onNotificationsChange?.(items);
      setUnread(result.unread_count || 0);
      setError('');

    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    if (!token) return;

    refresh();

    const interval = setInterval(refresh, 10000);

    return () => clearInterval(interval);
  }, [token]);

  async function markRead(notification) {
    if (notification.is_read || busy) return;

    setBusy(true);

    try {
      await api(
        `/notifications/${encodeURIComponent(
          notification.notification_id
        )}/read`,
        {
          token,
          method: 'PATCH'
        }
      );

      await refresh();

    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function formatDate(value) {
    if (!value) return '';

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) return '';

    return date.toLocaleString('en-IN', {
      dateStyle: 'medium',
      timeStyle: 'short'
    });
  }

  return (
    <div className="nt-wrapper">

      <button
        className="nt-bell"
        aria-label={`Notifications, ${unread} unread`}
        aria-expanded={open}
        onClick={() => {
          setOpen(old => !old);

          if (!open) refresh();
        }}
      >
        <Bell size={22} />

        {unread > 0 && (
          <span className="nt-count">
            {unread > 99 ? '99+' : unread}
          </span>
        )}

      </button>

      {open && (
        <section
          className="nt-panel"
          aria-label="Notifications"
        >

          <div className="nt-header">

            <div>
              <h3>Notifications</h3>
              <small>{unread} unread notifications</small>
            </div>

            <div className="nt-header-actions">

              <button
                onClick={refresh}
                aria-label="Refresh notifications"
              >
                <RefreshCw size={17} />
              </button>

              <button
                onClick={() => setOpen(false)}
                aria-label="Close notifications"
              >
                <X size={20} />
              </button>

            </div>

          </div>

          {error && (
            <div className="nt-error" role="alert">
              {error}
            </div>
          )}

          <div className="nt-list">

            {!notifications.length ? (
              <div className="nt-empty">
                <Bell size={32} />
                <h4>No notifications</h4>
                <p>You're all caught up.</p>
              </div>
            ) : (
              notifications.map(notification => (

                <article
                  key={notification.notification_id}
                  className={
                    `nt-item ${
                      notification.is_read ? '' : 'nt-unread'
                    }`
                  }
                >

                  <div className="nt-item-icon">
                    <Bell size={18} />
                  </div>

                  <div className="nt-item-content">

                    <h4>{notification.title}</h4>

                    <p>{notification.message}</p>

                    <small>
                      {formatDate(notification.created_at)}
                    </small>

                    {!notification.is_read && (
                      <button
                        className="nt-read"
                        disabled={busy}
                        onClick={() =>
                          markRead(notification)
                        }
                      >
                        <Check size={14} />
                        Mark as read
                      </button>
                    )}

                  </div>

                  {!notification.is_read && (
                    <span className="nt-dot" />
                  )}

                </article>

              ))
            )}

          </div>

        </section>
      )}

    </div>
  );
}
