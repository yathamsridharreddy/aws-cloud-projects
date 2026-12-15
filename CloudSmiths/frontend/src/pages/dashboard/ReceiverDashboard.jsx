import { useCallback, useEffect, useState } from 'react';
import { Building2, Clock, Info, Inbox, Mail, MapPin, Phone, Send, Stethoscope } from 'lucide-react';
import { api } from '../../api/client.js';
import { useAuth } from '../../context/AuthContext.jsx';
import { useToast } from '../../context/ToastContext.jsx';
import { usePolling } from '../../lib/hooks.js';
import { formatDistance, formatMonth, timeAgo } from '../../lib/format.js';
import DashboardHero from '../../components/DashboardHero.jsx';
import ProfileCard from '../../components/ProfileCard.jsx';
import {
  BloodBadge, BloodGroupPicker, EmptyState, Spinner, StatCard, StatusPill, Tabs,
} from '../../components/ui.jsx';

const REQUEST_LABEL = { pending: 'Request sent', accepted: 'Accepted', rejected: 'Declined' };

export default function ReceiverDashboard() {
  const { user } = useAuth();
  const toast = useToast();
  const [tab, setTab] = useState('find');
  const [scope, setScope] = useState('compatible');
  const [bloodFilter, setBloodFilter] = useState(null);
  const [donorData, setDonorData] = useState(null);
  const [sent, setSent] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [sendingId, setSendingId] = useState(null);

  const loadDonors = useCallback(async () => {
    const params = new URLSearchParams({ scope });
    if (bloodFilter) params.set('blood_group', bloodFilter);
    setLoading(true);
    try {
      setDonorData(await api.get(`/receiver/donors?${params.toString()}`));
      setError('');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [scope, bloodFilter]);

  useEffect(() => { loadDonors(); }, [loadDonors]);

  const loadSent = useCallback(async () => {
    try {
      const data = await api.get('/receiver/requests');
      setSent(data.requests);
    } catch (err) {
      setError(err.message);
    }
  }, []);
  usePolling(loadSent);

  async function sendRequest(donor) {
    setSendingId(donor.id);
    try {
      await api.post('/receiver/requests', { donor_id: donor.id });
      toast.success(`Request sent to ${donor.name}.`);
      setDonorData((data) => data && {
        ...data,
        donors: data.donors.map((d) => (d.id === donor.id ? { ...d, request_status: 'pending' } : d)),
      });
      loadSent();
    } catch (err) {
      toast.error(err.message);
      loadDonors();
    } finally {
      setSendingId(null);
    }
  }

  const donors = donorData?.donors || [];
  const acceptedCount = (sent || []).filter((r) => r.status === 'accepted').length;
  const pendingCount = (sent || []).filter((r) => r.status === 'pending').length;
  const nearest = donors.length ? formatDistance(donors[0].distance_km) : '—';

  return (
    <main className="container dashboard">
      <DashboardHero
        icon={Stethoscope}
        eyebrow="Blood receiver"
        title={`Hello, ${user.name.split(' ')[0]}`}
        subtitle={`${user.hospital_name} · Contact: ${user.contact}`}
        aside={(
          <div className="hero-aside-card">
            <BloodBadge group={user.blood_group || '?'} size="lg" />
            <div>
              <strong>Blood group needed</strong>
              <span>{user.blood_group ? 'Matches use donor compatibility' : 'Set this in your profile'}</span>
            </div>
          </div>
        )}
      />

      <div className="stats-grid">
        <StatCard icon={Inbox} label="Donors shown" value={donors.length} tone="blue" />
        <StatCard icon={MapPin} label="Nearest donor" value={nearest} tone="teal" />
        <StatCard icon={Send} label="Requests pending" value={pendingCount} tone="amber" />
        <StatCard icon={Phone} label="Accepted" value={acceptedCount} tone="green" />
      </div>

      <Tabs
        value={tab}
        onChange={setTab}
        items={[['find', 'Find donors'], ['requests', 'My requests', sent?.length ?? 0], ['profile', 'My profile']]}
      />

      {error && <div className="alert alert-error" role="alert">{error}</div>}

      {tab === 'find' && (
        <section className="card">
          <div className="toolbar">
            <Tabs
              value={scope}
              onChange={setScope}
              items={[['compatible', user.blood_group ? `Compatible with ${user.blood_group}` : 'Compatible donors'],
                ['all', 'All donors']]}
            />
            <BloodGroupPicker value={bloodFilter} onChange={setBloodFilter} allowAll />
          </div>

          {!user.blood_group && (
            <p className="notice"><Info size={16} aria-hidden="true" /> Add the blood group you need in your profile to see only compatible donors.</p>
          )}

          {loading && donorData === null ? (
            <div className="page-loader inline"><Spinner size={28} /></div>
          ) : donors.length === 0 ? (
            <EmptyState icon={Inbox} title="No donors match these filters">
              Try “All donors” or a different blood group. New donors appear here as they register.
            </EmptyState>
          ) : (
            <div className="donor-grid">
              {donors.map((donor) => {
                const status = donor.request_status;
                return (
                  <article key={donor.id} className="donor-card">
                    <div className="donor-top">
                      <BloodBadge group={donor.blood_group} />
                      <span className="distance-chip"><MapPin size={14} aria-hidden="true" /> {formatDistance(donor.distance_km)}</span>
                    </div>
                    <h3>{donor.name}</h3>
                    <dl className="mini-facts">
                      <div><dt>Age</dt><dd>{donor.age}</dd></div>
                      <div><dt>Last donation</dt><dd>{formatMonth(donor.last_donation_month)}</dd></div>
                    </dl>
                    {status ? (
                      <div className="donor-status"><StatusPill status={status} /><span>{REQUEST_LABEL[status]}</span></div>
                    ) : null}
                    <button
                      type="button"
                      className="btn btn-primary btn-block"
                      disabled={Boolean(status) || sendingId === donor.id}
                      onClick={() => sendRequest(donor)}
                    >
                      {sendingId === donor.id ? <Spinner /> : <Send size={16} aria-hidden="true" />}
                      {status ? REQUEST_LABEL[status] : 'Send blood request'}
                    </button>
                  </article>
                );
              })}
            </div>
          )}
        </section>
      )}

      {tab === 'requests' && (
        <section className="card">
          <h2>My requests</h2>
          {sent === null ? (
            <div className="page-loader inline"><Spinner size={28} /></div>
          ) : sent.length === 0 ? (
            <EmptyState icon={Send} title="No requests sent yet">
              Head to “Find donors” and send a request to someone compatible.
            </EmptyState>
          ) : (
            <ul className="request-list">
              {sent.map((r) => (
                <li key={r.id} className="request-card">
                  <div className="request-main">
                    <BloodBadge group={r.donor_blood_group} size="sm" />
                    <div>
                      <h3>{r.donor_name}</h3>
                      <div className="request-meta">
                        <span><Clock size={14} aria-hidden="true" /> Sent {timeAgo(r.created_at)}</span>
                      </div>
                    </div>
                  </div>
                  <div className="request-side">
                    <StatusPill status={r.status} />
                    {r.status === 'accepted' && (
                      <div className="contact-box">
                        <a href={`tel:${r.donor_contact}`}><Phone size={15} aria-hidden="true" /> {r.donor_contact}</a>
                        <a href={`mailto:${r.donor_email}`}><Mail size={15} aria-hidden="true" /> {r.donor_email}</a>
                      </div>
                    )}
                    {r.status === 'pending' && <p className="muted small">Waiting for the donor to respond.</p>}
                    {r.status === 'rejected' && <p className="muted small">This donor is unable to help right now.</p>}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}

      {tab === 'profile' && (
        <div className="two-col">
          <ProfileCard />
          <section className="card tips-card">
            <h2>Tips for faster matches</h2>
            <ul className="check-list">
              <li><Building2 size={16} aria-hidden="true" /> Use your hospital’s exact name so donors recognise the request.</li>
              <li><MapPin size={16} aria-hidden="true" /> Place the pin at the hospital entrance for accurate distances.</li>
              <li><Clock size={16} aria-hidden="true" /> Keep your contact number reachable; donors call once they accept.</li>
            </ul>
          </section>
        </div>
      )}
    </main>
  );
}
