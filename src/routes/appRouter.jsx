import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import LandingPage from '../pages/landingPage.jsx';
import AuthPage from '../pages/AuthPage.jsx';
import App from '../App.jsx';

function hasSession() {
  return Boolean(localStorage.getItem('velox.session'));
}

function ProtectedWorkspace() {
  return hasSession() ? <App /> : <Navigate to="/auth" replace />;
}

export default function AppRouter() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/auth" element={<AuthPage />} />
        <Route path="/app" element={<ProtectedWorkspace />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
