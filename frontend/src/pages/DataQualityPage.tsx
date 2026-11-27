import { CheckCircle2, Download, FileSpreadsheet, ShieldCheck, AlertTriangle } from 'lucide-react';
import { useEffect, useState } from 'react';
import { KpiCard } from '../components/KpiCard';
import { ErrorState, LoadingState } from '../components/LoadingState';
import { api } from '../services/api';
import type { DataQualityReport } from '../types/fraud';

const STATUS_BADGE: Record<DataQualityReport['status'], string> = {
  PASS: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  WARNING: 'bg-amber-50 text-amber-800 border-amber-200',
  FAIL: 'bg-red-50 text-red-700 border-red-200',
};

export function DataQualityPage({ datasetVersion }: { datasetVersion: string }) {
  const [report, setReport] = useState<DataQualityReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      setReport(await api.getDataQuality());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load data quality report.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, [datasetVersion]);

  if (loading) return <LoadingState message="Loading data quality audit report..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!report) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div>
          <div className="flex items-center gap-3">
            <h2 className="text-base font-bold text-slate-900">Dataset Quality Audit: {report.dataset_name}</h2>
            <span className={`rounded-full border px-3 py-0.5 text-xs font-bold ${STATUS_BADGE[report.status]}`}>
              {report.status}
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Batch ID: <span className="font-mono">{report.batch_id}</span> • Columns: {report.column_count} • Time Span:{' '}
            {report.time_range_seconds}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <a
            href={api.getExportUrl('cleaned')}
            download
            className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Download className="h-3.5 w-3.5" /> Cleaned Dataset CSV
          </a>
          <a
            href={api.getExportUrl('powerbi')}
            download
            className="inline-flex items-center gap-1.5 rounded-md bg-navy-700 px-3.5 py-2 text-xs font-semibold text-white hover:bg-navy-800"
          >
            <FileSpreadsheet className="h-3.5 w-3.5" /> Power BI Export CSV
          </a>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <KpiCard title="Rows Before Cleaning" value={report.rows_before_cleaning.toLocaleString()} accent="navy" />
        <KpiCard title="Rows After Cleaning" value={report.rows_after_cleaning.toLocaleString()} accent="emerald" />
        <KpiCard title="Duplicate Rows Removed" value={report.duplicate_rows.toLocaleString()} accent="amber" />
        <KpiCard
          title="Invalid / Missing"
          value={(report.missing_values + report.invalid_amounts + report.invalid_labels).toLocaleString()}
          subtitle={`Missing: ${report.missing_values} • Bad Amt: ${report.invalid_amounts} • Bad Label: ${report.invalid_labels}`}
          accent="red"
        />
      </div>

      {report.warnings.length > 0 && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
          <div className="flex items-center gap-2 font-bold">
            <AlertTriangle className="h-4 w-4 text-amber-600" />
            Data Quality Notices
          </div>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            {report.warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-navy-700" />
            <h3 className="text-sm font-bold text-slate-900">Data Quality Checks Summary</h3>
          </div>
          <div className="mt-4 overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
              <thead className="bg-slate-50 font-semibold text-slate-600">
                <tr>
                  <th className="px-3 py-2">Check</th>
                  <th className="px-3 py-2">Result</th>
                  <th className="px-3 py-2">Explanation</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {report.checks.map((item) => (
                  <tr key={item.check}>
                    <td className="px-3 py-2.5 font-semibold text-slate-800">{item.check}</td>
                    <td className="px-3 py-2.5 font-mono font-bold text-slate-900">
                      {typeof item.result === 'number' ? item.result.toLocaleString() : item.result}
                    </td>
                    <td className="px-3 py-2.5 text-slate-600">{item.detail}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900">Cleaning Pipeline Audit Log</h3>
          <p className="text-xs text-slate-500">Every transformation performed on the raw dataset is logged below</p>
          <ul className="mt-4 space-y-2.5">
            {report.cleaning_operations.map((op, idx) => (
              <li key={idx} className="flex items-start gap-2.5 rounded-lg border border-slate-100 bg-slate-50 p-3 text-xs text-slate-700">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                <span>{op}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
