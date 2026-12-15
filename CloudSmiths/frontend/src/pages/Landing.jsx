import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight, Building2, CheckCircle2, Clock, Droplet, HandHeart, HeartPulse, Hospital,
  LocateFixed, MapPin, ShieldCheck, Sparkles, Stethoscope, Users, Zap,
} from 'lucide-react';
import { BLOOD_GROUPS } from '../lib/constants.js';
import { useReveal } from '../lib/hooks.js';
import { BloodBadge } from '../components/ui.jsx';
import Footer from '../components/Footer.jsx';

const FEATURES = [
  { icon: Sparkles, title: 'Compatibility-aware matching', text: 'Receivers only see donors whose blood group can safely give to their patient.' },
  { icon: LocateFixed, title: 'Sorted by distance', text: 'Every donor is ranked by how far away they are, so the nearest help comes first.' },
  { icon: MapPin, title: 'Pin-point locations', text: 'Pick your spot on an interactive map, search for a hospital or use your GPS.' },
  { icon: Clock, title: 'One request, many donors', text: 'Post the group, units, urgency and date once. Every compatible donor nearby is notified, and you see each reply as it comes in.' },
  { icon: ShieldCheck, title: 'Private by default', text: 'Phone numbers and emails are only shared after a donor accepts. Passwords are salted and hashed.' },
  { icon: Building2, title: 'Hospitals and blood banks', text: 'Receivers find facilities nearest to them. Hospitals see how many donors are available for each group.' },
];

const STEPS = [
  { title: 'Register in minutes', text: 'Choose your role, add your blood group and drop a pin on the map.' },
  { title: 'Get matched', text: 'The platform lists compatible donors or receivers, sorted by distance.' },
  { title: 'Notify and accept', text: 'Compatible donors nearby get an alert. They accept or decline with one click.' },
  { title: 'Connect and save lives', text: 'Once accepted, both sides can see each other\'s contact details and coordinate.' },
];

const ROLE_CARDS = [
  {
    role: 'donor', icon: HandHeart, title: 'Blood donor', tone: 'rose',
    points: ['Register your blood group and location', 'Receive nearby requests', 'Accept or decline in one tap', 'Keep your donation history up to date'],
    cta: 'Register as donor', to: '/signup/donor',
  },
  {
    role: 'receiver', icon: Stethoscope, title: 'Blood receiver', tone: 'blue',
    points: ['Post the blood group, units and urgency', 'Compatible donors nearby are notified', 'See each reply and donor contact once accepted', 'Find hospitals and blood banks near you'],
    cta: 'Register as receiver', to: '/signup/receiver',
  },
  {
    role: 'hospital', icon: Hospital, title: 'Hospital / blood bank', tone: 'teal',
    points: ['Register your facility with its address', 'See available donors by blood group', 'Receivers find you by distance', 'Donor phone numbers stay private until a donor accepts'],
    cta: 'Register hospital', to: '/signup/hospital',
  },
];

function Reveal({ as: Tag = 'section', className = '', children, ...rest }) {
  const ref = useRef(null);
  useReveal(ref);
  return (
    <Tag ref={ref} className={`reveal ${className}`} {...rest}>
      {children}
    </Tag>
  );
}

function Counter({ to, suffix = '' }) {
  const ref = useRef(null);
  const [value, setValue] = useState(0);
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof IntersectionObserver === 'undefined') { setValue(to); return undefined; }
    const observer = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) return;
      observer.disconnect();
      const start = performance.now();
      const duration = 900;
      const tick = (now) => {
        const progress = Math.min((now - start) / duration, 1);
        setValue(Math.round(to * (1 - Math.pow(1 - progress, 3))));
        if (progress < 1) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    }, { threshold: 0.5 });
    observer.observe(el);
    return () => observer.disconnect();
  }, [to]);
  return <span ref={ref}>{value}{suffix}</span>;
}

function Hero() {
  return (
    <section className="hero">
      <div className="container hero-grid">
        <div className="hero-copy">
          <span className="eyebrow"><Droplet size={14} aria-hidden="true" /> Blood donation, made fast</span>
          <h1>Every drop finds the <span className="gradient-text">right person</span>.</h1>
          <p className="lead">
            LifeSaver connects blood donors, receivers and hospitals. We match people by blood
            compatibility and distance, so help reaches patients when minutes matter.
          </p>
          <div className="hero-actions">
            <Link to="/signup/donor" className="btn btn-primary btn-lg">
              Become a donor <ArrowRight size={18} aria-hidden="true" />
            </Link>
            <Link to="/signup/receiver" className="btn btn-outline btn-lg">I need blood</Link>
          </div>
          <div className="hero-stats">
            <div><strong><Counter to={8} /></strong><span>blood groups supported</span></div>
            <div><strong><Counter to={3} /></strong><span>lives helped per donation (up to)</span></div>
            <div><strong>24/7</strong><span>access from any device</span></div>
          </div>
        </div>

        <div className="hero-visual" aria-hidden="true">
          <div className="pulse-ring ring-1" />
          <div className="pulse-ring ring-2" />
          <div className="hero-drop"><Droplet size={64} strokeWidth={1.5} /></div>
          <div className="float-card card-a">
            <BloodBadge group="O+" size="sm" />
            <div>
              <strong>Nearby donor</strong>
              <span><MapPin size={12} /> 1.4 km away</span>
            </div>
          </div>
          <div className="float-card card-b">
            <CheckCircle2 size={22} className="ok-icon" />
            <div>
              <strong>Request accepted</strong>
              <span>Contact shared securely</span>
            </div>
          </div>
          <div className="float-card card-c">
            <HeartPulse size={20} className="rose-icon" />
            <span>Matching in real time</span>
          </div>
        </div>
      </div>
    </section>
  );
}

function Features() {
  return (
    <Reveal id="features" className="section">
      <div className="container">
        <div className="section-head">
          <span className="eyebrow">Features</span>
          <h2>Built for the moments when it matters</h2>
          <p>Everything a donor, receiver or hospital needs, in one simple place.</p>
        </div>
        <div className="feature-grid">
          {FEATURES.map(({ icon: Icon, title, text }) => (
            <article key={title} className="feature-card">
              <div className="feature-icon"><Icon size={22} aria-hidden="true" /></div>
              <h3>{title}</h3>
              <p>{text}</p>
            </article>
          ))}
        </div>
      </div>
    </Reveal>
  );
}

function HowItWorks() {
  return (
    <Reveal id="how-it-works" className="section section-tint">
      <div className="container">
        <div className="section-head">
          <span className="eyebrow">How it works</span>
          <h2>From sign-up to saving a life in four steps</h2>
        </div>
        <ol className="steps">
          {STEPS.map((step, index) => (
            <li key={step.title} className="step">
              <span className="step-number">{index + 1}</span>
              <h3>{step.title}</h3>
              <p>{step.text}</p>
            </li>
          ))}
        </ol>
      </div>
    </Reveal>
  );
}

function Compatibility() {
  const donorsFor = {
    'A+': ['A+', 'A-', 'O+', 'O-'],
    'A-': ['A-', 'O-'],
    'B+': ['B+', 'B-', 'O+', 'O-'],
    'B-': ['B-', 'O-'],
    'AB+': BLOOD_GROUPS,
    'AB-': ['A-', 'B-', 'AB-', 'O-'],
    'O+': ['O+', 'O-'],
    'O-': ['O-'],
  };
  return (
    <Reveal className="section">
      <div className="container">
        <div className="section-head">
          <span className="eyebrow">Compatibility</span>
          <h2>Who can give to whom</h2>
          <p>Receivers are shown only donors from the groups listed for their blood type.</p>
        </div>
        <div className="compat-grid">
          {Object.entries(donorsFor).map(([group, donors]) => (
            <div key={group} className="compat-card">
              <div className="compat-head">
                <BloodBadge group={group} />
                <span>needs</span>
              </div>
              <div className="compat-donors">
                {donors.map((d) => <span key={d} className="mini-chip">{d}</span>)}
              </div>
            </div>
          ))}
        </div>
      </div>
    </Reveal>
  );
}

function Roles() {
  return (
    <Reveal id="roles" className="section section-tint">
      <div className="container">
        <div className="section-head">
          <span className="eyebrow">Who can join</span>
          <h2>One platform, three ways to help</h2>
        </div>
        <div className="role-grid">
          {ROLE_CARDS.map(({ role, icon: Icon, title, tone, points, cta, to }) => (
            <article key={role} className={`role-card tone-${tone}`}>
              <div className="role-icon"><Icon size={26} aria-hidden="true" /></div>
              <h3>{title}</h3>
              <ul>
                {points.map((point) => (
                  <li key={point}><CheckCircle2 size={16} aria-hidden="true" /> {point}</li>
                ))}
              </ul>
              <Link to={to} className="btn btn-primary btn-block">
                {cta} <ArrowRight size={16} aria-hidden="true" />
              </Link>
            </article>
          ))}
        </div>
      </div>
    </Reveal>
  );
}

function CallToAction() {
  return (
    <Reveal className="section">
      <div className="container">
        <div className="cta-banner">
          <div>
            <h2>Ready to be someone’s match?</h2>
            <p>Registration takes about two minutes. Your details stay private until you choose to connect.</p>
          </div>
          <div className="cta-actions">
            <Link to="/signup/donor" className="btn btn-light btn-lg"><Users size={18} aria-hidden="true" /> Join as donor</Link>
            <Link to="/login" className="btn btn-ghost-light btn-lg">Log in</Link>
          </div>
          <Zap className="cta-decor" size={180} strokeWidth={0.8} aria-hidden="true" />
        </div>
      </div>
    </Reveal>
  );
}

export default function Landing() {
  return (
    <>
      <Hero />
      <Features />
      <HowItWorks />
      <Compatibility />
      <Roles />
      <CallToAction />
      <Footer />
    </>
  );
}
