import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Building2, CalendarDays, CheckCircle2, Clock, ExternalLink, Info, Inbox, Mail, MapPin, Phone, Send, Stethoscope, XCircle,
} from 'lucide-react';
import { api } from '../../api/client.js';
import { useAuth } from '../../context/AuthContext.jsx';
import { useToast } from '../../context/ToastContext.jsx';
import { usePolling } from '../../lib/hooks.js';
import {
  facilityLabel, formatDay, formatDistance, formatMonth, timeAgo, todayIso,
} from '../../lib/format.js';
import DashboardHero from '../../components/DashboardHero.jsx';
import NotificationsPanel from '../../components/NotificationsPanel.jsx';
import ProfileCard from '../../components/ProfileCard.jsx';
import {
  BloodBadge, BloodGroupPicker, EmptyState, Field, Spinner, StatCard, StatusPill, Tabs, UrgencyPill,
} from '../../components/ui.jsx';

/** Must match MATCH_RADIUS_KM in backend/validation.py. */
const MATCH_RADIUS_KM = 50;
const URGENCY_OPTIONS = [
  ['normal', 'Normal', 'Within a few days'],
  ['urgent', 'Urgent', 'Within 24 hours'],
  ['critical', 'Critical', 'Emergency, as soon as possible'],
];
const EMPTY_FORM = { blood_group: null, units: 1, urgency: 'normal', needed_by: '', notes: '' };

export default function ReceiverDashboard() {
  const { user } = useAuth();
  const toast = useToast();
  const [tab, setTab] = useState('new');
  const [sent, setSent] = useState(null);
  const [error, setError] = useState('');
  const [unread, setUnread] = useState(0);

  const loadRequests = useCallback(async () => {
    try {
      const data = await api.get('/receiver/requests');
      setSent(data.requests);
      setError('');
    } catch (err) {
      setError(err.message);
    }
  }, []);
  usePolling(loadRequests);

  const openCount = (sent || []).filter((r) => r.status === 'open').length;
  const acceptedCount = (sent || []).reduce((total, r) => total + r.accepted_count, 0);

  return (
    <main className="container dashboard">
      <DashboardHero
        icon={Stethoscope}
        eyebrow="Blood receiver"
        title={`Hello, ${user.name.split(' ')[0]}`}
        subtitle={`${user.hospital_name} · Contact: ${user.contact}`}
        aside={(
          <div className="hero-aside-card">
            <Building2 size={28} aria-hidden="true" />
            <div>
              <strong>{openCount} open request{openCount === 1 ? '' : 's'}</strong>
              <span>Donor contact details appear only after a donor accepts.</span>
            </div>
          </div>
        )}
      />

      <div className="stats-grid">
        <StatCard icon={Send} label="Open requests" value={openCount} tone="amber" />
        <StatCard icon={CheckCircle2} label="Donors accepted" value={acceptedCount} tone="green" />
        <StatCard icon={Inbox} label="All requests" value={sent?.length ?? 0} tone="blue" />
      </div>

      <Tabs
        value={tab}
        onChange={setTab}
        items={[
          ['new', 'New request'],
          ['requests', 'My requests', sent?.length ?? 0],
          ['hospitals', 'Nearby hospitals'],
          ['donors', 'Donor availability'],
          ['notifications', 'Notifications', unread],
          ['profile', 'My profile'],
        ]}
      />

      {error && <div className="alert alert-error" role="alert">{error}</div>}

      {tab === 'new' && <NewRequest onCreated={() => { loadRequests(); setTab('requests'); }} />}
      {tab === 'requests' && <RequestList requests={sent} onChanged={loadRequests} />}
      {tab === 'hospitals' && <NearbyHospitals />}
      {tab === 'donors' && <DonorAvailability defaultGroup={user.blood_group} />}
      {tab === 'notifications' && <NotificationsPanel onUnreadChange={setUnread} />}
      {tab === 'profile' && (
        <div className="two-col">
          <ProfileCard />
          <section className="card tips-card">
            <h2>Tips for faster matches</h2>
            <ul className="check-list">
              <li><Building2 size={16} aria-hidden="true" /> Name the hospital and ward in the notes so donors know where to go.</li>
              <li><MapPin size={16} aria-hidden="true" /> Place the pin at the hospital entrance; matching measures from it.</li>
              <li><Clock size={16} aria-hidden="true" /> Use “Critical” only for emergencies. It is sent to the donor as urgent.</li>
            </ul>
          </section>
        </div>
      )}
    </main>
  );
}

function NewRequest({ onCreated }) {
  const toast = useToast();
  const [form, setForm] = useState(EMPTY_FORM);
  const [errors, setErrors] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [pool, setPool] = useState(null);

  // Preview how many compatible donors are nearby before the request is sent.
  useEffect(() => {
    if (!form.blood_group) { setPool(null); return undefined; }
    let cancelled = false;
    api.get(`/receiver/donors?blood_group=${encodeURIComponent(form.blood_group)}`)
      .then((data) => { if (!cancelled) setPool(data.donors); })
      .catch(() => { if (!cancelled) setPool(null); });
    return () => { cancelled = true; };
  }, [form.blood_group]);

  const nearby = pool ? pool.filter((d) => d.distance_km <= MATCH_RADIUS_KM).length : null;

  function patch(changes) {
    setForm((current) => ({ ...current, ...changes }));
    setErrors((current) => {
      const next = { ...current };
      Object.keys(changes).forEach((key) => delete next[key]);
      return next;
    });
  }

  async function submit(event) {
    event.preventDefault();
    if (!form.blood_group) {
      setErrors({ blood_group: 'Choose the blood group needed.' });
      return;
    }
    setSubmitting(true);
    try {
      const data = await api.post('/receiver/requests', {
        blood_group: form.blood_group,
        units: Number(form.units),
        urgency: form.urgency,
        needed_by: form.needed_by || null,
        notes: form.notes.trim() || null,
      });
      if (data.matched > 0) toast.success(data.message);
      else toast.info(data.message);
      setForm(EMPTY_FORM);
      onCreated();
    } catch (err) {
      if (err.field) setErrors({ [err.field]: err.message });
      toast.error(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="card">
      <h2>Post a blood request</h2>
      <p className="muted">Compatible donors within {MATCH_RADIUS_KM} km who are available are notified, nearest first. You decide who to contact once they accept.</p>

      <form onSubmit={submit} className="stack" noValidate>
        <Field label="Blood group needed" error={errors.blood_group}>
          <BloodGroupPicker value={form.blood_group} onChange={(group) => patch({ blood_group: group })} />
        </Field>

        {form.blood_group && (
          <p className={`notice ${nearby ? '' : 'notice-warn'}`}>
            <Info size={16} aria-hidden="true" />
            {nearby === null
              ? 'Checking donors…'
              : nearby > 0
                ? `${nearby} available compatible donor${nearby === 1 ? '' : 's'} within ${MATCH_RADIUS_KM} km. Up to 25 will be notified.`
                : `No available compatible donors within ${MATCH_RADIUS_KM} km right now. The request will still be posted.`}
          </p>
        )}

        <div className="form-grid">
          <Field id="units" label="Units needed" error={errors.units} hint="1 to 10 units.">
            <input id="units" className="input" type="number" min={1} max={10} required
              value={form.units} onChange={(e) => patch({ units: e.target.value })} />
          </Field>
          <Field id="needed_by" label="Needed by" error={errors.needed_by}>
            <input id="needed_by" className="input" type="date" min={todayIso()}
              value={form.needed_by} onChange={(e) => patch({ needed_by: e.target.value })} />
          </Field>
        </div>

        <fieldset className="urgency-group">
          <legend>Urgency</legend>
          <div className="urgency-options" role="radiogroup" aria-label="Urgency">
            {URGENCY_OPTIONS.map(([value, label, hint]) => (
              <button key={value} type="button" role="radio" aria-checked={form.urgency === value}
                className={`urgency-option urgency-${value} ${form.urgency === value ? 'is-selected' : ''}`}
                onClick={() => patch({ urgency: value })}>
                <strong>{label}</strong>
                <span>{hint}</span>
              </button>
            ))}
          </div>
          {errors.urgency && <p className="field-error" role="alert">{errors.urgency}</p>}
        </fieldset>

        <Field id="notes" label="Notes (optional)" error={errors.notes} hint="Ward, patient reference, or anything donors should know.">
          <textarea id="notes" className="input textarea" rows={3} maxLength={500}
            value={form.notes} onChange={(e) => patch({ notes: e.target.value })} />
        </Field>

        <div className="form-actions">
          <button type="submit" className="btn btn-primary btn-lg" disabled={submitting}>
            {submitting ? <Spinner /> : <Send size={18} aria-hidden="true" />}
            {submitting ? 'Posting…' : 'Post request'}
          </button>
        </div>
      </form>
    </section>
  );
}

function RequestList({ requests, onChanged }) {
  const toast = useToast();
  const [busyId, setBusyId] = useState(null);

  async function close(request, status) {
    setBusyId(request.id);
    try {
      await api.patch(`/receiver/requests/${request.id}`, { status });
      toast.success(status === 'fulfilled' ? 'Marked as fulfilled.' : 'Request cancelled.');
      onChanged();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusyId(null);
    }
  }

  if (requests === null) return <section className="card"><div className="page-loader inline"><Spinner size={28} /></div></section>;

  return (
    <section className="card">
      <h2>My requests</h2>
      {requests.length === 0 ? (
        <EmptyState icon={Send} title="No requests yet">Post a request from “New request”.</EmptyState>
      ) : (
        <ul className="request-list">
          {requests.map((r) => (
            <li key={r.id} className="request-card request-card-wide">
              <div className="request-main">
                <BloodBadge group={r.blood_group} size="sm" />
                <div>
                  <h3>{r.units} unit{r.units > 1 ? 's' : ''} · {r.blood_group}</h3>
                  <div className="request-meta">
                    <span><Clock size={14} aria-hidden="true" /> Posted {timeAgo(r.created_at)}</span>
                    <span><CalendarDays size={14} aria-hidden="true" /> Needed by {formatDay(r.needed_by)}</span>
                  </div>
                  <div className="request-tags">
                    <UrgencyPill urgency={r.urgency} />
                    <StatusPill status={r.status === 'open' ? 'pending' : r.status === 'fulfilled' ? 'accepted' : 'rejected'} />
                    <span className="muted small">{r.status === 'open' ? 'Open' : r.status === 'fulfilled' ? 'Fulfilled' : 'Cancelled'}</span>
                  </div>
                  {r.notes && <p className="muted small">“{r.notes}”</p>}
                </div>
              </div>

              <div className="request-side">
                <p className="small"><strong>{r.accepted_count}</strong> accepted · {r.pending_count} waiting · {r.responses.length} notified</p>
                {r.status === 'open' && (
                  <div className="btn-row">
                    <button type="button" className="btn btn-success btn-sm" disabled={busyId === r.id}
                      onClick={() => close(r, 'fulfilled')}>
                      <CheckCircle2 size={15} aria-hidden="true" /> Mark fulfilled
                    </button>
                    <button type="button" className="btn btn-danger-ghost btn-sm" disabled={busyId === r.id}
                      onClick={() => close(r, 'cancelled')}>
                      <XCircle size={15} aria-hidden="true" /> Cancel
                    </button>
                  </div>
                )}
              </div>

              {r.responses.length > 0 && (
                <ul className="response-list">
                  {r.responses.map((resp) => (
                    <li key={resp.id} className="response-item">
                      <BloodBadge group={resp.donor_blood_group} size="sm" />
                      <div className="response-body">
                        <strong>{resp.donor_name}</strong>
                        <span className="muted small"> · {formatDistance(resp.distance_km)} away</span>
                        {resp.status === 'accepted' ? (
                          <div className="contact-box">
                            <a href={`tel:${resp.donor_contact}`}><Phone size={15} aria-hidden="true" /> {resp.donor_contact}</a>
                            <a href={`mailto:${resp.donor_email}`}><Mail size={15} aria-hidden="true" /> {resp.donor_email}</a>
                            <a href={resp.donor_location} target="_blank" rel="noreferrer">
                              <MapPin size={15} aria-hidden="true" /> Donor location <ExternalLink size={12} aria-hidden="true" />
                            </a>
                          </div>
                        ) : (
                          <span className="muted small"> · {resp.status === 'rejected' ? 'Declined' : 'Waiting for reply'}</span>
                        )}
                      </div>
                      <StatusPill status={resp.status} />
                    </li>
                  ))}
                </ul>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function NearbyHospitals() {
  const [items, setItems] = useState(null);
  const [error, setError] = useState('');
  const [filter, setFilter] = useState('all');

  useEffect(() => {
    api.get('/receiver/hospitals')
      .then((data) => setItems(data.hospitals))
      .catch((err) => setError(err.message));
  }, []);

  const visible = (items || []).filter((h) => filter === 'all' || h.facility_type === filter);

  return (
    <section className="card">
      <div className="card-head wrap">
        <div>
          <h2>Hospitals and blood banks near you</h2>
          <p className="muted small">Registered facilities, nearest first. Call them directly to check their stock.</p>
        </div>
        <Tabs value={filter} onChange={setFilter} items={[['all', 'All'], ['hospital', 'Hospitals'], ['blood_bank', 'Blood banks']]} />
      </div>
      {error && <div className="alert alert-error" role="alert">{error}</div>}
      {items === null && !error ? (
        <div className="page-loader inline"><Spinner size={28} /></div>
      ) : visible.length === 0 ? (
        <EmptyState icon={Building2} title="No facilities listed yet">New hospitals and blood banks appear here once they register.</EmptyState>
      ) : (
        <div className="facility-grid">
          {visible.map((h) => (
            <article key={h.id} className="facility-card">
              <div className="donor-top">
                <span className={`facility-type facility-${h.facility_type}`}>{facilityLabel(h.facility_type)}</span>
                <span className="distance-chip"><MapPin size={14} aria-hidden="true" /> {formatDistance(h.distance_km)}</span>
              </div>
              <h3>{h.name}</h3>
              <p className="muted small">{h.address}</p>
              <div className="btn-row">
                <a className="btn btn-outline btn-sm" href={`tel:${h.contact}`}><Phone size={14} aria-hidden="true" /> Call</a>
                <a className="btn btn-ghost btn-sm" target="_blank" rel="noreferrer"
                  href={`https://www.openstreetmap.org/?mlat=${h.latitude}&mlon=${h.longitude}#map=16/${h.latitude}/${h.longitude}`}>
                  <ExternalLink size={14} aria-hidden="true" /> Map
                </a>
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}

function DonorAvailability({ defaultGroup }) {
  const [group, setGroup] = useState(null);
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let cancelled = false;
    const query = group ? `?blood_group=${encodeURIComponent(group)}` : '';
    setData(null);
    api.get(`/receiver/donors${query}`)
      .then((result) => { if (!cancelled) { setData(result); setError(''); } })
      .catch((err) => { if (!cancelled) setError(err.message); });
    return () => { cancelled = true; };
  }, [group]);

  const donors = data?.donors || [];
  const compatible = useMemo(() => (data?.compatible_groups || []).join(', '), [data]);

  return (
    <section className="card">
      <div className="card-head wrap">
        <div>
          <h2>Available donors</h2>
          <p className="muted small">
            Donors who have said they are available. Phone numbers stay private until a donor accepts your request.
          </p>
        </div>
      </div>
      <div className="toolbar">
        <BloodGroupPicker value={group} onChange={setGroup} allowAll />
        {!group && defaultGroup && (
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setGroup(defaultGroup)}>
            Show donors who can give {defaultGroup}
          </button>
        )}
      </div>
      {group && compatible && (
        <p className="notice"><Info size={16} aria-hidden="true" /> Showing donors who can safely give {group}: {compatible}.</p>
      )}
      {error && <div className="alert alert-error" role="alert">{error}</div>}
      {data === null && !error ? (
        <div className="page-loader inline"><Spinner size={28} /></div>
      ) : donors.length === 0 ? (
        <EmptyState icon={Inbox} title="No donors available">Try another blood group, or check back later.</EmptyState>
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th scope="col">Donor</th>
                <th scope="col">Blood group</th>
                <th scope="col">Distance</th>
                <th scope="col">Last donation</th>
              </tr>
            </thead>
            <tbody>
              {donors.map((donor) => (
                <tr key={donor.id}>
                  <td data-label="Donor"><strong>{donor.name}</strong>, {donor.age}</td>
                  <td data-label="Blood group"><BloodBadge group={donor.blood_group} size="sm" /></td>
                  <td data-label="Distance"><span className="distance-chip"><MapPin size={13} aria-hidden="true" /> {formatDistance(donor.distance_km)}</span></td>
                  <td data-label="Last donation">{formatMonth(donor.last_donation_month)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
