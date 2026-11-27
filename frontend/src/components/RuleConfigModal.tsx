import { SlidersHorizontal, X } from 'lucide-react';
import { useState } from 'react';
import type { ExecutiveSummary, RuleWeightsConfig } from '../types/fraud';

interface RuleConfigModalProps {
  open: boolean;
  summary: ExecutiveSummary;
  submitting: boolean;
  onClose: () => void;
  onApply: (payload: {
    weights: RuleWeightsConfig;
    flag_threshold_score: number;
    midnight_start_hour: number;
    midnight_end_hour: number;
    velocity_window_seconds: number;
    velocity_min_count: number;
  }) => Promise<void>;
}

export function RuleConfigModal({ open, summary, submitting, onClose, onApply }: RuleConfigModalProps) {
  const [weights, setWeights] = useState<RuleWeightsConfig>(summary.active_thresholds.weights);
  const [flagThreshold, setFlagThreshold] = useState<number>(summary.active_thresholds.flag_threshold_score);
  const [midnightStart, setMidnightStart] = useState<number>(summary.active_thresholds.midnight_start_hour);
  const [midnightEnd, setMidnightEnd] = useState<number>(summary.active_thresholds.midnight_end_hour);
  const [velWin, setVelWin] = useState<number>(summary.active_thresholds.velocity_window_seconds);
  const [velMin, setVelMin] = useState<number>(summary.active_thresholds.velocity_min_count);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4" onClick={onClose}>
      <div
        className="w-full max-w-lg rounded-xl border border-slate-200 bg-white p-6 shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-slate-200 pb-3">
          <div className="flex items-center gap-2">
            <SlidersHorizontal className="h-5 w-5 text-navy-700" />
            <h2 className="text-base font-bold text-slate-900">Configure Fraud Rule Engine</h2>
          </div>
          <button onClick={onClose} className="rounded p-1 text-slate-500 hover:bg-slate-100">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="mt-4 space-y-4 text-sm">
          <div>
            <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">Rule Weights</p>
            <div className="grid grid-cols-2 gap-3">
              {(
                [
                  ['high_amount', 'High Amount'],
                  ['velocity', 'Velocity Anomaly'],
                  ['midnight', 'Midnight Window'],
                  ['duplicate', 'Duplicate Pattern'],
                  ['outlier', 'Statistical Outlier'],
                ] as const
              ).map(([key, label]) => (
                <label key={key} className="flex flex-col gap-1 text-xs font-medium text-slate-700">
                  {label}
                  <input
                    type="number"
                    min={0}
                    max={100}
                    value={weights[key]}
                    onChange={(e) => setWeights({ ...weights, [key]: Number(e.target.value) })}
                    className="rounded-md border border-slate-300 px-2.5 py-1.5 text-sm text-slate-900"
                  />
                </label>
              ))}
              <label className="flex flex-col gap-1 text-xs font-medium text-slate-700">
                Flag Score Threshold
                <input
                  type="number"
                  min={5}
                  max={150}
                  value={flagThreshold}
                  onChange={(e) => setFlagThreshold(Number(e.target.value))}
                  className="rounded-md border border-slate-300 px-2.5 py-1.5 text-sm text-slate-900"
                />
              </label>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 border-t border-slate-200 pt-3">
            <label className="flex flex-col gap-1 text-xs font-medium text-slate-700">
              Midnight Start Hour (0–23)
              <input
                type="number"
                min={0}
                max={23}
                value={midnightStart}
                onChange={(e) => setMidnightStart(Number(e.target.value))}
                className="rounded-md border border-slate-300 px-2.5 py-1.5 text-sm text-slate-900"
              />
            </label>
            <label className="flex flex-col gap-1 text-xs font-medium text-slate-700">
              Midnight End Hour (0–23)
              <input
                type="number"
                min={0}
                max={23}
                value={midnightEnd}
                onChange={(e) => setMidnightEnd(Number(e.target.value))}
                className="rounded-md border border-slate-300 px-2.5 py-1.5 text-sm text-slate-900"
              />
            </label>
            <label className="flex flex-col gap-1 text-xs font-medium text-slate-700">
              Velocity Window (sec)
              <input
                type="number"
                min={30}
                max={3600}
                value={velWin}
                onChange={(e) => setVelWin(Number(e.target.value))}
                className="rounded-md border border-slate-300 px-2.5 py-1.5 text-sm text-slate-900"
              />
            </label>
            <label className="flex flex-col gap-1 text-xs font-medium text-slate-700">
              Min Tx in Velocity Window
              <input
                type="number"
                min={2}
                max={30}
                value={velMin}
                onChange={(e) => setVelMin(Number(e.target.value))}
                className="rounded-md border border-slate-300 px-2.5 py-1.5 text-sm text-slate-900"
              />
            </label>
          </div>
        </div>

        <div className="mt-6 flex justify-end gap-2 border-t border-slate-200 pt-4">
          <button
            onClick={onClose}
            className="rounded-md border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            Cancel
          </button>
          <button
            disabled={submitting}
            onClick={() =>
              onApply({
                weights,
                flag_threshold_score: flagThreshold,
                midnight_start_hour: midnightStart,
                midnight_end_hour: midnightEnd,
                velocity_window_seconds: velWin,
                velocity_min_count: velMin,
              })
            }
            className="rounded-md bg-navy-700 px-4 py-2 text-xs font-semibold text-white hover:bg-navy-800 disabled:opacity-50"
          >
            {submitting ? 'Recomputing...' : 'Apply & Re-Evaluate'}
          </button>
        </div>
      </div>
    </div>
  );
}
