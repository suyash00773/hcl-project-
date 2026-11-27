export type RiskLevel = 'Low' | 'Medium' | 'High' | 'Critical';

export interface ConfusionMatrixMetrics {
  true_positives: number;
  true_negatives: number;
  false_positives: number;
  false_negatives: number;
  precision: number;
  recall: number;
  f1_score: number;
  accuracy: number;
  specificity: number;
  fraud_detection_rate: number;
  false_positive_rate: number;
  has_fraud_labels: boolean;
  imbalance_note: string;
}

export interface InsightsSummary {
  transaction_volume_insight: string;
  fraud_pattern_insight: string;
  time_based_insight: string;
  amount_based_insight: string;
  rule_performance_insight: string;
  data_quality_insight: string;
}

export interface RuleWeightsConfig {
  high_amount: number;
  velocity: number;
  midnight: number;
  duplicate: number;
  outlier: number;
}

export interface ExecutiveSummary {
  batch_id: string;
  dataset_name: string;
  db_mode: string;
  total_transactions: number;
  fraud_transactions: number;
  legitimate_transactions: number;
  fraud_rate_pct: number;
  flagged_transactions: number;
  flagged_rate_pct: number;
  high_risk_transactions: number;
  critical_risk_transactions: number;
  duplicate_suspect_count: number;
  outlier_count: number;
  avg_amount: number;
  max_amount: number;
  metrics: ConfusionMatrixMetrics;
  insights: InsightsSummary;
  active_thresholds: {
    weights: RuleWeightsConfig;
    flag_threshold_score: number;
    high_amount_threshold: number;
    velocity_window_seconds: number;
    velocity_min_count: number;
    midnight_start_hour: number;
    midnight_end_hour: number;
  };
}

export interface DataQualityCheckItem {
  check: string;
  result: number | string;
  detail: string;
}

export interface DataQualityReport {
  batch_id: string;
  dataset_name: string;
  status: 'PASS' | 'WARNING' | 'FAIL';
  rows_before_cleaning: number;
  rows_after_cleaning: number;
  duplicate_rows: number;
  missing_values: number;
  invalid_numeric_values: number;
  invalid_amounts: number;
  invalid_labels: number;
  zero_amount_rows: number;
  fraud_rows: number;
  legitimate_rows: number;
  fraud_percentage: number;
  column_count: number;
  time_range_seconds: string;
  avg_amount: number;
  max_amount: number;
  checks: DataQualityCheckItem[];
  cleaning_operations: string[];
  warnings: string[];
}

export interface TransactionItem {
  transaction_id: number;
  tx_time_seconds: number;
  tx_timestamp_iso: string;
  tx_hour: number;
  tx_minute: number;
  time_bucket: string;
  amount: number;
  fraud_label: number;
  fraud_flag: number;
  risk_score: number;
  risk_level: RiskLevel;
  rule_high_amount: number;
  rule_velocity: number;
  rule_midnight: number;
  rule_duplicate: number;
  rule_outlier: number;
  velocity_tx_count: number;
  outlier_score: number;
  is_duplicate_suspect: number;
  triggered_rules: string[];
}

export interface RuleTriggerDetail {
  rule_key: string;
  rule_name: string;
  triggered: boolean;
  weight: number;
  contribution: number;
  reason: string;
}

export interface TransactionDetail extends TransactionItem {
  batch_id: string;
  tx_day: number;
  is_midnight: number;
  is_midnight_boundary: number;
  velocity_group_key: string;
  explanation_summary: string;
  rule_breakdown: RuleTriggerDetail[];
}

export interface PaginatedTransactions {
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  items: TransactionItem[];
}

export interface FraudPatternsResponse {
  fraud_by_hour: Array<{
    hour: number;
    time_bucket: string;
    total_transactions: number;
    fraud_count: number;
    flagged_count: number;
    fraud_rate_pct: number;
    avg_amount: number;
  }>;
  fraud_by_amount_range: Array<{
    amount_range: string;
    total_transactions: number;
    fraud_count: number;
    flagged_count: number;
    fraud_rate_pct: number;
    avg_risk_score: number;
  }>;
  fraud_by_time_bucket: Array<{
    time_bucket: string;
    total_transactions: number;
    fraud_count: number;
    flagged_count: number;
    fraud_rate_pct: number;
  }>;
  risk_distribution: Array<{
    risk_level: RiskLevel;
    total_transactions: number;
    fraud_count: number;
    flagged_count: number;
    avg_amount: number;
  }>;
  rule_frequency: Array<{
    rule_name: string;
    trigger_count: number;
    true_positives: number;
  }>;
  duplicate_analysis: Array<{
    category: string;
    total_transactions: number;
    fraud_count: number;
    flagged_count: number;
    avg_amount: number;
  }>;
  outlier_analysis: Array<{
    outlier_band: string;
    total_transactions: number;
    fraud_count: number;
    flagged_count: number;
  }>;
}

export interface RulePerformanceResponse {
  metrics: ConfusionMatrixMetrics;
  rules: Array<{
    rule_name: string;
    total_triggers: number;
    true_positives: number;
    false_positives: number;
    precision_pct: number;
  }>;
  active_thresholds: ExecutiveSummary['active_thresholds'];
}

export interface SqlAnalyticsResponse {
  execution_mode: string;
  fraud_summary_view: Record<string, number>;
  hourly_fraud_stats: Array<{
    tx_hour: number;
    time_bucket: string;
    is_midnight: number;
    total_transactions: number;
    actual_fraud_count: number;
    flagged_count: number;
    fraud_rate_pct: number;
    total_amount: number;
    avg_amount: number;
    avg_risk_score: number;
  }>;
  rule_trigger_counts: Array<{
    rule_name: string;
    total_triggers: number;
    true_positives: number;
    false_positives: number;
    precision_pct: number;
  }>;
  velocity_anomalies: Array<{
    transaction_id: number;
    velocity_group_key: string;
    tx_timestamp_iso: string;
    amount: number;
    fraud_label: number;
    fraud_flag: number;
    risk_score: number;
    rolling_5min_tx_count: number;
    rolling_5min_amount: number;
    seconds_since_prev_tx: number | null;
  }>;
  top_suspicious_transactions: Array<{
    transaction_id: number;
    tx_timestamp_iso: string;
    tx_hour: number;
    amount: number;
    risk_score: number;
    risk_level: RiskLevel;
    fraud_flag: number;
    fraud_label: number;
    outlier_score: number;
    velocity_tx_count: number;
    triggered_rules_text: string;
  }>;
}

export interface UploadResponse {
  filename: string;
  rows_detected: number;
  columns_detected: number;
  preview_rows: Array<Record<string, unknown>>;
  schema_valid: boolean;
  validation_messages: string[];
  summary: ExecutiveSummary;
  data_quality: DataQualityReport;
}
