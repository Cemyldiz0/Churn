// Form seçenekleri. Kaynak: ml/src/config.py ve veri setindeki kategoriler.
export const PROVINCES = ['California', 'Colorado', 'Florida', 'Georgia', 'Illinois', 'New York', 'Texas', 'Washington'];
export const OCCUPATIONS = ['Doctor', 'Engineer', 'Salesperson', 'Teacher', 'Technician'];
export const PACKAGES = ['Basic 5GB', 'Social 8GB', 'Standard 10GB', 'Youth 15GB', 'Family 20GB', 'Premium 50GB', 'Unlimited Data', 'Business 100GB'];
export const CLV_SEGMENTS = ['Costly Customer', 'Basic', 'Silver', 'Gold', 'Platinum', 'VIP'];
export const DEVICE_TYPES = ['Type 0', 'Type 1', 'Type 2', 'Type 3'];
export const PEAK_HOURS = ['Night', 'Morning', 'Afternoon', 'Evening'];
export const SERVICES = ['Voice', 'SMS', 'Data', 'Streaming', 'Social'];

// Tekil tahmin formunun varsayılanı (backend şemasındaki medyanlarla aynı)
export const DEFAULT_CUSTOMER = {
  customer_type: 0, ind_customer_type: 0, province: 'New York', occupation: 'Technician', age: 38,
  package: 'Standard 10GB', internet_speed_rate: 2, product_family: 0, contract_type: 0, commitment_lvl: 0,
  last_month_internet_exceeding: 0, roaming_lvl: 10, add_on: 3, cs_calls_lvl: 2, satisfaction_lvl: 2,
  call_center_interaction: 0, complain_lvl: 6, customer_device_health: 0, device_type: 2,
  average_monthly_data_usage_gb: 0.0, peak_usage_hour: 2, most_used_service: 2, next_best_offer: 'Family 20GB',
  monetary: 0.0, frequency: 1, recency: 78, T: 310, clv_segment: 'Silver',
};
