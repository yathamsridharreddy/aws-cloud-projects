import { useState } from 'react';
import { Pencil, Save, X } from 'lucide-react';
import { api } from '../api/client.js';
import { useAuth } from '../context/AuthContext.jsx';
import { useToast } from '../context/ToastContext.jsx';
import { facilityLabel, formatMonth } from '../lib/format.js';
import RoleFields, { ROLE_KEYS } from './forms/RoleFields.jsx';
import { Spinner } from './ui.jsx';

function toFormValues(user) {
  const base = {
    name: user.name,
    contact: user.contact,
    latitude: user.latitude,
    longitude: user.longitude,
  };
  if (user.role === 'donor') {
    return { ...base, age: user.age, blood_group: user.blood_group, last_donation_month: user.last_donation_month || '' };
  }
  if (user.role === 'receiver') {
    return { ...base, hospital_name: user.hospital_name, blood_group: user.blood_group || '' };
  }
  if (user.role === 'hospital') {
    return { ...base, address: user.address || '', facility_type: user.facility_type || 'hospital' };
  }
  return base;
}

function summaryRows(user) {
  const rows = [['Email', user.email], ['Contact', user.contact]];
  if (user.role === 'donor') {
    rows.push(['Age', `${user.age} years`], ['Blood group', user.blood_group],
      ['Last donation', formatMonth(user.last_donation_month)]);
  }
  if (user.role === 'receiver') {
    rows.push(['Hospital / clinic', user.hospital_name], ['Blood group needed', user.blood_group || 'Not set']);
  }
  if (user.role === 'hospital') {
    rows.push(['Hospital ID', user.hospital_id], ['Type', facilityLabel(user.facility_type)], ['Address', user.address]);
  }
  rows.push(['Location', `${Number(user.latitude).toFixed(4)}, ${Number(user.longitude).toFixed(4)}`]);
  return rows;
}

export default function ProfileCard() {
  const { user, setUser } = useAuth();
  const toast = useToast();
  const [editing, setEditing] = useState(false);
  const [values, setValues] = useState(() => toFormValues(user));
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);

  function startEditing() {
    setValues(toFormValues(user));
    setErrors({});
    setEditing(true);
  }

  function patch(changes) {
    setValues((current) => ({ ...current, ...changes }));
    setErrors((current) => {
      const next = { ...current };
      Object.keys(changes).forEach((key) => { delete next[key]; });
      return next;
    });
  }

  async function save(event) {
    event.preventDefault();
    const payload = Object.fromEntries(ROLE_KEYS[user.role].map((key) => [key, values[key]]));
    setSaving(true);
    try {
      const data = await api.put(`/${user.role}/profile`, payload);
      setUser(data.user);
      toast.success('Profile saved.');
      setEditing(false);
    } catch (err) {
      if (err.field) setErrors({ [err.field]: err.message });
      toast.error(err.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="card profile-card">
      <div className="card-head">
        <div>
          <h2>{editing ? 'Edit your details' : 'Your profile'}</h2>
          <p className="muted">
            {editing ? 'Changes are visible to matches straight away.' : 'Keep your details current so matches are accurate.'}
          </p>
        </div>
        {!editing && (
          <button type="button" className="btn btn-outline btn-sm" onClick={startEditing}>
            <Pencil size={15} aria-hidden="true" /> Edit
          </button>
        )}
      </div>

      {editing ? (
        <form onSubmit={save} className="stack" noValidate>
          <RoleFields role={user.role} values={values} onChange={patch} errors={errors} />
          {user.role === 'hospital' && (
            <p className="field-hint">Hospital ID: <strong>{user.hospital_id}</strong> (cannot be changed)</p>
          )}
          <div className="form-actions">
            <button type="button" className="btn btn-ghost" onClick={() => setEditing(false)} disabled={saving}>
              <X size={16} aria-hidden="true" /> Cancel
            </button>
            <button type="submit" className="btn btn-primary" disabled={saving}>
              {saving ? <Spinner /> : <Save size={16} aria-hidden="true" />} Save changes
            </button>
          </div>
        </form>
      ) : (
        <dl className="summary-list">
          {summaryRows(user).map(([label, value]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  );
}
