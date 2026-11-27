import type { ReactNode } from 'react';

interface KpiCardProps {
  title: string;
  value: string | number;
  subtitle?: string;
  accent?: 'navy' | 'red' | 'amber' | 'emerald' | 'slate';
  icon?: ReactNode;
}

const ACCENT_CLASSES: Record<NonNullable<KpiCardProps['accent']>, string> = {
  navy: 'border-l-4 border-l-navy-700',
  red: 'border-l-4 border-l-red-600',
  amber: 'border-l-4 border-l-amber-600',
  emerald: 'border-l-4 border-l-emerald-600',
  slate: 'border-l-4 border-l-slate-500',
};

export function KpiCard({ title, value, subtitle, accent = 'navy', icon }: KpiCardProps) {
  return (
    <div
      className={`rounded-lg border border-slate-200 bg-white p-4 shadow-sm transition-colors hover:border-slate-300 ${ACCENT_CLASSES[accent]}`}
    >
      <div className="flex items-start justify-between gap-2">
        <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">{title}</span>
        {icon && <span className="text-slate-400">{icon}</span>}
      </div>
      <div className="mt-2 text-2xl font-bold tracking-tight text-slate-900 tabular-nums">{value}</div>
      {subtitle && <p className="mt-1 text-xs text-slate-500">{subtitle}</p>}
    </div>
  );
}
