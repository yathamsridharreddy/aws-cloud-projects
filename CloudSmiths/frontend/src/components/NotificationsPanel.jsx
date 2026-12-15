import { useCallback, useState } from 'react';
import { BellRing, CheckCheck, Link as LinkIcon } from 'lucide-react';
import { Link } from 'react-router-dom';
import { api } from '../api/client.js';
import { useToast } from '../context/ToastContext.jsx';
import { usePolling } from '../lib/hooks.js';
import { timeAgo } from '../lib/format.js';
import { EmptyState, Spinner } from './ui.jsx';

/** In-app inbox. The same messages are also sent as SMS when SNS is enabled on the server. */
export default function NotificationsPanel({ onUnreadChange }) {
  const toast = useToast();
  const [items, setItems] = useState(null);
  const [unread, setUnread] = useState(0);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    try {
      const data = await api.get('/notifications');
      setItems(data.notifications);
      setUnread(data.unread);
      onUnreadChange?.(data.unread);
      setError('');
    } catch (err) {
      setError(err.message);
    }
  }, [onUnreadChange]);
  usePolling(load);

  async function markRead() {
    try {
      await api.post('/notifications/read');
      setUnread(0);
      onUnreadChange?.(0);
      load();
    } catch (err) {
      toast.error(err.message);
    }
  }

  return (
    <section className="card">
      <div className="card-head wrap">
        <div>
          <h2>Notifications</h2>
          <p className="muted small">Every alert is also texted to your phone when SMS alerts are turned on.</p>
        </div>
        {unread > 0 && (
          <button type="button" className="btn btn-ghost btn-sm" onClick={markRead}>
            <CheckCheck size={16} aria-hidden="true" /> Mark {unread} as read
          </button>
        )}
      </div>

      {error && <div className="alert alert-error" role="alert">{error}</div>}
      {items === null && !error ? (
        <div className="page-loader inline"><Spinner size={28} /></div>
      ) : !items || items.length === 0 ? (
        <EmptyState icon={BellRing} title="Nothing yet">
          Alerts about requests and responses will appear here.
        </EmptyState>
      ) : (
        <ul className="notice-list">
          {items.map((item) => (
            <li key={item.id} className={`notice-item ${item.read_at ? '' : 'is-unread'}`}>
              <span className="notice-dot" aria-hidden="true" />
              <div>
                <p>{item.message}</p>
                <span className="muted small">
                  {timeAgo(item.created_at)}
                  {item.link && (
                    <> · <Link to={item.link} className="inline-link"><LinkIcon size={12} aria-hidden="true" /> Open</Link></>
                  )}
                </span>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
