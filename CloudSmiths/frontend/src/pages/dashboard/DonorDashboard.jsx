import { useCallback, useMemo, useState } from 'react';
import {
  Building2, CalendarCheck, CheckCircle2, Clock, HeartPulse, Hourglass, Inbox, Mail, MapPin, Phone, XCircle,
} from 'lucide-react';
import { api } from '../../api/client.js';
import { useAuth } from '../../context/AuthContext.jsx';
import { useToast } from '../../context/ToastContext.jsx';
import { usePolling } from '../../lib/hooks.js';
import { donationEligibility, formatDay, formatDistance, formatMonth, timeAgo } from '../../lib/format.js';
import DashboardHero from '../../components/DashboardHero.jsx';
import NotificationsPanel from '../../components/NotificationsPanel.jsx';
import ProfileCard from '../../components/ProfileCard.jsx';
import {
  BloodBadge, EmptyState, Spinner, StatCard, StatusPill, Switch, Tabs, UrgencyPill,
} from '../../components/ui.jsx';

export default function DonorDashboard() {
  const { user, setUser } = useAuth();
  const toast = useToast();
  const [requests, setRequests] = useState(null);
  const [error, setError] = useState('');
  const [filter, setFilter] = useState('all');
  const [tab, setTab] = useState('requests');
  const [busyId, setBusyId] = useState(null);
  const [availabilityBusy, setAvailabilityBusy] = useState(false);
  const [unread, setUnread] = useState(0);

  const load = useCallback(async () => {
    try {
      const data = await api.get('/donor/requests');
      setRequests(data.requests);
      setError('');
    } catch (err) {
      setError(err.message);
    }
  }, []);
  usePolling(load);

  const counts = useMemo(() => {
    const result = { all: 0, pending: 0, accepted: 0, rejected: 0 };
    (requests || []).forEach((r) => { result.all += 1; result[r.status] = (result[r.status] || 0) + 1; });
    return result;
  }, [requests]);

  const visible = (requests || []).filter((r) => filter === 'all' || r.status === filter);
  const eligibility = donationEligibility(user.last_donation_month);

  async function toggleAvailability(next) {
    setAvailabilityBusy(true);
    try {
      const data = await api.patch('/donor/availability', { is_available: next });
      setUser(data.user);
      toast.success(next ? 'You are visible for new requests.' : 'Paused. You will not receive new requests.');
    } catch (err) {
      toast.error(err.message);
    } finally {
      setAvailabilityBusy(false);
    }
  }

  async function respond(item, status) {
    setBusyId(item.id);
    try {
      await api.patch(`/donor/requests/${item.id}`, { status });
      toast.success(status === 'accepted'
        ? `Accepted. ${item.receiver_name} can now see your phone number.`
        : 'Request declined.');
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusyId(null);
      load();
    }
  }

  return (
    <main className="container dashboard">
      <DashboardHero
        icon={HeartPulse}
        eyebrow="Blood donor"
        title={`Hello, ${user.name.split(' ')[0]}`}
        subtitle="Thank you for being ready to help. New requests for your blood group show up here and by SMS."
        aside={(
          <div className="hero-aside-card">
            <BloodBadge group={user.blood_group} size="lg" />
            <div>
              <strong className={eligibility.ready ? 'text-ok' : 'text-warn'}>{eligibility.text}</strong>
              <span>Last donation: {formatMonth(user.last_donation_month)}</span>
              <Switch
                checked={Boolean(user.is_available)}
                disabled={availabilityBusy}
                onChange={toggleAvailability}
                label={user.is_available ? 'Available for requests' : 'Paused'}
              />
            </div>
          </div>
        )}
      />

      <div className="stats-grid">
        <StatCard icon={Hourglass} label="Awaiting your reply" value={counts.pending} tone="amber" />
        <StatCard icon={CheckCircle2} label="Accepted" value={counts.accepted} tone="green" />
        <StatCard icon={Inbox} label="Total requests" value={counts.all} tone="brand" />
      </div>

      <Tabs
        value={tab}
        onChange={setTab}
        items={[['requests', 'Incoming requests'], ['notifications', 'Notifications', unread], ['profile', 'My profile']]}
      />

      {tab === 'requests' && (
        <section className="card">
          <div className="card-head wrap">
            <Tabs
              value={filter}
              onChange={setFilter}
              items={[['all', 'All', counts.all], ['pending', 'Pending', counts.pending],
                ['accepted', 'Accepted', counts.accepted], ['rejected', 'Declined', counts.rejected]]}
            />
          </div>

          {error && <div className="alert alert-error" role="alert">{error}</div>}
          {requests === null && !error ? (
            <div className="page-loader inline"><Spinner size={28} /></div>
          ) : visible.length === 0 ? (
            <EmptyState icon={Inbox} title={filter === 'all' ? 'No requests yet' : 'Nothing here'}>
              When someone nearby needs your blood group, their request will appear here.
            </EmptyState>
          ) : (
            <ul className="request-list">
              {visible.map((r) => {
                const closed = r.request.status !== 'open';
                return (
                  <li key={r.id} className="request-card">
                    <div className="request-main">
                      <BloodBadge group={r.request.blood_group} size="sm" />
                      <div>
                        <h3>{r.receiver_name}</h3>
                        <p className="muted"><Building2 size={14} aria-hidden="true" /> {r.hospital_name}</p>
                        <div className="request-meta">
                          <span><MapPin size={14} aria-hidden="true" /> {formatDistance(r.distance_km)} away</span>
                          <span><Clock size={14} aria-hidden="true" /> {timeAgo(r.request.created_at)}</span>
                          <span>{r.request.units} unit{r.request.units > 1 ? 's' : ''}</span>
                          <span>Needed by {formatDay(r.request.needed_by)}</span>
                        </div>
                        <div className="request-tags">
                          <UrgencyPill urgency={r.request.urgency} />
                          {closed && <span className="muted small">Request {r.request.status}</span>}
                        </div>
                        {r.request.notes && <p className="muted small">“{r.request.notes}”</p>}
                      </div>
                    </div>
                    <div className="request-side">
                      <StatusPill status={r.status} />
                      {r.status === 'pending' && !closed && (
                        <div className="btn-row">
                          <button type="button" className="btn btn-success btn-sm" disabled={busyId === r.id}
                            onClick={() => respond(r, 'accepted')}>
                            {busyId === r.id ? <Spinner size={14} /> : <CheckCircle2 size={15} aria-hidden="true" />} Accept
                          </button>
                          <button type="button" className="btn btn-danger-ghost btn-sm" disabled={busyId === r.id}
                            onClick={() => respond(r, 'rejected')}>
                            <XCircle size={15} aria-hidden="true" /> Decline
                          </button>
                        </div>
                      )}
                      {r.status === 'accepted' && r.receiver_contact && (
                        <div className="contact-box">
                          <a href={`tel:${r.receiver_contact}`}><Phone size={15} aria-hidden="true" /> {r.receiver_contact}</a>
                          {r.receiver_email && (
                            <a href={`mailto:${r.receiver_email}`}><Mail size={15} aria-hidden="true" /> {r.receiver_email}</a>
                          )}
                        </div>
                      )}
                      {r.status === 'pending' && closed && <p className="muted small">This request is no longer open.</p>}
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      )}

      {tab === 'notifications' && <NotificationsPanel onUnreadChange={setUnread} />}

      {tab === 'profile' && (
        <div className="two-col">
          <ProfileCard />
          <section className="card tips-card">
            <h2>Before you donate</h2>
            <ul className="check-list">
              <li><CalendarCheck size={16} aria-hidden="true" /> Keep your last donation month up to date so you only get requests you can act on.</li>
              <li><Phone size={16} aria-hidden="true" /> Your phone number is shared only when you accept a request.</li>
              <li><MapPin size={16} aria-hidden="true" /> Update your location if you move; matching uses it.</li>
              <li><Inbox size={16} aria-hidden="true" /> Pause availability from the top of this page if you cannot take requests for a while.</li>
            </ul>
          </section>
        </div>
      )}
    </main>
  );
}
