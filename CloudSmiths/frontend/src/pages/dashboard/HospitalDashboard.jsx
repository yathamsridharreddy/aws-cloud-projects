import { useEffect, useState } from 'react';
import { Building2, Droplets, MapPin, Phone, Search, Users, X } from 'lucide-react';
import { api } from '../../api/client.js';
import { useAuth } from '../../context/AuthContext.jsx';
import { BLOOD_GROUPS } from '../../lib/constants.js';
import { useDebounced } from '../../lib/hooks.js';
import { formatDistance, formatMonth } from '../../lib/format.js';
import DashboardHero from '../../components/DashboardHero.jsx';
import ProfileCard from '../../components/ProfileCard.jsx';
import { BloodBadge, EmptyState, Spinner, StatCard, Tabs } from '../../components/ui.jsx';

export default function HospitalDashboard() {
  const { user } = useAuth();
  const [tab, setTab] = useState('donors');
  const [group, setGroup] = useState(null);
  const [search, setSearch] = useState('');
  const debouncedSearch = useDebounced(search.trim(), 300);
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const params = new URLSearchParams();
    if (group) params.set('blood_group', group);
    if (debouncedSearch) params.set('q', debouncedSearch);
    const query = params.toString();
    let cancelled = false;
    setLoading(true);
    api.get(`/hospital/donors${query ? `?${query}` : ''}`)
      .then((result) => { if (!cancelled) { setData(result); setError(''); } })
      .catch((err) => { if (!cancelled) setError(err.message); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [group, debouncedSearch]);

  const totals = data?.totals || { all: 0 };
  const donors = data?.donors || [];
  const nearest = donors.length ? formatDistance(donors[0].distance_km) : '—';

  return (
    <main className="container dashboard">
      <DashboardHero
        icon={Building2}
        eyebrow="Hospital / blood bank"
        title={user.name}
        subtitle={`Hospital ID ${user.hospital_id} · ${user.contact}`}
        aside={(
          <div className="hero-aside-card">
            <Users size={28} aria-hidden="true" />
            <div>
              <strong>{totals.all}</strong>
              <span>donors registered</span>
            </div>
          </div>
        )}
      />

      <div className="stats-grid">
        <StatCard icon={Users} label="Donors in view" value={donors.length} tone="blue" />
        <StatCard icon={MapPin} label="Nearest donor" value={nearest} tone="teal" />
        <StatCard icon={Droplets} label="Filter" value={group || 'All groups'} tone="rose" />
      </div>

      <Tabs value={tab} onChange={setTab} items={[['donors', 'Donor directory'], ['profile', 'My profile']]} />

      {tab === 'donors' ? (
        <>
          <section className="card">
            <h2>Donor stock by blood group</h2>
            <p className="muted">Click a group to filter the directory. Counts cover every registered donor.</p>
            <div className="stock-grid">
              <button type="button" className={`stock-tile ${group === null ? 'is-selected' : ''}`} onClick={() => setGroup(null)}>
                <span className="stock-value">{totals.all}</span>
                <span className="stock-label">All donors</span>
              </button>
              {BLOOD_GROUPS.map((code) => (
                <button
                  key={code}
                  type="button"
                  className={`stock-tile ${group === code ? 'is-selected' : ''}`}
                  onClick={() => setGroup(group === code ? null : code)}
                  aria-pressed={group === code}
                >
                  <BloodBadge group={code} size="sm" />
                  <span className="stock-value">{totals[code] ?? 0}</span>
                  <span className="stock-label">donors</span>
                </button>
              ))}
            </div>
          </section>

          <section className="card">
            <div className="toolbar">
              <label className="search-box">
                <Search size={16} aria-hidden="true" />
                <input
                  type="search"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search donors by name"
                  aria-label="Search donors by name"
                />
                {search && (
                  <button type="button" className="icon-btn" aria-label="Clear search" onClick={() => setSearch('')}>
                    <X size={14} />
                  </button>
                )}
              </label>
              {group && (
                <button type="button" className="btn btn-ghost btn-sm" onClick={() => setGroup(null)}>
                  Clear {group} filter
                </button>
              )}
            </div>

            {error && <div className="alert alert-error" role="alert">{error}</div>}
            {loading && data === null ? (
              <div className="page-loader inline"><Spinner size={28} /></div>
            ) : donors.length === 0 ? (
              <EmptyState icon={Users} title="No donors found">
                Try another blood group or clear the search.
              </EmptyState>
            ) : (
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th scope="col">Donor</th>
                      <th scope="col">Blood group</th>
                      <th scope="col">Age</th>
                      <th scope="col">Distance</th>
                      <th scope="col">Last donation</th>
                      <th scope="col">Contact</th>
                    </tr>
                  </thead>
                  <tbody>
                    {donors.map((donor) => (
                      <tr key={donor.id} className={loading ? 'is-loading' : ''}>
                        <td data-label="Donor"><strong>{donor.name}</strong></td>
                        <td data-label="Blood group"><BloodBadge group={donor.blood_group} size="sm" /></td>
                        <td data-label="Age">{donor.age}</td>
                        <td data-label="Distance"><span className="distance-chip"><MapPin size={13} aria-hidden="true" /> {formatDistance(donor.distance_km)}</span></td>
                        <td data-label="Last donation">{formatMonth(donor.last_donation_month)}</td>
                        <td data-label="Contact"><a href={`tel:${donor.contact}`} className="inline-link"><Phone size={14} aria-hidden="true" /> {donor.contact}</a></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      ) : (
        <div className="two-col">
          <ProfileCard />
          <section className="card tips-card">
            <h2>About your listing</h2>
            <ul className="check-list">
              <li><Building2 size={16} aria-hidden="true" /> The hospital ID is fixed once registered and identifies your blood bank.</li>
              <li><MapPin size={16} aria-hidden="true" /> Donor distances are measured from the location you set here.</li>
            </ul>
          </section>
        </div>
      )}
    </main>
  );
}
