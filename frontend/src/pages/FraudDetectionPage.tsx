import { ArrowUpDown, ChevronLeft, ChevronRight, Eye, Search } from 'lucide-react';
import { useEffect, useState } from 'react';
import { ErrorState, LoadingState } from '../components/LoadingState';
import { RiskBadge, StatusPill } from '../components/RiskBadge';
import { TransactionDetailModal } from '../components/TransactionDetailModal';
import { api } from '../services/api';
import type { PaginatedTransactions, TransactionDetail } from '../types/fraud';

export function FraudDetectionPage({ datasetVersion }: { datasetVersion: string }) {
  const [data, setData] = useState<PaginatedTransactions | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState('');
  const [fraudLabel, setFraudLabel] = useState('All');
  const [fraudFlag, setFraudFlag] = useState('All');
  const [riskLevel, setRiskLevel] = useState('All');
  const [hour, setHour] = useState('All');
  const [rule, setRule] = useState('All');
  const [minAmount, setMinAmount] = useState('');
  const [maxAmount, setMaxAmount] = useState('');
  const [sortBy, setSortBy] = useState('risk_score');
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc');
  const [page, setPage] = useState(1);

  const [selectedDetail, setSelectedDetail] = useState<TransactionDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const fetchTransactions = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getTransactions({
        search: search || undefined,
        fraud_label: fraudLabel !== 'All' ? Number(fraudLabel) : undefined,
        fraud_flag: fraudFlag !== 'All' ? Number(fraudFlag) : undefined,
        risk_level: riskLevel,
        hour: hour !== 'All' ? Number(hour) : undefined,
        rule,
        min_amount: minAmount !== '' ? Number(minAmount) : undefined,
        max_amount: maxAmount !== '' ? Number(maxAmount) : undefined,
        sort_by: sortBy,
        sort_dir: sortDir,
        page,
        page_size: 20,
      });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load transactions.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void fetchTransactions();
  }, [datasetVersion, fraudLabel, fraudFlag, riskLevel, hour, rule, sortBy, sortDir, page]);

  const handleSort = (column: string) => {
    if (sortBy === column) {
      setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(column);
      setSortDir('desc');
    }
    setPage(1);
  };

  const openDetail = async (id: number) => {
    setDetailLoading(true);
    try {
      const res = await api.getTransactionDetail(id);
      setSelectedDetail(res);
    } catch {
      // handled silently
    } finally {
      setDetailLoading(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="relative">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              placeholder="Search ID, rule, or time bucket..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  setPage(1);
                  void fetchTransactions();
                }
              }}
              className="w-full rounded-md border border-slate-300 py-1.5 pl-9 pr-3 text-sm focus:border-navy-700 focus:outline-none"
            />
          </div>

          <select
            value={fraudLabel}
            onChange={(e) => {
              setFraudLabel(e.target.value);
              setPage(1);
            }}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          >
            <option value="All">Actual Label: All</option>
            <option value="1">Actual: Fraud (1)</option>
            <option value="0">Actual: Legitimate (0)</option>
          </select>

          <select
            value={fraudFlag}
            onChange={(e) => {
              setFraudFlag(e.target.value);
              setPage(1);
            }}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          >
            <option value="All">Predicted Flag: All</option>
            <option value="1">Flagged (1)</option>
            <option value="0">Not Flagged (0)</option>
          </select>

          <select
            value={riskLevel}
            onChange={(e) => {
              setRiskLevel(e.target.value);
              setPage(1);
            }}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          >
            <option value="All">Risk Level: All</option>
            <option value="Critical">Critical</option>
            <option value="High">High</option>
            <option value="Medium">Medium</option>
            <option value="Low">Low</option>
          </select>

          <select
            value={rule}
            onChange={(e) => {
              setRule(e.target.value);
              setPage(1);
            }}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          >
            <option value="All">Triggered Rule: Any</option>
            <option value="high_amount">High Value Transaction</option>
            <option value="velocity">Velocity Anomaly</option>
            <option value="midnight">Midnight / Unusual Time</option>
            <option value="duplicate">Duplicate / Suspicious</option>
            <option value="outlier">Statistical Outlier</option>
          </select>

          <select
            value={hour}
            onChange={(e) => {
              setHour(e.target.value);
              setPage(1);
            }}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          >
            <option value="All">Hour: All (0–23)</option>
            {Array.from({ length: 24 }, (_, h) => (
              <option key={h} value={String(h)}>
                {String(h).padStart(2, '0')}:00 – {String(h).padStart(2, '0')}:59
              </option>
            ))}
          </select>

          <div className="flex gap-2">
            <input
              type="number"
              min="0"
              placeholder="Min $"
              value={minAmount}
              onChange={(e) => setMinAmount(e.target.value)}
              className="w-1/2 rounded-md border border-slate-300 px-2.5 py-1.5 text-sm"
            />
            <input
              type="number"
              min="0"
              placeholder="Max $"
              value={maxAmount}
              onChange={(e) => setMaxAmount(e.target.value)}
              className="w-1/2 rounded-md border border-slate-300 px-2.5 py-1.5 text-sm"
            />
          </div>

          <button
            onClick={() => {
              setPage(1);
              void fetchTransactions();
            }}
            className="rounded-md bg-navy-700 px-4 py-1.5 text-sm font-semibold text-white hover:bg-navy-800"
          >
            Apply Search & Range
          </button>
        </div>
      </div>

      {loading ? (
        <LoadingState message="Querying filtered transactions..." />
      ) : error ? (
        <ErrorState message={error} onRetry={fetchTransactions} />
      ) : data && data.items.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          No transactions match the selected filters.
        </div>
      ) : (
        data && (
          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                <thead className="bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-600">
                  <tr>
                    {[
                      ['transaction_id', 'Tx ID'],
                      ['tx_time_seconds', 'Timestamp'],
                      ['amount', 'Amount'],
                      ['fraud_label', 'Actual'],
                      ['fraud_flag', 'Predicted'],
                      ['risk_score', 'Risk Score'],
                    ].map(([col, label]) => (
                      <th key={col} className="px-4 py-3">
                        <button
                          onClick={() => handleSort(col)}
                          className="inline-flex items-center gap-1 hover:text-slate-900"
                        >
                          {label}
                          <ArrowUpDown className="h-3 w-3" />
                        </button>
                      </th>
                    ))}
                    <th className="px-4 py-3">Risk Level</th>
                    <th className="px-4 py-3">Triggered Rules</th>
                    <th className="px-4 py-3 text-right">Inspect</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.items.map((row) => (
                    <tr
                      key={row.transaction_id}
                      onClick={() => void openDetail(row.transaction_id)}
                      className="cursor-pointer transition-colors hover:bg-slate-50"
                    >
                      <td className="px-4 py-3 font-mono font-semibold text-slate-900">#{row.transaction_id}</td>
                      <td className="px-4 py-3 text-slate-600">
                        <div>{row.tx_timestamp_iso.replace('T', ' ')}</div>
                        <div className="text-[10px] text-slate-400">{row.time_bucket}</div>
                      </td>
                      <td className="px-4 py-3 font-semibold text-slate-900 tabular-nums">
                        ${row.amount.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                      </td>
                      <td className="px-4 py-3">
                        <StatusPill positive={row.fraud_label === 1} positiveLabel="Fraud" negativeLabel="Legit" />
                      </td>
                      <td className="px-4 py-3">
                        <StatusPill
                          positive={row.fraud_flag === 1}
                          positiveLabel="Flagged"
                          negativeLabel="Clear"
                        />
                      </td>
                      <td className="px-4 py-3 font-bold text-slate-900 tabular-nums">{row.risk_score}</td>
                      <td className="px-4 py-3">
                        <RiskBadge level={row.risk_level} />
                      </td>
                      <td className="px-4 py-3 max-w-xs">
                        {row.triggered_rules.length > 0 ? (
                          <div className="flex flex-wrap gap-1">
                            {row.triggered_rules.map((r) => (
                              <span
                                key={r}
                                className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-700"
                              >
                                {r}
                              </span>
                            ))}
                          </div>
                        ) : (
                          <span className="text-slate-400">None</span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            void openDetail(row.transaction_id);
                          }}
                          className="inline-flex items-center gap-1 rounded border border-slate-200 px-2 py-1 text-[11px] font-semibold text-navy-700 hover:bg-slate-100"
                        >
                          <Eye className="h-3 w-3" /> Details
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="flex items-center justify-between border-t border-slate-200 bg-slate-50 px-4 py-3 text-xs text-slate-600">
              <span>
                Showing page <strong>{data.page}</strong> of <strong>{data.total_pages}</strong> (
                {data.total.toLocaleString()} matching records)
              </span>
              <div className="flex items-center gap-2">
                <button
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2.5 py-1 font-medium disabled:opacity-40"
                >
                  <ChevronLeft className="h-3.5 w-3.5" /> Prev
                </button>
                <button
                  disabled={page >= data.total_pages}
                  onClick={() => setPage((p) => Math.min(data.total_pages, p + 1))}
                  className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2.5 py-1 font-medium disabled:opacity-40"
                >
                  Next <ChevronRight className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          </div>
        )
      )}

      <TransactionDetailModal
        detail={selectedDetail}
        loading={detailLoading}
        onClose={() => setSelectedDetail(null)}
      />
    </div>
  );
}
