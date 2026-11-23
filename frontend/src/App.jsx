import { useState } from 'react';
import { Activity, BarChart3, Brain, ChevronRight, Columns3, Database, Info, LayoutDashboard, Layers, ListChecks, Settings, Shield, User, Users } from 'lucide-react';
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
import { ErrorBox } from './components/ui';

const PAGES = [
  { id: 'datasets', label: 'Datasets', icon: Database, component: DatasetsPage, always: true },
  { id: 'review', label: 'Column Review', icon: ListChecks, component: ColumnReviewPage, always: true },
  { id: 'columns', label: 'Column Analysis', icon: Columns3, component: ColumnAnalysisPage, always: true },
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard, component: DashboardPage },
  { id: 'single', label: 'Single Prediction', icon: User, component: SinglePredictionPage },
  { id: 'batch', label: 'Batch Prediction', icon: Users, component: BatchPredictionPage },
  { id: 'explainability', label: 'Explainability', icon: Brain, component: ExplainabilityPage },
  { id: 'segmentation', label: 'Segmentation', icon: Layers, component: SegmentationPage },
  { id: 'retention', label: 'Retention', icon: Shield, component: RetentionPage },
  { id: 'performance', label: 'Model Performance', icon: BarChart3, component: ModelPerformancePage },
  { id: 'admin', label: 'Admin & Settings', icon: Settings, component: AdminPage },
];

function SystemStatus() {
  const { settings, active, health, error } = useModel();
  return (
    <div style={{ padding: 14, borderRadius: 8, background: '#1E293B', fontSize: 11, color: '#64748B', lineHeight: 1.6 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 6, color: '#94A3B8', fontWeight: 600 }}><Info size={12} />System Status</div>
      {error ? <span style={{ color: '#F87171' }}>API offline: {error}</span> : !settings ? 'Connecting…' : (<>
        Dataset: {health?.dataset ?? '–'}<br />
        Model: {active?.label ?? settings.active_model}<br />
        Algorithm: {active?.algorithm ?? '–'}<br />
        Trained: {active?.trained_at?.slice(0, 10) ?? '–'}<br />
        Threshold: {settings.threshold.toFixed(2)}<br />
        LLM layer: {!health?.llm ? '–' : health.llm.state === 'ready' ? 'Claude ready' : health.llm.state === 'error' ? <span style={{ color: '#F87171' }}>Claude error ({health.llm.detail})</span> : 'template mode'}
      </>)}
    </div>
  );
}

function Shell() {
  const [activePage, setActivePage] = useState('dashboard');
  const [picked, setPicked] = useState(null);
  const { error, health } = useModel();
  // Veri seti sayfalarının üzerinde çalıştığı veri seti: kullanıcının seçtiği, yoksa şu an servis edilen
  const datasetId = picked ?? health?.dataset_id ?? null;
  const noModel = health && !health.dataset;          // hiç model yok: yalnızca veri seti sayfaları anlamlı
  const page = noModel && !PAGES.find(p => p.id === activePage)?.always ? 'datasets' : activePage;
  const Active = PAGES.find(p => p.id === page)?.component || DashboardPage;
  return (
    <div style={{ display: 'flex', height: '100vh', fontFamily: "-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif", background: '#F1F5F9' }}>
      <aside style={{ width: 260, background: '#0F172A', color: '#fff', display: 'flex', flexDirection: 'column', flexShrink: 0 }}>
        <div style={{ padding: '24px 20px 20px', borderBottom: '1px solid #1E293B', display: 'flex', alignItems: 'center', gap: 10 }}>
          <div style={{ width: 36, height: 36, borderRadius: 8, background: 'linear-gradient(135deg,#3B82F6,#8B5CF6)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}><Activity size={20} color="#fff" /></div>
          <div><div style={{ fontSize: 15, fontWeight: 700, letterSpacing: -0.3 }}>Cuvio</div><div style={{ fontSize: 11, color: '#64748B' }}>Churn Intelligence</div></div>
        </div>
        <nav style={{ flex: 1, padding: '12px 10px', display: 'flex', flexDirection: 'column', gap: 2 }}>
          {PAGES.map(p => {
            const on = page === p.id; const off = noModel && !p.always;
            return (
              <button key={p.id} disabled={off} title={off ? 'Train and activate a dataset first' : undefined} onClick={() => setActivePage(p.id)} style={{ opacity: off ? 0.35 : 1, display: 'flex', alignItems: 'center', gap: 10, padding: '10px 14px', borderRadius: 8, border: 'none', background: on ? '#1E293B' : 'transparent', color: on ? '#fff' : '#94A3B8', cursor: 'pointer', fontSize: 13, fontWeight: on ? 600 : 400, textAlign: 'left', width: '100%' }}>
                <p.icon size={18} />{p.label}{on && <ChevronRight size={14} style={{ marginLeft: 'auto', opacity: .5 }} />}
              </button>
            );
          })}
        </nav>
        <div style={{ padding: '16px 20px', borderTop: '1px solid #1E293B' }}><SystemStatus /></div>
      </aside>
      <main style={{ flex: 1, overflow: 'auto', padding: 28 }}>
        {error && <div style={{ marginBottom: 16 }}><ErrorBox error={`Backend unreachable (${error}). Start it with: uvicorn cuvio.api.app:app --port 8000`} /></div>}
        <Active datasetId={datasetId} setDatasetId={setPicked} goTo={setActivePage} />
      </main>
    </div>
  );
}

export default function App() {
  return <ModelProvider><Shell /></ModelProvider>;
}
