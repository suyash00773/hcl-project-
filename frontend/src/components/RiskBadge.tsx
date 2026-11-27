import type { RiskLevel } from '../types/fraud';

const RISK_STYLES: Record<RiskLevel, string> = {
  Low: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  Medium: 'bg-amber-50 text-amber-800 border-amber-200',
  High: 'bg-orange-50 text-orange-800 border-orange-200',
  Critical: 'bg-red-50 text-red-700 border-red-200',
};

export function RiskBadge({ level }: { level: RiskLevel }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${RISK_STYLES[level]}`}
    >
      {level}
    </span>
  );
}

export function StatusPill({
  positive,
  positiveLabel,
  negativeLabel,
  invertColors = false,
}: {
  positive: boolean;
  positiveLabel: string;
  negativeLabel: string;
  invertColors?: boolean;
}) {
  const isAlert = invertColors ? !positive : positive;
  const cls = isAlert
    ? 'bg-red-50 text-red-700 border-red-200'
    : 'bg-emerald-50 text-emerald-700 border-emerald-200';
  return (
    <span className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium ${cls}`}>
      {positive ? positiveLabel : negativeLabel}
    </span>
  );
}
