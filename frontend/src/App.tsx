import {
  Activity,
  BarChart3,
  CheckSquare,
  Database,
  FileCheck2,
  RefreshCw,
  Shield,
  SlidersHorizontal,
  Upload,
} from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { ErrorState, LoadingState } from './components/LoadingState';
import { RuleConfigModal } from './components/RuleConfigModal';
import { api } from './services/api';
import type { ExecutiveSummary, FraudPatternsResponse, RuleWeightsConfig } from './types/fraud';
import { ExecutiveOverviewPage } from './pages/ExecutiveOverviewPage';
import { FraudDetectionPage } from './pages/FraudDetectionPage';
import { FraudPatternsPage } from './pages/FraudPatternsPage';
import { RulePerformancePage } from './pages/RulePerformancePage';
import { DataQualityPage } from './pages/DataQualityPage';
import { SqlAnalyticsPage } from './pages/SqlAnalyticsPage';

type TabKey = 'overview' | 'detection' | 'patterns' | 'performance' | 'quality' | 'sql';

const NAV_ITEMS: Array<{ key: TabKey; label: string; icon: typeof Activity }> = [
  { key: 'overview', label: 'Executive Overview', icon: Activity },
  { key: 'detection', label: 'Fraud Detection', icon: Shield },
  { key: 'patterns', label: 'Fraud Patterns', icon: BarChart3 },
  { key: 'performance', label: 'Model & Rule Performance', icon: CheckSquare },
  { key: 'quality', label: 'Data Quality', icon: FileCheck2 },
  { key: 'sql', label: 'SQL Analytics', icon: Database },
];

export default function App() {
  const [activeTab, setActiveTab] = useState<TabKey>('overview');
  const [summary, setSummary] = useState<ExecutiveSummary | null>(null);
  const [patterns, setPatterns] = useState<FraudPatternsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyMessage, setBusyMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [dataSourceMode, setDataSourceMode] = useState<'demo' | 'uploaded'>('demo');
  const [configModalOpen, setConfigModalOpen] = useState(false);

  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const loadCoreData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [sumRes, patRes] = await Promise.all([api.getSummary(), api.getFraudPatterns()]);
      setSummary(sumRes);
      setPatterns(patRes);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to reach Fraud Analytics API.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadCoreData();
  }, []);

  const handleLoadDemo = async () => {
    setBusyMessage('Loading ULB Demo Dataset...');
    setError(null);
    try {
      await api.reprocessPipeline({ source: 'demo' });
      setDataSourceMode('demo');
      await loadCoreData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load demo dataset.');
    } finally {
      setBusyMessage(null);
    }
  };

  const handleCsvUpload = async (file: File) => {
    setBusyMessage(`Validating & processing ${file.name}...`);
    setError(null);
    try {
      await api.uploadCsv(file);
      setDataSourceMode('uploaded');
      await loadCoreData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'CSV upload failed.');
    } finally {
      setBusyMessage(null);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleApplyRules = async (payload: {
    weights: RuleWeightsConfig;
    flag_threshold_score: number;
    midnight_start_hour: number;
    midnight_end_hour: number;
    velocity_window_seconds: number;
    velocity_min_count: number;
  }) => {
    setBusyMessage('Recomputing rule scores & updating SQL warehouse...');
    setError(null);
    try {
      await api.reprocessPipeline({ source: dataSourceMode, ...payload });
      setConfigModalOpen(false);
      await loadCoreData();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to reprocess rules.');
    } finally {
      setBusyMessage(null);
    }
  };

  const datasetVersion = summary?.batch_id || 'init';

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {/* Top Financial Bar */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-navy-900 text-white shadow-sm">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-red-600/90 font-bold text-white shadow">
              <Shield className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-sm font-bold tracking-tight sm:text-base">
                Credit Card Transaction & Fraud Pattern Analysis
              </h1>
              <p className="text-[11px] text-slate-300">
                Rule-Based Fraud Detection • Statistical Outlier Engine • SQL Velocity Analytics
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {summary && (
              <span className="hidden rounded-md border border-slate-700 bg-navy-800 px-2.5 py-1 text-[11px] text-slate-200 xl:inline-block">
                Dataset: <strong>{summary.dataset_name}</strong> ({summary.total_transactions.toLocaleString()} tx)
              </span>
            )}

            <input
              ref={fileInputRef}
              type="file"
              accept=".csv"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) void handleCsvUpload(file);
              }}
            />
            <button
              onClick={() => fileInputRef.current?.click()}
              disabled={Boolean(busyMessage)}
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-600 bg-navy-800 px-3 py-1.5 text-xs font-semibold text-white hover:bg-navy-700 disabled:opacity-50"
            >
              <Upload className="h-3.5 w-3.5" /> Upload CSV
            </button>

            <button
              onClick={() => void handleLoadDemo()}
              disabled={Boolean(busyMessage)}
              className="inline-flex items-center gap-1.5 rounded-md border border-slate-600 bg-navy-800 px-3 py-1.5 text-xs font-semibold text-white hover:bg-navy-700 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${busyMessage ? 'animate-spin' : ''}`} /> Load Demo Dataset
            </button>

            {summary && (
              <button
                onClick={() => setConfigModalOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-md bg-red-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-red-700"
              >
                <SlidersHorizontal className="h-3.5 w-3.5" /> Tune Rules
              </button>
            )}
          </div>
        </div>

        {/* Navigation Tabs */}
        <div className="border-t border-slate-800 bg-navy-800/70">
          <nav className="mx-auto flex max-w-7xl gap-1 overflow-x-auto px-4 sm:px-6" aria-label="Dashboard sections">
            {NAV_ITEMS.map(({ key, label, icon: Icon }) => {
              const active = activeTab === key;
              return (
                <button
                  key={key}
                  onClick={() => setActiveTab(key)}
                  className={`flex shrink-0 items-center gap-2 border-b-2 px-3.5 py-2.5 text-xs font-semibold transition-colors ${
                    active
                      ? 'border-red-500 text-white'
                      : 'border-transparent text-slate-300 hover:border-slate-500 hover:text-white'
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {label}
                </button>
              );
            })}
          </nav>
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {busyMessage && (
          <div className="mb-4 rounded-lg border border-blue-200 bg-blue-50 px-4 py-2.5 text-xs font-semibold text-blue-900">
            {busyMessage}
          </div>
        )}

        {error && <div className="mb-4"><ErrorState message={error} onRetry={loadCoreData} /></div>}

        {loading ? (
          <LoadingState message="Initializing fraud analytics warehouse..." />
        ) : (
          summary &&
          patterns && (
            <>
              {activeTab === 'overview' && <ExecutiveOverviewPage summary={summary} patterns={patterns} />}
              {activeTab === 'detection' && <FraudDetectionPage datasetVersion={datasetVersion} />}
              {activeTab === 'patterns' && <FraudPatternsPage datasetVersion={datasetVersion} />}
              {activeTab === 'performance' && <RulePerformancePage datasetVersion={datasetVersion} />}
              {activeTab === 'quality' && <DataQualityPage datasetVersion={datasetVersion} />}
              {activeTab === 'sql' && <SqlAnalyticsPage datasetVersion={datasetVersion} />}
            </>
          )
        )}
      </main>

      <footer className="border-t border-slate-200 bg-white py-4 text-center text-[11px] text-slate-500">
        Credit Card Transaction & Fraud Pattern Analysis • Rule-Based Fraud Detection & Statistical Outlier Analytics ({summary?.db_mode || 'SQLite Analytical Engine'})
      </footer>

      {summary && (
        <RuleConfigModal
          open={configModalOpen}
          summary={summary}
          submitting={Boolean(busyMessage)}
          onClose={() => setConfigModalOpen(false)}
          onApply={handleApplyRules}
        />
      )}
    </div>
  );
}
