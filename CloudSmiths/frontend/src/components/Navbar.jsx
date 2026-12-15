import { useState } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import { Droplet, LogOut, Menu, X } from 'lucide-react';
import { useAuth } from '../context/AuthContext.jsx';
import { useToast } from '../context/ToastContext.jsx';
import { ROLES } from '../lib/constants.js';

const LANDING_LINKS = [
  ['#features', 'Features'],
  ['#how-it-works', 'How it works'],
  ['#roles', 'Who can join'],
];

export default function Navbar() {
  const { user, logout } = useAuth();
  const toast = useToast();
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const close = () => setOpen(false);

  async function handleLogout() {
    close();
    try {
      await logout();
      toast.info('You have been logged out.');
      navigate('/');
    } catch (err) {
      toast.error(err.message);
    }
  }

  return (
    <header className="navbar">
      <div className="container navbar-inner">
        <Link to="/" className="brand" onClick={close}>
          <span className="brand-mark"><Droplet size={18} aria-hidden="true" /></span>
          LifeSaver
        </Link>

        <nav id="primary-nav" className={`nav-links ${open ? 'is-open' : ''}`} aria-label="Main">
          {pathname === '/' && LANDING_LINKS.map(([href, label]) => (
            <a key={href} href={href} className="nav-link" onClick={close}>{label}</a>
          ))}
          {user ? (
            <>
              <NavLink to={ROLES[user.role].dashboard} className="nav-link" onClick={close}>Dashboard</NavLink>
              <button type="button" className="btn btn-ghost btn-sm" onClick={handleLogout}>
                <LogOut size={16} aria-hidden="true" /> Log out
              </button>
            </>
          ) : (
            <>
              <NavLink to="/login" className="nav-link" onClick={close}>Log in</NavLink>
              <Link to="/signup/donor" className="btn btn-primary btn-sm" onClick={close}>Become a donor</Link>
            </>
          )}
        </nav>

        <button
          type="button"
          className="icon-btn nav-toggle"
          aria-label={open ? 'Close menu' : 'Open menu'}
          aria-expanded={open}
          aria-controls="primary-nav"
          onClick={() => setOpen((value) => !value)}
        >
          {open ? <X size={20} /> : <Menu size={20} />}
        </button>
      </div>
    </header>
  );
}
