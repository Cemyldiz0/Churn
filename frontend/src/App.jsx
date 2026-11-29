import { useState } from 'react';
import { BarChart3, Brain, Columns3, Database, LayoutDashboard, Layers, ListChecks, Settings, Shield, User, Users } from 'lucide-react';
import { ModelProvider, useModel } from './ModelContext';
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

function Brand() {
  return (
    <div style={{ padding: '22px 20px 18px', display: 'flex', alignItems: 'center', gap: 10 }}>
      <svg width="28" height="28" viewBox="0 0 28 28" aria-hidden="true">
        <rect width="28" height="28" rx="6" fill={COLORS.blue} />
        <path d="M7 9.5h9.5a4.5 4.5 0 0 1 0 9H12" fill="none" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" />
        <path d="M14.5 15.5 11.5 18.5l3 3" fill="none" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <div>
        <div style={{ fontSize: 16, fontWeight: 700, letterSpacing: -0.2, color: COLORS.ink }}>Cuvio</div>
        <div style={{ fontSize: 11, color: SHELL.muted }}>Customer retention</div>
      </div>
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
      style={{ display: 'flex', alignItems: 'center', gap: 10, width: '100%', padding: '8px 12px', border: 'none', borderRadius: 6, textAlign: 'left',
        cursor: disabled ? 'default' : 'pointer', opacity: disabled ? 0.4 : 1, fontSize: 13.5, fontFamily: 'inherit',
        fontWeight: active ? 600 : 450, color: active ? COLORS.blue : SHELL.text,
        background: active ? SHELL.activeBg : hover && !disabled ? SHELL.hoverBg : 'transparent',
        boxShadow: active ? `inset 3px 0 0 ${COLORS.blue}` : 'none' }}>
      <Icon size={17} strokeWidth={active ? 2.2 : 1.8} />{page.label}
    </button>
  );
}

function Shell() {
  const [activePage, setActivePage] = useState('dashboard');
  const [picked, setPicked] = useState(null);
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
      <aside style={{ width: 248, background: SHELL.sidebarBg, borderRight: `1px solid ${COLORS.border}`, display: 'flex', flexDirection: 'column', flexShrink: 0 }}>
        <Brand />
        <nav style={{ flex: 1, overflowY: 'auto', padding: '4px 12px 12px' }}>
          {PAGE_GROUPS.map(g => {
            const items = pages.filter(p => p.group === g.id);
            if (!items.length) return null;
            return (
              <div key={g.id} style={{ marginTop: 14 }}>
                <div style={{ padding: '0 12px 6px', fontSize: 10.5, fontWeight: 600, letterSpacing: 0.7, textTransform: 'uppercase', color: SHELL.muted }}>{g.label}</div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
                  {items.map(p => <NavItem key={p.id} page={p} active={page === p.id} disabled={noModel && !p.always} onClick={() => setActivePage(p.id)} />)}
                </div>
              </div>
            );
          })}
        </nav>
        <div style={{ padding: '14px 20px 18px', borderTop: `1px solid ${COLORS.border}` }}><SystemStatus /></div>
      </aside>
      <main style={{ flex: 1, overflow: 'auto', padding: '26px 32px 40px' }}>
        <div style={{ maxWidth: 1320, margin: '0 auto' }}>
          {error && <div style={{ marginBottom: 16 }}><ErrorBox error={`The server is not reachable (${error}). Start it with: uvicorn cuvio.api.app:app --port 8000`} /></div>}
          <PageGuide page={page} goTo={setActivePage} available={pages.map(p => p.id)} />
          <Active datasetId={datasetId} setDatasetId={setPicked} goTo={setActivePage} />
        </div>
      </main>
    </div>
  );
}

export default function App() {
  return <ModelProvider><Shell /></ModelProvider>;
}
