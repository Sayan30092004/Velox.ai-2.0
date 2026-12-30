import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import logo from '../assets/logo.png';

const USERS_KEY = 'velox.users';
const SESSION_KEY = 'velox.session';

function readUsers() {
  try { return JSON.parse(localStorage.getItem(USERS_KEY) || '[]'); }
  catch { return []; }
}

export default function AuthPage() {
  const navigate = useNavigate();
  const [mode, setMode] = useState('choose');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [error, setError] = useState('');

  const continueAsGuest = () => {
    localStorage.setItem(SESSION_KEY, JSON.stringify({
      id: 'guest', name: 'Guest learner', email: '', role: 'guest',
      createdAt: new Date().toISOString()
    }));
    navigate('/app');
  };

  const submit = async (event) => {
    event.preventDefault();
    setError('');
    const normalizedEmail = email.trim().toLowerCase();
    if (!normalizedEmail || !password) return setError('Enter your email address and password.');
    const users = readUsers();
    const passwordHash = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(password)).then((buffer) => Array.from(new Uint8Array(buffer), (byte) => byte.toString(16).padStart(2, '0')).join(''));

    if (mode === 'signup') {
      if (!name.trim()) return setError('Please enter your name.');
      if (password.length < 8) return setError('Use a password with at least 8 characters.');
      if (password !== confirm) return setError('Your passwords do not match.');
      if (users.some((user) => user.email === normalizedEmail)) return setError('An account with this email already exists. Please sign in.');
      const user = { id: `user-${Date.now()}`, name: name.trim(), email: normalizedEmail, passwordHash, role: 'user', createdAt: new Date().toISOString() };
      localStorage.setItem(USERS_KEY, JSON.stringify([...users, user]));
      const { passwordHash: _passwordHash, ...profile } = user;
      localStorage.setItem(SESSION_KEY, JSON.stringify(profile));
      navigate('/app');
      return;
    }

    const user = users.find((entry) => entry.email === normalizedEmail && entry.passwordHash === passwordHash);
    if (!user) return setError('Email or password is incorrect. If you are new, create an account first.');
    const { passwordHash: _passwordHash, ...profile } = user;
    localStorage.setItem(SESSION_KEY, JSON.stringify(profile));
    navigate('/app');
  };

  return (
    <main className="auth-shell">
      <div className="auth-glow auth-glow-one" /><div className="auth-glow auth-glow-two" />
      <nav className="auth-nav">
        <Link className="brand-lockup" to="/"><img src={logo} alt="" /><span>velox<span className="brand-dot">.</span>ai</span></Link>
        <Link className="auth-back" to="/">← Back to home</Link>
      </nav>
      <section className="auth-card">
        <div className="auth-mark">✦</div>
        {mode === 'choose' ? <>
          <div className="eyebrow auth-eyebrow">YOUR KNOWLEDGE, IN MOTION</div>
          <h1>Make room for<br /><span className="gradient-text">what's next.</span></h1>
          <p className="auth-intro">Your learning space is ready. Continue as a guest or create an account to keep your learning organized.</p>
          <button className="auth-primary" onClick={continueAsGuest}>Continue as guest <span>↗</span></button>
          <div className="auth-divider"><span>OR</span></div>
          <button className="auth-secondary" onClick={() => { setMode('signin'); setError(''); }}>Sign in to your account</button>
          <p className="auth-switch">New to Velox.ai? <button onClick={() => { setMode('signup'); setError(''); }}>Create an account</button></p>
          <div className="guest-note"><span>ⓘ</span> Guest work is local to this browser. Create an account for a personal profile.</div>
        </> : <>
          <button className="auth-mode-back" onClick={() => { setMode('choose'); setError(''); }}>← All options</button>
          <div className="eyebrow auth-eyebrow">{mode === 'signup' ? 'CREATE YOUR PERSONAL SPACE' : 'WELCOME BACK'}</div>
          <h1>{mode === 'signup' ? 'Create your' : 'Good to see'}<br /><span className="gradient-text">{mode === 'signup' ? 'Velox profile.' : 'again.'}</span></h1>
          <p className="auth-intro">{mode === 'signup' ? 'A few details and your learning space is yours.' : 'Sign in to continue your learning journey.'}</p>
          <form className="auth-form" onSubmit={submit}>
            {mode === 'signup' && <label>Full name<input value={name} onChange={(e) => setName(e.target.value)} placeholder="Your name" autoComplete="name" required /></label>}
            <label>Email address<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" autoComplete="email" required /></label>
            <label>Password<input type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder={mode === 'signup' ? 'At least 8 characters' : 'Your password'} autoComplete={mode === 'signup' ? 'new-password' : 'current-password'} required minLength={mode === 'signup' ? 8 : undefined} /></label>
            {mode === 'signup' && <label>Confirm password<input type="password" value={confirm} onChange={(e) => setConfirm(e.target.value)} placeholder="Enter password again" autoComplete="new-password" required /></label>}
            {error && <div className="auth-error" role="alert">{error}</div>}
            <button className="auth-primary" type="submit">{mode === 'signup' ? 'Create account' : 'Sign in'} <span>↗</span></button>
          </form>
          <p className="auth-switch">{mode === 'signup' ? 'Already have an account?' : "Don't have an account?"} <button onClick={() => { setMode(mode === 'signup' ? 'signin' : 'signup'); setError(''); }}>{mode === 'signup' ? 'Sign in' : 'Create account'}</button></p>
          <div className="guest-note"><span>ⓘ</span> Demo authentication for this build. Secure server-side accounts will be added with the backend.</div>
        </>}
      </section>
      <footer className="auth-footer">© {new Date().getFullYear()} Velox.ai · Make learning move faster.</footer>
    </main>
  );
}
