import { CheckCircle2, Clock, ShieldAlert, X, XCircle } from 'lucide-react';
import type { TransactionDetail } from '../types/fraud';
import { RiskBadge, StatusPill } from './RiskBadge';

interface TransactionDetailModalProps {
  detail: TransactionDetail | null;
  loading: boolean;
  onClose: () => void;
}

export function TransactionDetailModal({ detail, loading, onClose }: TransactionDetailModalProps) {
  if (!detail && !loading) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-end bg-slate-900/40 backdrop-blur-[1px]"
      onClick={onClose}
    >
      <div
        className="h-full w-full max-w-xl overflow-y-auto bg-white p-6 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-slate-200 pb-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Transaction Forensics
            </p>
            <h2 className="text-lg font-bold text-slate-900">
              {detail ? `Transaction #${detail.transaction_id}` : 'Loading Transaction...'}
            </h2>
          </div>
          <button
            onClick={onClose}
            className="rounded-md p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
            aria-label="Close transaction detail"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {loading || !detail ? (
          <div className="py-12 text-center text-sm text-slate-500">Loading rule breakdown...</div>
        ) : (
          <div className="mt-5 space-y-6">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
                <span className="text-xs text-slate-500">Amount</span>
                <p className="mt-1 text-lg font-bold text-slate-900 tabular-nums">
                  ${detail.amount.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                </p>
              </div>
              <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
                <span className="text-xs text-slate-500">Risk Score</span>
                <p className="mt-1 text-lg font-bold text-slate-900 tabular-nums">
                  {detail.risk_score}{' '}
                  <span className="text-xs font-normal text-slate-500">
                    / {detail.rule_breakdown.reduce((acc, r) => acc + r.weight, 0)}
                  </span>
                </p>
              </div>
              <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
                <span className="text-xs text-slate-500">Risk Level</span>
                <div className="mt-1.5">
                  <RiskBadge level={detail.risk_level} />
                </div>
              </div>
              <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
                <span className="text-xs text-slate-500">Actual Label</span>
                <div className="mt-1.5">
                  <StatusPill
                    positive={detail.fraud_label === 1}
                    positiveLabel="Fraud (1)"
                    negativeLabel="Legitimate (0)"
                  />
                </div>
              </div>
              <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
                <span className="text-xs text-slate-500">Predicted Flag</span>
                <div className="mt-1.5">
                  <StatusPill
                    positive={detail.fraud_flag === 1}
                    positiveLabel="Flagged (1)"
                    negativeLabel="Not Flagged (0)"
                  />
                </div>
              </div>
              <div className="rounded-md border border-slate-200 bg-slate-50 p-3">
                <span className="text-xs text-slate-500">Timestamp</span>
                <p className="mt-1 flex items-center gap-1 text-xs font-semibold text-slate-800">
                  <Clock className="h-3.5 w-3.5 text-slate-400" />
                  {detail.tx_timestamp_iso.replace('T', ' ')}
                </p>
              </div>
            </div>

            <div className="rounded-lg border border-slate-200 bg-slate-900 p-4 text-white">
              <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-300">
                <ShieldAlert className="h-4 w-4 text-amber-400" />
                Why was this transaction scored {detail.risk_score}?
              </div>
              <p className="mt-2 text-sm leading-relaxed text-slate-100">{detail.explanation_summary}</p>
              <div className="mt-3 flex flex-wrap gap-2 text-xs text-slate-300">
                <span className="rounded bg-slate-800 px-2 py-0.5">Bucket: {detail.time_bucket}</span>
                <span className="rounded bg-slate-800 px-2 py-0.5">
                  Cohort 5m Velocity: {detail.velocity_tx_count}
                </span>
                <span className="rounded bg-slate-800 px-2 py-0.5">
                  Outlier Score: {detail.outlier_score.toFixed(2)}
                </span>
                <span className="rounded bg-slate-800 px-2 py-0.5">
                  Cohort Key: {detail.velocity_group_key}
                </span>
              </div>
            </div>

            <div>
              <h3 className="text-sm font-semibold text-slate-900">Rule-by-Rule Attribution</h3>
              <div className="mt-3 space-y-2.5">
                {detail.rule_breakdown.map((rule) => (
                  <div
                    key={rule.rule_key}
                    className={`rounded-lg border p-3.5 ${
                      rule.triggered ? 'border-red-200 bg-red-50/50' : 'border-slate-200 bg-white'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        {rule.triggered ? (
                          <CheckCircle2 className="h-4 w-4 text-red-600" />
                        ) : (
                          <XCircle className="h-4 w-4 text-slate-300" />
                        )}
                        <span className="text-sm font-semibold text-slate-900">{rule.rule_name}</span>
                      </div>
                      <span
                        className={`text-xs font-bold tabular-nums ${
                          rule.triggered ? 'text-red-700' : 'text-slate-400'
                        }`}
                      >
                        {rule.triggered ? `+${rule.contribution}` : '+0'} pts (max {rule.weight})
                      </span>
                    </div>
                    <p className="mt-1.5 pl-6 text-xs text-slate-600">{rule.reason}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
