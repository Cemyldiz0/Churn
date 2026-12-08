import { useCallback, useEffect, useState } from 'react';
import { BarChart3, Brain, Columns3, Database, LayoutDashboard, Layers, ListChecks, LogOut, Settings, Shield, User, Users } from 'lucide-react';
import { api, UNAUTHORIZED_EVENT } from './api';
import { ModelProvider, useModel } from './ModelContext';
import LandingPage from './pages/LandingPage';
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import SinglePredictionPage from './pages/SinglePredictionPage';
import BatchPredictionPage from './pages/BatchPredictionPage';
import ExplainabilityPage from './pages/ExplainabilityPage';
import SegmentationPage from './pages/SegmentationPage';
import RetentionPage from './pages/RetentionPage';
import ModelPerformancePage from './pages/ModelPerformancePage';
import AdminPage from './pages/AdminPage';
import DatasetsPage from './pages/DatasetsPage';
import ColumnReviewPage from './pages/ColumnReviewPage';
import ColumnAnalysisPage from './pages/ColumnAnalysisPage';
import { ErrorBox, PageGuide } from './components/ui';
import Logo from './components/Logo';
import { PAGE_GROUPS, PAGE_REQUIRES } from './constants';
import { COLORS, SHELL } from './theme';

// Sayfa kaydı. Menüdeki gruplar kullanıcının iş akışını izler: veriyi hazırla → anla → harekete geç.
const PAGES = [
  { id: 'datasets', label: 'Datasets', icon: Database, component: DatasetsPage, group: 'prepare', always: true },
  { id: 'review', label: 'Column review', icon: ListChecks, component: ColumnReviewPage, group: 'prepare', always: true },
  { id: 'columns', label: 'Column analysis', icon: Columns3, component: ColumnAnalysisPage, group: 'prepare', always: true },
  { id: 'dashboard', label: 'Overview', icon: LayoutDashboard, component: DashboardPage, group: 'understand' },
  { id: 'explainability', label: 'Churn drivers', icon: Brain, component: ExplainabilityPage, group: 'understand' },
  { id: 'segmentation', label: 'Segments', icon: Layers, component: SegmentationPage, group: 'understand' },
  { id: 'single', label: 'Score a customer', icon: User, component: SinglePredictionPage, group: 'act' },
  { id: 'batch', label: 'Score a list', icon: Users, component: BatchPredictionPage, group: 'act' },
  { id: 'retention', label: 'Retention plan', icon: Shield, component: RetentionPage, group: 'act' },
  { id: 'performance', label: 'Model quality', icon: BarChart3, component: ModelPerformancePage, group: 'system' },
  { id: 'admin', label: 'Settings', icon: Settings, component: AdminPage, group: 'system' },
];

function Brand({ onHome }) {
  return (
    <button onClick={onHome} title="Home page" style={{ display: 'block', width: '100%', padding: '22px 20px 16px', border: 'none', background: 'none', textAlign: 'left', cursor: 'pointer', fontFamily: 'inherit' }}>
      <Logo />
    </button>
  );
}

function Account({ user, onSignOut }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '10px 20px', borderTop: `1px solid ${COLORS.border}`, fontSize: 12.5 }}>
      <User size={15} color={SHELL.muted} style={{ flexShrink: 0 }} />
      <span style={{ flex: 1, color: COLORS.ink, fontWeight: 600, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{user}</span>
      <button onClick={onSignOut} style={{ display: 'inline-flex', alignItems: 'center', gap: 5, padding: '5px 9px', border: `1px solid ${COLORS.border}`, borderRadius: 6, background: '#fff', color: SHELL.text, fontSize: 12, fontWeight: 600, cursor: 'pointer', fontFamily: 'inherit' }}>
        <LogOut size={13} />Sign out
      </button>
    </div>
  );
}

function StatusRow({ label, children }) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, padding: '3px 0' }}>
      <span style={{ color: SHELL.muted }}>{label}</span>
      <span style={{ color: COLORS.ink, fontWeight: 500, textAlign: 'right', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', maxWidth: 140 }}>{children}</span>
    </div>
  );
}

function SystemStatus() {
  const { settings, active, health, error } = useModel();
  const ok = !error && settings;
  return (
    <div style={{ fontSize: 11.5, lineHeight: 1.5 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 7, marginBottom: 8, color: COLORS.ink, fontWeight: 600 }}>
        <span style={{ width: 7, height: 7, borderRadius: 4, background: error ? COLORS.high : ok ? COLORS.low : COLORS.medium }} />
        {error ? 'Server offline' : ok ? 'Ready' : health && !health.dataset ? 'No model yet' : 'Connecting…'}
      </div>
      {error && <div style={{ color: COLORS.high }}>{error}</div>}
      {ok && (<>
        <StatusRow label="Dataset">{health?.dataset ?? '–'}</StatusRow>
        <StatusRow label="Model">{active?.label ?? settings.active_model}</StatusRow>
        <StatusRow label="Trained">{active?.trained_at?.slice(0, 10) ?? '–'}</StatusRow>
        <StatusRow label="Alert threshold">{settings.threshold.toFixed(2)}</StatusRow>
        <StatusRow label="AI summaries">{!health?.llm ? '–' : health.llm.state === 'ready' ? 'On' : health.llm.state === 'error' ? 'Error' : 'Off (templates)'}</StatusRow>
      </>)}
    </div>
  );
}

function NavItem({ page, active, disabled, onClick }) {
  const [hover, setHover] = useState(false);
  const Icon = page.icon;
  return (
    <button disabled={disabled} title={disabled ? 'Train and activate a dataset first' : undefined} onClick={onClick}
      onMouseEnter={() => setHover(true)} onMouseLeave={() => setHover(false)}
      style={{ display: 'flex', alignItems: 'center', gap: 10, width: '100%', padding: '8px 12px', border: 'none', borderRadius: 8, textAlign: 'left',
        cursor: disabled ? 'default' : 'pointer', opacity: disabled ? 0.4 : 1, fontSize: 13.5, fontFamily: 'inherit',
        fontWeight: active ? 600 : 450, color: active ? COLORS.blue : SHELL.text,
        background: active ? SHELL.activeBg : hover && !disabled ? SHELL.hoverBg : 'transparent',
        boxShadow: active ? `inset 3px 0 0 ${COLORS.blue}` : 'none' }}>
      <Icon size={17} strokeWidth={active ? 2.2 : 1.8} />{page.label}
    </button>
  );
}

function Shell({ user, onSignOut, onHome }) {
  const [activePage, setActivePage] = useState('dashboard');
  const [picked, setPicked] = useState(null);
  const [customerId, setCustomerId] = useState(null);      // customer opened from a list: 'Score a customer' loads it
  const goTo = (p, id = null) => { setCustomerId(id); setActivePage(p); };
  const { error, health, modules } = useModel();
  // Veri seti sayfalarının üzerinde çalıştığı veri seti: kullanıcının seçtiği, yoksa şu an servis edilen
  const datasetId = picked ?? health?.dataset_id ?? null;
  const noModel = health && !health.dataset;          // hiç model yok: yalnızca veri seti sayfaları anlamlı
  // Aktif veri setinde karşılığı olmayan sayfalar (ör. kümeleme ve değer bilgisi yoksa Segments) menüden kalkar
  const pages = PAGES.filter(p => noModel || !PAGE_REQUIRES[p.id] || PAGE_REQUIRES[p.id].some(m => modules[m]));
  const wanted = pages.find(p => p.id === activePage) ? activePage : 'dashboard';
  const page = noModel && !pages.find(p => p.id === wanted)?.always ? 'datasets' : wanted;
  const Active = pages.find(p => p.id === page)?.component || DashboardPage;
  return (
    <div style={{ display: 'flex', height: '100vh', fontFamily: SHELL.font, background: SHELL.pageBg, color: COLORS.ink }}>
      <aside style={{ width: 256, background: SHELL.sidebarBg, borderRight: `1px solid ${COLORS.border}`, display: 'flex', flexDirection: 'column', flexShrink: 0 }}>
        <Brand onHome={onHome} />
        <nav style={{ flex: 1, overflowY: 'auto', padding: '4px 12px 12px' }}>
          {PAGE_GROUPS.map(g => {
            const items = pages.filter(p => p.group === g.id);
            if (!items.length) return null;
            return (
              <div key={g.id} style={{ marginTop: 14 }}>
                <div style={{ padding: '0 12px 6px', fontSize: 10.5, fontWeight: 600, letterSpacing: 0.7, textTransform: 'uppercase', color: SHELL.muted }}>{g.label}</div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
                  {items.map(p => <NavItem key={p.id} page={p} active={page === p.id} disabled={noModel && !p.always} onClick={() => goTo(p.id)} />)}
                </div>
              </div>
            );
          })}
        </nav>
        <div style={{ padding: '14px 20px 18px', borderTop: `1px solid ${COLORS.border}` }}><SystemStatus /></div>
        {user && <Account user={user} onSignOut={onSignOut} />}
      </aside>
      <main style={{ flex: 1, overflow: 'auto', padding: '30px 36px 48px' }}>
        <div key={page} className="page-in" style={{ maxWidth: 1320, margin: '0 auto' }}>
          {error && <div style={{ marginBottom: 16 }}><ErrorBox error={`The server is not reachable (${error}). Start it with: uvicorn cuvio.api.app:app --port 8000`} /></div>}
          <PageGuide page={page} goTo={goTo} available={pages.map(p => p.id)} />
          <Active datasetId={datasetId} setDatasetId={setPicked} goTo={goTo} customerId={customerId} />
        </div>
      </main>
    </div>
  );
}

// Üç ekran, adres çubuğundaki hash ile: '' ana sayfa · '#/login' giriş · '#/app' uygulama. Yenilemede ve geri tuşunda korunur.
const ROUTES = { '#/login': 'login', '#/app': 'app' };
function useRoute() {
  const read = () => ROUTES[window.location.hash] ?? 'home';
  const [route, setRoute] = useState(read);
  useEffect(() => {
    const onChange = () => setRoute(read());
    window.addEventListener('hashchange', onChange);
    return () => window.removeEventListener('hashchange', onChange);
  }, []);
  const go = useCallback((r) => { window.location.hash = r === 'home' ? '' : `/${r}`; window.scrollTo(0, 0); }, []);
  return [route, go];
}

export default function App() {
  const [route, go] = useRoute();
  const [auth, setAuth] = useState(null);               // null = henüz soruluyor
  useEffect(() => {
    // Sunucuya ulaşılamıyorsa kabuk açılır ve kendi "server offline" uyarısını gösterir.
    api.me().then(setAuth).catch(() => setAuth({ required: false, authenticated: true, user: null }));
    const expired = () => setAuth({ required: true, authenticated: false, user: null });
    window.addEventListener(UNAUTHORIZED_EVENT, expired);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, expired);
  }, []);
  const signedIn = !!auth?.authenticated;

  // Ana sayfadan giriş her zaman giriş ekranından geçer: açık bir oturum olsa bile kullanıcı adı ve parola yeniden sorulur.
  if (route === 'home') return <LandingPage signedIn={false} onEnter={() => go('login')} />;
  if (!auth) return <div style={{ height: '100vh', background: SHELL.pageBg }} />;
  if (route === 'login' || !signedIn) return <LoginPage onSignedIn={(a) => { setAuth(a); go('app'); }} onBack={() => go('home')} />;
  const signOut = async () => { try { await api.logout(); } catch { /* çerez zaten geçersiz olabilir */ } setAuth(a => ({ ...a, authenticated: false, user: null })); go('home'); };
  return <ModelProvider><Shell user={auth.required ? auth.user : null} onSignOut={signOut} onHome={() => go('home')} /></ModelProvider>;
}
