import { useState } from 'react';
import { Link, Navigate, useNavigate, useParams } from 'react-router-dom';
import { ArrowRight, Building2, Droplet, HandHeart, Stethoscope } from 'lucide-react';
import { api } from '../api/client.js';
import { useToast } from '../context/ToastContext.jsx';
import { ROLES, ROLE_ORDER } from '../lib/constants.js';
import { Field, PasswordInput, Spinner } from '../components/ui.jsx';
import RoleFields, { ROLE_KEYS } from '../components/forms/RoleFields.jsx';

const ROLE_ICONS = { donor: HandHeart, receiver: Stethoscope, hospital: Building2 };
const ROLE_INTRO = {
  donor: 'Share your blood group and location. We will invite you to help when a compatible patient is nearby.',
  receiver: 'Post a request with the blood group, units and urgency you need. Compatible donors nearby are notified.',
  hospital: 'Register your hospital or blood bank so receivers can find you, and see donors available by blood group.',
};

const INITIAL = {
  name: '', email: '', password: '', contact: '', age: '', blood_group: '',
  last_donation_month: '', hospital_name: '', hospital_id: '', address: '', facility_type: 'hospital',
  latitude: '', longitude: '',
};

export default function Signup() {
  const { role } = useParams();
  if (!ROLES[role]) return <Navigate to="/" replace />;
  // `key` resets the form whenever the account type changes.
  return <SignupForm key={role} role={role} />;
}

function SignupForm({ role }) {
  const toast = useToast();
  const navigate = useNavigate();
  const [values, setValues] = useState(INITIAL);
  const [errors, setErrors] = useState({});
  const [consent, setConsent] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const hasLocation = values.latitude !== '' && values.longitude !== '';

  function patch(changes) {
    setValues((current) => ({ ...current, ...changes }));
    setErrors((current) => {
      const next = { ...current };
      Object.keys(changes).forEach((key) => { delete next[key]; });
      return next;
    });
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (!hasLocation) {
      const message = 'Please pick your location: click the map, search for a place, or use your current location.';
      setErrors({ latitude: message });
      toast.error(message);
      document.querySelector('.location-picker')?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      return;
    }
    if (!consent) {
      toast.error('Please agree to the consent statement to continue.');
      return;
    }

    const keys = [...ROLE_KEYS[role], 'email', 'password', ...(role === 'hospital' ? ['hospital_id'] : [])];
    const payload = Object.fromEntries(keys.map((key) => [key, values[key]]));

    setSubmitting(true);
    try {
      await api.post(`/auth/register/${role}`, payload);
      toast.success('Account created. You can log in now.');
      navigate('/login', { state: { email: values.email, role } });
    } catch (err) {
      if (err.field) setErrors({ [err.field]: err.message });
      toast.error(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  const Icon = ROLE_ICONS[role];

  return (
    <main className="container signup-page">
      <div className="signup-head">
        <Link to="/" className="brand"><span className="brand-mark"><Droplet size={18} aria-hidden="true" /></span>LifeSaver</Link>
        <div className="segmented segmented-wide" role="tablist" aria-label="Account type">
          {ROLE_ORDER.map((key) => {
            const TabIcon = ROLE_ICONS[key];
            return (
              <Link
                key={key}
                to={`/signup/${key}`}
                role="tab"
                aria-selected={key === role}
                className={`segment ${key === role ? 'is-selected' : ''}`}
                replace
              >
                <TabIcon size={16} aria-hidden="true" /> {ROLES[key].label}
              </Link>
            );
          })}
        </div>
      </div>

      <div className="card signup-card">
        <div className="signup-title">
          <span className="role-icon"><Icon size={26} aria-hidden="true" /></span>
          <div>
            <h1>Register as {ROLES[role].title.toLowerCase()}</h1>
            <p className="muted">{ROLE_INTRO[role]}</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="stack" noValidate={false}>
          <fieldset className="form-section">
            <legend>Account</legend>
            <div className="form-grid">
              <Field id="email" label="Email" error={errors.email}>
                <input id="email" name="email" type="email" className="input" autoComplete="email" required
                  value={values.email} onChange={(e) => patch({ email: e.target.value })} />
              </Field>
              <Field id="password" label="Password" error={errors.password} hint="At least 8 characters.">
                <PasswordInput id="password" value={values.password} autoComplete="new-password" required minLength={8}
                  onChange={(e) => patch({ password: e.target.value })} />
              </Field>
            </div>
          </fieldset>

          <fieldset className="form-section">
            <legend>{ROLES[role].title} details</legend>
            <RoleFields role={role} values={values} onChange={patch} errors={errors} showHospitalId />
          </fieldset>

          <label className="consent">
            <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
            <span>
              I agree that my details are used only to match donors and receivers and to coordinate
              blood donation. I can update or edit them at any time.
            </span>
          </label>

          <div className="form-actions">
            <Link to="/login" className="btn btn-ghost">Already registered? Log in</Link>
            <button type="submit" className="btn btn-primary btn-lg" disabled={submitting}>
              {submitting ? <Spinner /> : null}
              {submitting ? 'Creating account…' : 'Create account'}
              {!submitting && <ArrowRight size={18} aria-hidden="true" />}
            </button>
          </div>
        </form>
      </div>
    </main>
  );
}
