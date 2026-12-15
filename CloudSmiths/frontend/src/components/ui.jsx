import { useState } from 'react';
import { Eye, EyeOff } from 'lucide-react';
import { BLOOD_GROUPS } from '../lib/constants.js';
import { statusLabel } from '../lib/format.js';

export function Spinner({ size = 18 }) {
  return <span className="spinner" style={{ width: size, height: size }} aria-hidden="true" />;
}

export function Field({ id, label, error, hint, children, className = '' }) {
  return (
    <div className={`field ${error ? 'has-error' : ''} ${className}`.trim()}>
      <label htmlFor={id}>{label}</label>
      {children}
      {error ? (
        <p className="field-error" role="alert">{error}</p>
      ) : hint ? (
        <p className="field-hint">{hint}</p>
      ) : null}
    </div>
  );
}

export function PasswordInput({ id, value, onChange, autoComplete = 'current-password', placeholder, required, minLength }) {
  const [visible, setVisible] = useState(false);
  return (
    <div className="input-with-action">
      <input
        id={id}
        name={id}
        type={visible ? 'text' : 'password'}
        className="input"
        value={value}
        onChange={onChange}
        autoComplete={autoComplete}
        placeholder={placeholder}
        required={required}
        minLength={minLength}
      />
      <button
        type="button"
        className="input-action"
        onClick={() => setVisible((v) => !v)}
        aria-label={visible ? 'Hide password' : 'Show password'}
      >
        {visible ? <EyeOff size={18} /> : <Eye size={18} />}
      </button>
    </div>
  );
}

export function BloodGroupPicker({ value, onChange, name = 'blood_group', groups = BLOOD_GROUPS, allowAll = false }) {
  const options = allowAll ? ['All', ...groups] : groups;
  return (
    <div className="blood-picker" role="radiogroup" aria-label="Blood group">
      {options.map((group) => {
        const selected = allowAll && group === 'All' ? (value ?? null) === null : value === group;
        return (
          <button
            key={group}
            type="button"
            role="radio"
            name={name}
            aria-checked={selected}
            className={`blood-chip ${selected ? 'is-selected' : ''}`}
            onClick={() => onChange(allowAll && group === 'All' ? null : group)}
          >
            {group}
          </button>
        );
      })}
    </div>
  );
}

export function BloodBadge({ group, size = 'md' }) {
  return <span className={`blood-badge blood-badge-${size}`} aria-label={`Blood group ${group}`}>{group}</span>;
}

export function StatusPill({ status }) {
  return <span className={`status-pill status-${status}`}>{statusLabel(status)}</span>;
}

export function StatCard({ icon: Icon, label, value, tone = 'brand' }) {
  return (
    <div className={`stat-card tone-${tone}`}>
      <div className="stat-icon">{Icon && <Icon size={20} aria-hidden="true" />}</div>
      <div>
        <div className="stat-value">{value}</div>
        <div className="stat-label">{label}</div>
      </div>
    </div>
  );
}

export function EmptyState({ icon: Icon, title, children }) {
  return (
    <div className="empty-state">
      {Icon && <Icon size={36} aria-hidden="true" />}
      <h3>{title}</h3>
      {children && <p>{children}</p>}
    </div>
  );
}

export function Tabs({ items, value, onChange }) {
  return (
    <div className="tabs" role="tablist">
      {items.map(([key, label, count]) => (
        <button
          key={key}
          type="button"
          role="tab"
          aria-selected={value === key}
          className={`tab ${value === key ? 'is-active' : ''}`}
          onClick={() => onChange(key)}
        >
          {label}
          {count !== undefined && <span className="tab-count">{count}</span>}
        </button>
      ))}
    </div>
  );
}

export function UrgencyPill({ urgency }) {
  const labels = { normal: 'Normal', urgent: 'Urgent', critical: 'Critical' };
  return <span className={`urgency-pill urgency-${urgency}`}>{labels[urgency] || urgency}</span>;
}

export function Switch({ checked, onChange, label, disabled = false }) {
  return (
    <label className={`switch ${disabled ? 'is-disabled' : ''}`}>
      <input type="checkbox" role="switch" checked={checked} disabled={disabled}
        onChange={(e) => onChange(e.target.checked)} />
      <span className="switch-track" aria-hidden="true"><span className="switch-thumb" /></span>
      <span className="switch-label">{label}</span>
    </label>
  );
}
