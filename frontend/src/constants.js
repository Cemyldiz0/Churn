// Arayüz sabitleri. Veri setine özgü HİÇBİR ad (segment, kolon, paket) burada yok:
// backend her veri seti için değer KADEMESİNİ (tier) ve hangi modüllerin anlamlı olduğunu (/api/health) bildirir.

// Değer kademesi -> renk. Kademeler backend'deki ValueTiers ile aynıdır (cuvio/core/constants.py).
export const TIER_COLORS = {
  top: '#8A5A83', high: '#1E5F74', upper_mid: '#C98A1B', lower_mid: '#6F776F',
  low: '#C96A2B', unprofitable: '#C8442F', '*': '#9AA19A',
};

// Davranışsal küme adları (backend: Clusterer, churn oranına göre sıralı) -> renk.
export const CLUSTER_COLORS = { 'At-Risk': '#C8442F', Watch: '#C98A1B', Stable: '#1E5F74', Loyal: '#3E8E63', Core: '#8A5A83', Niche: '#6F776F' };

// Risk seviyeleri (backend: RiskLevels). Sınırlar /api/health -> risk_bands ile gelir; bunlar yalnızca yedek değerdir.
export const DEFAULT_RISK_BANDS = { high: 0.6, medium: 0.3 };

// Deney setlerinin okunur adları (backend: Experiments).
export const EXPERIMENT_LABELS = {
  core: 'Core (no derived value columns)', with_derived: 'Core + derived columns', behavioral: 'Behavioural (no spending)',
};

// Bir sayfanın görünmesi için gereken modül bayrakları (/api/health -> modules). Bayraklardan biri doğruysa sayfa görünür.
export const PAGE_REQUIRES = {
  explainability: ['explain'],
  segmentation: ['clusters', 'value'],
};

export const UPLOAD_ACCEPT = '.xlsx,.xls,.csv';

// Menü grupları: kullanıcının iş akışı sırasıyla.
export const PAGE_GROUPS = [
  { id: 'prepare', label: '1 · Prepare data' },
  { id: 'understand', label: '2 · Understand churn' },
  { id: 'act', label: '3 · Take action' },
  { id: 'system', label: 'System' },
];

// Her sayfanın başındaki yönlendirme: bu sayfa ne işe yarar, burada ne yapılır, sonra nereye gidilir.
export const PAGE_GUIDE = {
  datasets: {
    purpose: 'Bring your customer table in. Everything else in Cuvio works on the dataset you activate here.',
    steps: ['Upload an Excel or CSV file with one row per customer and a column that says who left.',
            'Open “Review columns” to check what Cuvio understood, then approve.',
            'Press Train. When it finishes, the dataset becomes the active one.'],
    next: { page: 'review', label: 'Review columns' },
  },
  review: {
    purpose: 'Cuvio guessed what each column means. You have the final say before a model is trained.',
    steps: ['Scan the rows marked low confidence first; fix the role or meaning if it is wrong.',
            'Switch off columns that should not influence the prediction (e.g. anything known only after the customer left).',
            'Approve, then go back to Datasets and train.'],
    next: { page: 'datasets', label: 'Back to Datasets' },
  },
  columns: {
    purpose: 'One chart per column: see which customer attributes go together with churn before trusting any model.',
    steps: ['Sort by strongest signal to see what separates leavers from stayers.',
            'Look for surprises: a column that predicts churn almost perfectly usually leaks the answer.',
            'Note the two or three drivers you want the retention team to act on.'],
    next: { page: 'dashboard', label: 'Overview' },
  },
  dashboard: {
    purpose: 'The daily picture: how many of your current customers are at risk and where the risk sits. Customers who already left are not counted.',
    steps: ['Read the high-risk count and the value at risk; that is the size of the problem.',
            'Compare segments, then work through the “Contact first” list.',
            'Upload a fresh customer list on “Score a list” whenever you want this page to reflect today.'],
    next: { page: 'retention', label: 'Retention plan' },
  },
  explainability: {
    purpose: 'Why customers leave: the factors that push the churn score up or down, overall and per segment.',
    steps: ['Start with the overall drivers; red pushes risk up, blue pulls it down.',
            'Switch segment to see whether high-value customers leave for different reasons.',
            'Turn the top drivers into campaign ideas; drivers you cannot influence (age, region) are for targeting only.'],
    next: { page: 'segmentation', label: 'Segments' },
  },
  segmentation: {
    purpose: 'Groups of customers who behave alike, so one message does not have to fit everyone.',
    steps: ['Read each group’s card: size, churn rate and what makes it different.',
            'Pick the group with high churn and enough customers to be worth a campaign.',
            'Take that group to the retention plan to see the recommended action and cost.'],
    next: { page: 'retention', label: 'Retention plan' },
  },
  single: {
    purpose: 'For a call-centre agent or account manager: score one customer and see what to offer.',
    steps: ['Fill in what you know; anything left empty uses a typical value.',
            'Read the risk level and the three reasons behind it.',
            'Use the recommended action; change a field to test “what if we fix this?”.'],
    next: { page: 'batch', label: 'Score a list' },
  },
  batch: {
    purpose: 'Score a whole customer list at once and hand the riskiest customers to the campaign team.',
    steps: ['Upload a file with the same columns as the active dataset.',
            'Filter to high risk and check the top rows look sensible.',
            'Open a customer or select a group for advice, then save the results to your computer. Tick “Show this list on Overview, Segments and Retention plan” when those pages should switch to this list.'],
    next: { page: 'retention', label: 'Retention plan' },
  },
  retention: {
    purpose: 'Who to contact, with what offer, and what it is expected to cost and save.',
    steps: ['Work from the top of the table: rows are ranked by expected value saved.',
            'Check the unit cost and uplift figures; they are placeholders until your team enters real ones.',
            'Use the simulator to test how much an improvement (fewer complaints, higher satisfaction) lowers risk.'],
    next: { page: 'batch', label: 'Score a list' },
  },
  performance: {
    purpose: 'How far the predictions can be trusted, measured on customers the model never saw.',
    steps: ['Start with the capacity slider: how many leavers you reach for the number of customers you can contact.',
            'ROC-AUC near 0.5 means guessing; above 0.8 is useful; near 1.0 deserves suspicion of leakage.',
            'Compare the two saved models: “behavioural” shows what can be learned without spending data.'],
    next: { page: 'admin', label: 'Settings' },
  },
  admin: {
    purpose: 'Decide how cautious the alerts should be and which model is in use.',
    steps: ['Enter what a wasted offer costs and what a lost customer costs.',
            'Apply the suggested alert threshold, or set your own.',
            'Switch the active model if you want predictions that ignore spending.'],
    next: { page: 'dashboard', label: 'Overview' },
  },
};
