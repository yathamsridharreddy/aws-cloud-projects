import { Link } from 'react-router-dom';
import { Droplet } from 'lucide-react';

export default function NotFound() {
  return (
    <main className="container not-found">
      <Droplet size={48} aria-hidden="true" />
      <h1>Page not found</h1>
      <p className="muted">The page you are looking for does not exist or has moved.</p>
      <Link to="/" className="btn btn-primary">Back to home</Link>
    </main>
  );
}
