import { Link } from 'react-router-dom';
import { Droplet } from 'lucide-react';

export default function Footer() {
  return (
    <footer className="footer">
      <div className="container footer-grid">
        <div>
          <Link to="/" className="brand">
            <span className="brand-mark"><Droplet size={18} aria-hidden="true" /></span>
            LifeSaver
          </Link>
          <p className="muted">A blood donation network that connects donors, receivers and hospitals.</p>
        </div>
        <div>
          <h4>Get started</h4>
          <Link to="/signup/donor">Become a donor</Link>
          <Link to="/signup/receiver">Register as receiver</Link>
          <Link to="/signup/hospital">Hospital registration</Link>
        </div>
        <div>
          <h4>Account</h4>
          <Link to="/login">Log in</Link>
        </div>
      </div>
      <div className="container footer-bottom">
        <span>© {new Date().getFullYear()} LifeSaver. Saving lives, one donation at a time.</span>
      </div>
    </footer>
  );
}
