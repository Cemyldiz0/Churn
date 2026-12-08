// Public home page: what Cuvio does, how the workflow runs, and the way in. No API calls, so it renders before sign-in.
import { ArrowRight, Brain, Database, FileSpreadsheet, Layers, Shield, SlidersHorizontal, Sparkles, Target } from 'lucide-react';
import Logo from '../components/Logo';
import { ChurnGauge, Legend, RiskBadge, ShapBars } from '../components/ui';

const STEPS = [
  { icon: Database, title: 'Prepare data', text: 'Upload a churn Excel or CSV file. Cuvio works out what each column means; you review the result, approve it and train a model.' },
  { icon: Brain, title: 'Understand churn', text: 'See how much of the base is at risk, which behaviours drive it, and how customers group into segments.' },
  { icon: Shield, title: 'Take action', text: 'Score one customer or a whole list, then work through a retention plan ranked by customer value and risk.' },
];

const FEATURES = [
  { icon: Target, title: 'A risk score for every customer', text: 'Each customer gets a churn probability and a High, Medium or Low band, with a threshold you control.' },
  { icon: Brain, title: 'Reasons, not only scores', text: 'SHAP and LIME show which factors push a score up or down: for the whole base, a segment or one customer.' },
  { icon: FileSpreadsheet, title: 'Works with your own dataset', text: 'Column names are matched by rules, a multilingual embedding model and Claude, so no code changes are needed.' },
  { icon: Layers, title: 'Segments by value and behaviour', text: 'Value tiers and K-Means clusters show which groups are worth the most and which are slipping away.' },
  { icon: SlidersHorizontal, title: 'What-if analysis', text: 'Change a customer’s plan, usage or spend and see how the churn probability responds before you act.' },
  { icon: Sparkles, title: 'Summaries in plain language', text: 'Optional AI-written notes turn each chart into a short explanation that a business team can act on.' },
];

// Illustrative values for the preview card; the real numbers come from the model after sign-in.
const SAMPLE_DRIVERS = [
  { display: 'Support calls, last 90 days', shap: 0.21 },
  { display: 'Monthly spend change', shap: 0.14 },
  { display: 'Contract type', shap: 0.09 },
  { display: 'Tenure', shap: -0.08 },
  { display: 'Data usage', shap: -0.05 },
];

const scrollTo = (id) => document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' });

export default function LandingPage({ signedIn, onEnter }) {
  const enterLabel = signedIn ? 'Open dashboard' : 'Sign in';
  return (
    <div className="lp">
      <header className="lp-header">
        <div className="lp-wrap lp-header-row">
          <Logo />
          <nav className="lp-nav" aria-label="Sections">
            <button className="lp-navlink" onClick={() => scrollTo('how')}>How it works</button>
            <button className="lp-navlink" onClick={() => scrollTo('features')}>Features</button>
          </nav>
          <button className="lp-btn lp-btn-primary" onClick={onEnter}>{enterLabel}</button>
        </div>
      </header>

      <main>
        <section className="lp-wrap lp-hero">
          <div>
            <p className="lp-eyebrow">Customer churn prediction and behavioural insight</p>
            <h1 className="lp-h1">Know which customers are about to leave, and why.</h1>
            <p className="lp-lead">Cuvio scores every customer for churn risk, explains the reasons behind each score, and turns them into a ranked retention plan.</p>
            <div className="lp-actions">
              <button className="lp-btn lp-btn-primary lp-btn-lg" onClick={onEnter}>{enterLabel}<ArrowRight size={16} /></button>
              <button className="lp-btn lp-btn-ghost lp-btn-lg" onClick={() => scrollTo('how')}>See how it works</button>
            </div>
          </div>

          <figure className="lp-preview" aria-label="Example of a customer risk card">
            <div className="lp-preview-head">
              <div>
                <div className="lp-preview-title">Customer risk card</div>
                <div className="lp-preview-sub">Illustrative example</div>
              </div>
              <RiskBadge risk="High" />
            </div>
            <ChurnGauge value={0.73} level="High" />
            <div className="lp-preview-label">What drives this score</div>
            <ShapBars items={SAMPLE_DRIVERS} />
            <Legend />
          </figure>
        </section>

        <section id="how" className="lp-band">
          <div className="lp-wrap">
            <h2 className="lp-h2">From a spreadsheet to a retention plan in three steps</h2>
            <ol className="lp-steps">
              {STEPS.map((s, i) => (
                <li key={s.title} className="lp-step">
                  <div className="lp-step-top"><span className="lp-step-num">{i + 1}</span><s.icon size={18} /></div>
                  <h3 className="lp-h3">{s.title}</h3>
                  <p className="lp-text">{s.text}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section id="features" className="lp-wrap lp-section">
          <h2 className="lp-h2">What you get</h2>
          <div className="lp-features">
            {FEATURES.map(f => (
              <div key={f.title} className="lp-feature">
                <span className="lp-feature-icon"><f.icon size={18} /></span>
                <h3 className="lp-h3">{f.title}</h3>
                <p className="lp-text">{f.text}</p>
              </div>
            ))}
          </div>
        </section>

        <section className="lp-wrap lp-cta">
          <div>
            <h2 className="lp-h2" style={{ margin: 0 }}>Ready to look at your customers?</h2>
            <p className="lp-text" style={{ marginTop: 8 }}>A trained example dataset is included, so every screen works as soon as you sign in.</p>
          </div>
          <button className="lp-btn lp-btn-primary lp-btn-lg" onClick={onEnter}>{enterLabel}<ArrowRight size={16} /></button>
        </section>
      </main>

      <footer className="lp-footer">
        <div className="lp-wrap lp-footer-row">
          <span>Cuvio · Capstone project, Bahçeşehir University, 2026</span>
          <span>Cem Yıldız · Ezgi Karadeniz · Gönül Beyza Akbaş</span>
        </div>
      </footer>
    </div>
  );
}
