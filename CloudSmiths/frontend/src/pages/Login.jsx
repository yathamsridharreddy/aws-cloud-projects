import { useState } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { Building2, Droplet, HandHeart, LogIn, Stethoscope, Mail } from 'lucide-react';
import { useAuth } from '../context/AuthContext.jsx';
import { useToast } from '../context/ToastContext.jsx';
import { ROLES, ROLE_ORDER } from '../lib/constants.js';
import { Field, PasswordInput, Spinner } from '../components/ui.jsx';

const ROLE_ICONS = { donor: HandHeart, receiver: Stethoscope, hospital: Building2 };

export default function Login() {
  const { user, login } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const [role, setRole] = useState(location.state?.role || 'donor');
  const [email, setEmail] = useState(location.state?.email || '');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  if (user) return <Navigate to={ROLES[user.role].dashboard} replace />;

  async function handleSubmit(event) {
    event.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const loggedIn = await login(role, email.trim(), password);
      toast.success(`Welcome back, ${loggedIn.name}!`);
      navigate(location.state?.from && location.state.from.startsWith('/dashboard')
        ? location.state.from
        : ROLES[loggedIn.role].dashboard, { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="auth-page">
      <aside className="auth-aside">
        <Link to="/" className="brand brand-light">
          <span className="brand-mark"><Droplet size={18} aria-hidden="true" /></span>
          LifeSaver
        </Link>
        <h2>Welcome back.</h2>
        <p>Log in to see your matches, requests and donor directory.</p>
        <ul className="aside-points">
          <li>Compatible donors, sorted by distance</li>
          <li>Accept or track requests in real time</li>
          <li>Your contact details stay private until you connect</li>
        </ul>
      </aside>

      <section className="auth-card card">
        <h1>Log in</h1>
        <p className="muted">Choose your account type and sign in.</p>

        <div className="segmented" role="radiogroup" aria-label="Account type">
          {ROLE_ORDER.map((key) => {
            const Icon = ROLE_ICONS[key];
            const selected = role === key;
            return (
              <button
                key={key}
                type="button"
                role="radio"
                aria-checked={selected}
                className={`segment ${selected ? 'is-selected' : ''}`}
                onClick={() => setRole(key)}
              >
                <Icon size={16} aria-hidden="true" /> {ROLES[key].label}
              </button>
            );
          })}
        </div>

        <form onSubmit={handleSubmit} className="stack">
          {error && <div className="alert alert-error" role="alert">{error}</div>}
          <Field id="email" label="Email">
            <div className="input-with-icon">
              <Mail size={18} aria-hidden="true" />
              <input
                id="email"
                type="email"
                className="input"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>
          </Field>
          <Field id="password" label="Password">
            <PasswordInput
              id="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </Field>
          <button type="submit" className="btn btn-primary btn-block btn-lg" disabled={submitting}>
            {submitting ? <Spinner /> : <LogIn size={18} aria-hidden="true" />}
            {submitting ? 'Logging in…' : 'Log in'}
          </button>
        </form>

        <p className="auth-switch">
          New here? <Link to={`/signup/${role}`}>Create a {ROLES[role].label.toLowerCase()} account</Link>
        </p>
      </section>
    </main>
  );
}
