// Şemadan üretilen form: /api/schema/input alan listesini gruplara ayırıp uygun kontrolü çizer.
// numeric → slider (z-score ise ±σ etiketi) · ordinal → sayı · categorical → select · binary → select
import { input, label, COLORS } from '../theme';

const Field = ({ f, value, onChange }) => {
  const set = v => onChange(f.name, v);
  if (f.kind === 'categorical') return <select value={value ?? f.default} onChange={e => set(e.target.value)} style={input}>{f.options.map(o => <option key={o} value={o}>{o}</option>)}</select>;
  if (f.kind === 'binary') return <select value={value ?? f.default} onChange={e => set(+e.target.value)} style={input}>{f.options.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}</select>;
  if (f.kind === 'ordinal') return <input type="number" min={f.min} max={f.max} step={f.step} value={value ?? f.default} onChange={e => set(+e.target.value)} style={input} />;
  const v = value ?? f.default;
  return (
    <div>
      <input type="range" min={f.min} max={f.max} step={f.step} value={v} onChange={e => set(+e.target.value)} style={{ width: '100%' }} />
      <div style={{ fontSize: 11, color: COLORS.slate, textAlign: 'right' }}>{f.zscore ? `${v > 0 ? '+' : ''}${Number(v).toFixed(1)} σ vs. average` : Number(v).toFixed(2)}</div>
    </div>
  );
};

export default function DynamicForm({ fields, values, onChange, hideDerived = true, hideAction = false }) {
  const visible = fields.filter(f => !(hideDerived && f.derived) && !(hideAction && f.action));
  const groups = [...new Set(visible.map(f => f.group))];
  return (
    <>
      {groups.map(g => (
        <div key={g} style={{ marginBottom: 18 }}>
          <div style={{ fontSize: 11, fontWeight: 700, color: '#94A3B8', textTransform: 'uppercase', letterSpacing: .6, margin: '0 0 10px' }}>{g}</div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 12 }}>
            {visible.filter(f => f.group === g).map(f => (
              <div key={f.name} style={f.kind === 'numeric' ? { gridColumn: '1/-1' } : null}>
                <label style={label} title={f.name}>{f.display}{f.role ? <span style={{ color: '#CBD5E1', fontWeight: 400 }}> · {f.role}</span> : null}</label>
                <Field f={f} value={values[f.name]} onChange={onChange} />
              </div>
            ))}
          </div>
        </div>
      ))}
    </>
  );
}
