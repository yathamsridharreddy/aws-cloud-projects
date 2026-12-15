import { Route, Routes } from 'react-router-dom';
import Navbar from './components/Navbar.jsx';
import ProtectedRoute from './components/ProtectedRoute.jsx';
import Landing from './pages/Landing.jsx';
import Login from './pages/Login.jsx';
import Signup from './pages/Signup.jsx';
import NotFound from './pages/NotFound.jsx';
import DonorDashboard from './pages/dashboard/DonorDashboard.jsx';
import ReceiverDashboard from './pages/dashboard/ReceiverDashboard.jsx';
import HospitalDashboard from './pages/dashboard/HospitalDashboard.jsx';

export default function App() {
  return (
    <div className="app">
      <a href="#main" className="skip-link">Skip to content</a>
      <Navbar />
      <div id="main">
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route path="/login" element={<Login />} />
          <Route path="/signup/:role" element={<Signup />} />
          <Route
            path="/dashboard/donor"
            element={<ProtectedRoute role="donor"><DonorDashboard /></ProtectedRoute>}
          />
          <Route
            path="/dashboard/receiver"
            element={<ProtectedRoute role="receiver"><ReceiverDashboard /></ProtectedRoute>}
          />
          <Route
            path="/dashboard/hospital"
            element={<ProtectedRoute role="hospital"><HospitalDashboard /></ProtectedRoute>}
          />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </div>
    </div>
  );
}
