import { useEffect, useState } from 'react';
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { KpiCard } from '../components/KpiCard';
import { ErrorState, LoadingState } from '../components/LoadingState';
import { api } from '../services/api';
import type { RulePerformanceResponse } from '../types/fraud';

export function RulePerformancePage({ datasetVersion }: { datasetVersion: string }) {
  const [data, setData] = useState<RulePerformanceResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await api.getRulePerformance());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load rule performance.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, [datasetVersion]);

  if (loading) return <LoadingState message="Evaluating confusion matrix and rule precision..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!data) return null;

  const { metrics, rules } = data;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-5">
        <KpiCard title="Precision" value={`${metrics.precision.toFixed(2)}%`} accent="emerald" />
        <KpiCard title="Recall" value={`${metrics.recall.toFixed(2)}%`} accent="navy" />
        <KpiCard title="F1 Score" value={`${metrics.f1_score.toFixed(2)}%`} accent="navy" />
        <KpiCard title="Specificity" value={`${metrics.specificity.toFixed(2)}%`} accent="slate" />
        <KpiCard title="Accuracy" value={`${metrics.accuracy.toFixed(2)}%`} accent="slate" />
      </div>

      {/* Imbalanced Data Explanation */}
      <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-4 text-xs leading-relaxed text-amber-950">
        <strong className="uppercase tracking-wider">Why Accuracy Alone Is Insufficient for Fraud Detection: </strong>
        {metrics.imbalance_note}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Confusion Matrix */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900">Confusion Matrix (Rule Engine vs Actual Class)</h3>
          <p className="text-xs text-slate-500">
            Comparing rule-based fraud flags against labelled ground-truth transactions
          </p>

          <div className="mt-5 grid grid-cols-3 gap-2 text-center text-xs">
            <div />
            <div className="rounded bg-slate-100 py-2 font-bold text-slate-700">Actual Legit (0)</div>
            <div className="rounded bg-slate-100 py-2 font-bold text-slate-700">Actual Fraud (1)</div>

            <div className="flex items-center justify-center rounded bg-slate-100 px-2 font-bold text-slate-700">
              Pred Legit (0)
            </div>
            <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-4">
              <div className="text-[11px] font-semibold uppercase text-emerald-700">True Negative (TN)</div>
              <div className="mt-1 text-2xl font-bold text-emerald-900 tabular-nums">
                {metrics.true_negatives.toLocaleString()}
              </div>
            </div>
            <div className="rounded-lg border border-orange-200 bg-orange-50 p-4">
              <div className="text-[11px] font-semibold uppercase text-orange-700">False Negative (FN)</div>
              <div className="mt-1 text-2xl font-bold text-orange-900 tabular-nums">
                {metrics.false_negatives.toLocaleString()}
              </div>
            </div>

            <div className="flex items-center justify-center rounded bg-slate-100 px-2 font-bold text-slate-700">
              Pred Fraud (1)
            </div>
            <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
              <div className="text-[11px] font-semibold uppercase text-amber-800">False Positive (FP)</div>
              <div className="mt-1 text-2xl font-bold text-amber-900 tabular-nums">
                {metrics.false_positives.toLocaleString()}
              </div>
            </div>
            <div className="rounded-lg border border-red-200 bg-red-50 p-4">
              <div className="text-[11px] font-semibold uppercase text-red-700">True Positive (TP)</div>
              <div className="mt-1 text-2xl font-bold text-red-900 tabular-nums">
                {metrics.true_positives.toLocaleString()}
              </div>
            </div>
          </div>

          <div className="mt-5 grid grid-cols-1 gap-3 border-t border-slate-100 pt-4 text-xs text-slate-600 sm:grid-cols-2">
            <div>
              <span className="font-bold text-slate-900">Precision:</span> Of all transactions flagged as fraud,{' '}
              <strong>{metrics.precision.toFixed(2)}%</strong> were actually fraud.
            </div>
            <div>
              <span className="font-bold text-slate-900">Recall:</span> Of all actual fraud transactions,{' '}
              <strong>{metrics.recall.toFixed(2)}%</strong> were successfully flagged.
            </div>
          </div>
        </div>

        {/* Per-Rule Performance */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900">Individual Fraud Rule Performance</h3>
          <p className="text-xs text-slate-500">True positives vs false positives generated by each rule</p>
          <div className="mt-4 h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={rules}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="rule_name" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="true_positives" name="True Positives" fill="#059669" radius={[4, 4, 0, 0]} />
                <Bar dataKey="false_positives" name="False Positives" fill="#EA580C" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="mt-4 overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
              <thead className="bg-slate-50 font-semibold text-slate-600">
                <tr>
                  <th className="px-3 py-2">Rule</th>
                  <th className="px-3 py-2">Triggers</th>
                  <th className="px-3 py-2">TP</th>
                  <th className="px-3 py-2">FP</th>
                  <th className="px-3 py-2">Precision</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {rules.map((r) => (
                  <tr key={r.rule_name}>
                    <td className="px-3 py-2 font-semibold text-slate-800">{r.rule_name}</td>
                    <td className="px-3 py-2 tabular-nums">{r.total_triggers.toLocaleString()}</td>
                    <td className="px-3 py-2 font-semibold text-emerald-700 tabular-nums">{r.true_positives}</td>
                    <td className="px-3 py-2 text-amber-700 tabular-nums">{r.false_positives}</td>
                    <td className="px-3 py-2 font-bold tabular-nums">{r.precision_pct.toFixed(2)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
