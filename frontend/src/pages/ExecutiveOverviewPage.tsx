import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  DollarSign,
  Info,
  ShieldAlert,
  Target,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { KpiCard } from '../components/KpiCard';
import type { ExecutiveSummary, FraudPatternsResponse } from '../types/fraud';

interface Props {
  summary: ExecutiveSummary;
  patterns: FraudPatternsResponse;
}

const RISK_COLORS: Record<string, string> = {
  Low: '#059669',
  Medium: '#D97706',
  High: '#EA580C',
  Critical: '#DC2626',
};

export function ExecutiveOverviewPage({ summary, patterns }: Props) {
  const legitVsFraudData = [
    { name: 'Legitimate (0)', count: summary.legitimate_transactions, color: '#059669' },
    { name: 'Fraud (1)', count: summary.fraud_transactions, color: '#DC2626' },
  ];

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          title="Total Transactions"
          value={summary.total_transactions.toLocaleString()}
          subtitle={`Avg $${summary.avg_amount.toLocaleString()} • Max $${summary.max_amount.toLocaleString()}`}
          accent="navy"
          icon={<Activity className="h-4 w-4" />}
        />
        <KpiCard
          title="Fraud Transactions"
          value={summary.fraud_transactions.toLocaleString()}
          subtitle={`Fraud Rate: ${summary.fraud_rate_pct.toFixed(4)}%`}
          accent="red"
          icon={<AlertTriangle className="h-4 w-4 text-red-600" />}
        />
        <KpiCard
          title="Flagged Transactions"
          value={summary.flagged_transactions.toLocaleString()}
          subtitle={`${summary.flagged_rate_pct.toFixed(2)}% of total • Threshold ${summary.active_thresholds.flag_threshold_score}`}
          accent="amber"
          icon={<ShieldAlert className="h-4 w-4 text-amber-600" />}
        />
        <KpiCard
          title="High & Critical Risk"
          value={(summary.high_risk_transactions + summary.critical_risk_transactions).toLocaleString()}
          subtitle={`High: ${summary.high_risk_transactions.toLocaleString()} • Critical: ${summary.critical_risk_transactions.toLocaleString()}`}
          accent="red"
          icon={<DollarSign className="h-4 w-4 text-orange-600" />}
        />
        <KpiCard
          title="Precision"
          value={`${summary.metrics.precision.toFixed(2)}%`}
          subtitle={`TP ${summary.metrics.true_positives} / (TP + FP ${summary.metrics.false_positives})`}
          accent="emerald"
          icon={<Target className="h-4 w-4 text-emerald-600" />}
        />
        <KpiCard
          title="Recall (Detection Rate)"
          value={`${summary.metrics.recall.toFixed(2)}%`}
          subtitle={`Captured ${summary.metrics.true_positives} of ${summary.fraud_transactions} fraud cases`}
          accent="navy"
          icon={<CheckCircle2 className="h-4 w-4 text-navy-700" />}
        />
        <KpiCard
          title="F1 Score"
          value={`${summary.metrics.f1_score.toFixed(2)}%`}
          subtitle="Harmonic mean of Precision & Recall"
          accent="navy"
        />
        <KpiCard
          title="Fraud Rate"
          value={`${summary.fraud_rate_pct.toFixed(4)}%`}
          subtitle={`FPR: ${summary.metrics.false_positive_rate.toFixed(3)}%`}
          accent="slate"
        />
      </div>

      {/* Automated Insights Summary */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex items-center gap-2 border-b border-slate-100 pb-3">
          <Info className="h-4 w-4 text-navy-700" />
          <h2 className="text-sm font-bold uppercase tracking-wider text-slate-800">
            Automated Analytical Insights Summary
          </h2>
        </div>
        <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
          {[
            ['Transaction Volume Insight', summary.insights.transaction_volume_insight],
            ['Fraud Pattern Insight', summary.insights.fraud_pattern_insight],
            ['Time-Based Insight', summary.insights.time_based_insight],
            ['Amount-Based Insight', summary.insights.amount_based_insight],
            ['Rule Performance Insight', summary.insights.rule_performance_insight],
            ['Data Quality Insight', summary.insights.data_quality_insight],
          ].map(([label, text]) => (
            <div key={label} className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5">
              <p className="text-xs font-bold uppercase tracking-wide text-navy-700">{label}</p>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-700">{text}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Charts Row 1 */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900">Fraud & Flagged Alerts by Hour</h3>
          <p className="text-xs text-slate-500">Hourly distribution showing actual fraud vs rule-flagged volume</p>
          <div className="mt-4 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={patterns.fraud_by_hour}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="hour" tick={{ fontSize: 11 }} tickFormatter={(h) => `${h}h`} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Line type="monotone" dataKey="fraud_count" name="Actual Fraud" stroke="#DC2626" strokeWidth={2.5} dot={{ r: 3 }} />
                <Line type="monotone" dataKey="flagged_count" name="Rule Flagged" stroke="#EA580C" strokeWidth={2} strokeDasharray="4 2" dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900">Rule Trigger Frequency</h3>
          <p className="text-xs text-slate-500">Total triggers vs confirmed true-positive fraud captures per rule</p>
          <div className="mt-4 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={patterns.rule_frequency} layout="vertical" margin={{ left: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="rule_name" width={140} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="trigger_count" name="Total Triggers" fill="#1E3A5F" radius={[0, 4, 4, 0]} />
                <Bar dataKey="true_positives" name="True Positives" fill="#DC2626" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Charts Row 2 */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900">Fraud vs Legitimate Class Balance</h3>
          <p className="text-xs text-slate-500">Severe class imbalance ({summary.fraud_rate_pct.toFixed(4)}% fraud)</p>
          <div className="mt-4 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={legitVsFraudData} dataKey="count" nameKey="name" cx="50%" cy="50%" innerRadius={52} outerRadius={84} paddingAngle={2}>
                  {legitVsFraudData.map((entry) => (
                    <Cell key={entry.name} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip formatter={(v: number) => v.toLocaleString()} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900">Transaction Amount Distribution</h3>
          <p className="text-xs text-slate-500">Transaction volume and fraud count across amount tiers</p>
          <div className="mt-4 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={patterns.fraud_by_amount_range}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="amount_range" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="total_transactions" name="Total Tx" fill="#334155" radius={[4, 4, 0, 0]} />
                <Bar dataKey="fraud_count" name="Fraud Tx" fill="#DC2626" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900">Risk Level Distribution</h3>
          <p className="text-xs text-slate-500">Classification of transactions by composite risk score</p>
          <div className="mt-4 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={patterns.risk_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="risk_level" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="total_transactions" name="Transactions" radius={[4, 4, 0, 0]}>
                  {patterns.risk_distribution.map((entry) => (
                    <Cell key={entry.risk_level} fill={RISK_COLORS[entry.risk_level] || '#1E3A5F'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
