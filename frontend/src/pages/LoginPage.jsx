// Sign-in screen. The session lives in an HttpOnly cookie set by the server, so nothing is stored in the browser by this page.
import { useState } from 'react';
import { ArrowLeft, Eye, EyeOff, Loader } from 'lucide-react';
import { api } from '../api';
import Logo from '../components/Logo';
import { ErrorBox } from '../components/ui';
import { btnPrimary, input, label } from '../theme';

export default function LoginPage({ onSignedIn, onBack }) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const submit = async (e) => {
    e.preventDefault();
    if (busy) return;
    setBusy(true); setError(null);
    try {
      onSignedIn(await api.login(username, password));
    } catch (err) {
      // "401: Wrong username or password." -> show the sentence, not the status code
      setError(/^(401|429): /.test(err.message) ? err.message.slice(5) : `Could not reach the server (${err.message}).`);
      setBusy(false);
    }
  };

  return (
    <div className="login">
      <div className="login-card page-in">
        <Logo />
        <h1 className="login-title">Sign in</h1>
        <p className="login-sub">Use the account you were given to open the dashboard.</p>
        <form onSubmit={submit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div>
            <label htmlFor="login-user" style={label}>Username</label>
            <input id="login-user" style={{ ...input, padding: '10px 12px', fontSize: 14 }} value={username} onChange={e => setUsername(e.target.value)}
              autoComplete="username" autoCapitalize="none" spellCheck={false} autoFocus required />
          </div>
          <div>
            <label htmlFor="login-pass" style={label}>Password</label>
            <div style={{ position: 'relative' }}>
              <input id="login-pass" type={show ? 'text' : 'password'} style={{ ...input, padding: '10px 42px 10px 12px', fontSize: 14 }} value={password}
                onChange={e => setPassword(e.target.value)} autoComplete="current-password" required />
              <button type="button" onClick={() => setShow(s => !s)} aria-label={show ? 'Hide password' : 'Show password'} aria-pressed={show}
                style={{ position: 'absolute', right: 4, top: 4, bottom: 4, width: 34, display: 'flex', alignItems: 'center', justifyContent: 'center', border: 'none', background: 'none', color: '#6F776F', cursor: 'pointer', borderRadius: 6 }}>
                {show ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </div>
          </div>
          {error && <div role="alert"><ErrorBox error={error} /></div>}
          <button type="submit" disabled={busy} style={{ ...btnPrimary, justifyContent: 'center', padding: '11px 16px', fontSize: 14, marginTop: 4 }}>
            {busy ? <><Loader size={15} className="spin" />Signing in…</> : 'Sign in'}
          </button>
        </form>
      </div>
      <button className="linklike login-back" onClick={onBack}><ArrowLeft size={14} />Back to home</button>
    </div>
  );
}
