import { useCallback, useEffect, useState } from 'react';
import { API_PREFIX, apiClient } from '../api/client';

interface QaRun {
  id: number;
  status: string;
  use_laya: boolean;
  force_rescan: boolean;
  total_rows: number | null;
  queued_count: number;
  progress_label: string | null;
  error: string | null;
}

interface Snippet {
  attributes?: Record<string, string>;
  matches_preview?: [string, number][];
  matches_total?: number;
  rule_reasons?: string[];
}

interface Review {
  id: number;
  match_checker_id: number;
  title: string;
  snippet: Snippet;
  suggested_action: string;
  source_layer: string;
  confidence: number | null;
}

const ACTIVE = new Set(['queued', 'running']);

const MatchCheckerReviewPanel: React.FC = () => {
  const [reviews, setReviews] = useState<Review[]>([]);
  const [runs, setRuns] = useState<QaRun[]>([]);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [focusId, setFocusId] = useState<number | null>(null);

  const load = useCallback(() => {
    return Promise.all([
      apiClient.get<Review[]>(`${API_PREFIX}/match_checker_reviews`),
      apiClient.get<QaRun[]>(`${API_PREFIX}/match_checker_reviews/runs`),
    ])
      .then(([rev, runList]) => {
        setReviews(rev.data);
        setRuns(runList.data);
        setError('');
      })
      .catch(() => setError('Could not load pairing QA queue'));
  }, []);

  useEffect(() => {
    load();
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, [load]);

  const activeRun = runs.find(row => ACTIVE.has(row.status));
  const latestRun = runs.find(row => row.status === 'completed' || row.status === 'failed');

  const startScan = (useLaya: boolean) => {
    if (busy || activeRun) return;
    setBusy(true);
    apiClient.post(`${API_PREFIX}/match_checker_reviews/runs`, { use_laya: useLaya, force_rescan: false })
      .then(() => load())
      .catch((err: { response?: { status?: number } }) => {
        if (err.response?.status === 409) {
          setError('A QA scan is already queued or running');
        } else {
          setError('Could not start QA scan');
        }
      })
      .finally(() => setBusy(false));
  };

  const acceptDelete = (review: Review) => {
    apiClient.post(`${API_PREFIX}/match_checker_reviews/${review.id}/accept`)
      .then(() => {
        setReviews(prev => prev.filter(item => item.id !== review.id));
        if (focusId === review.id) setFocusId(null);
      })
      .catch(() => setError('Could not delete pairing row'));
  };

  const rejectKeep = (review: Review) => {
    apiClient.post(`${API_PREFIX}/match_checker_reviews/${review.id}/reject`)
      .then(() => {
        setReviews(prev => prev.filter(item => item.id !== review.id));
        if (focusId === review.id) setFocusId(null);
      })
      .catch(() => setError('Could not mark row as keep'));
  };

  const current = reviews.find(row => row.id === focusId) ?? reviews[0];
  const displayRun = activeRun ?? latestRun;

  return (
    <div className="bg-[#374239] rounded shadow-xl flex flex-col p-4">
      <div className="flex items-baseline justify-between gap-3 mb-3">
        <h2 className="text-[10px] uppercase tracking-[0.2em] text-[#FFA500] font-bold">Vegetarian pairing QA</h2>
        <span className="text-[10px] uppercase tracking-widest text-[#5E7161]">{reviews.length} waiting</span>
      </div>
      {error && <p className="text-sm text-red-300 mb-2">{error}</p>}

      <div className="flex flex-wrap gap-2 mb-3">
        <button
          type="button"
          disabled={busy || !!activeRun}
          onClick={() => startScan(false)}
          className="px-3 py-2 rounded bg-black/30 text-[#FFA500] text-xs font-bold uppercase tracking-widest disabled:opacity-40"
        >
          Rules only
        </button>
        <button
          type="button"
          disabled={busy || !!activeRun}
          onClick={() => startScan(true)}
          className="px-3 py-2 rounded bg-[#FFA500] text-black text-xs font-bold uppercase tracking-widest disabled:opacity-40"
        >
          With Laya
        </button>
      </div>

      {displayRun && (
        <motionlessRunBlock run={displayRun} active={!!activeRun} />
      )}

      {!current && !error && (
        <p className="text-sm text-slate-400 mt-2">No pairing rows waiting for review.</p>
      )}

      {current && (
        <div className="mt-3 border-t border-white/10 pt-3 space-y-2">
          <p className="text-sm font-bold uppercase tracking-wide">{current.title}</p>
          <p className="text-[10px] uppercase tracking-widest text-[#5E7161]">
            {current.suggested_action} · {current.source_layer}
            {current.confidence != null ? ` · ${current.confidence.toFixed(2)}` : ''}
          </p>
          {current.snippet.rule_reasons && current.snippet.rule_reasons.length > 0 && (
            <p className="text-xs text-slate-400">Rules: {current.snippet.rule_reasons.join(', ')}</p>
          )}
          <div className="flex flex-row gap-3 max-h-40 overflow-hidden">
            <div className="flex-1 min-w-0 overflow-y-auto custom-scrollbar text-xs space-y-1">
              {current.snippet.attributes && Object.entries(current.snippet.attributes).map(([k, v]) => (
                <div key={k}>
                  <span className="text-[#5E7161] uppercase">{k}: </span>
                  <span className="text-slate-300">{v.slice(0, 200)}</span>
                </div>
              ))}
            </div>
            <div className="flex-1 min-w-0 overflow-y-auto custom-scrollbar text-xs space-y-1">
              {(current.snippet.matches_preview ?? []).map(([name, score], i) => (
                <div key={i} className="flex justify-between gap-2 border-b border-white/5">
                  <span className="lowercase truncate">{name}</span>
                  <span>{score}</span>
                </div>
              ))}
              {current.snippet.matches_total != null && current.snippet.matches_total > 8 && (
                <p className="text-[10px] text-[#5E7161]">+{current.snippet.matches_total - 8} more</p>
              )}
            </div>
          </div>
          <div className="flex gap-2 pt-2">
            <button
              type="button"
              onClick={() => acceptDelete(current)}
              className="px-3 py-2 rounded bg-red-900/60 text-red-200 text-xs font-bold uppercase tracking-widest"
            >
              Delete from pairings
            </button>
            <button
              type="button"
              onClick={() => rejectKeep(current)}
              className="px-3 py-2 rounded bg-black/30 text-slate-200 text-xs font-bold uppercase tracking-widest"
            >
              Keep
            </button>
          </div>
          {reviews.length > 1 && (
            <div className="flex flex-wrap gap-1 pt-1">
              {reviews.map(row => (
                <button
                  key={row.id}
                  type="button"
                  onClick={() => setFocusId(row.id)}
                  className={`text-[10px] px-2 py-1 rounded ${row.id === current.id ? 'bg-[#FFA500] text-black' : 'bg-black/20 text-slate-400'}`}
                >
                  {row.id}
                </button>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

function motionlessRunBlock({ run, active }: { run: QaRun; active: boolean }) {
  return (
    <div className="text-sm space-y-1 mb-2">
      <p className="text-slate-300">
        Run #{run.id}
        {run.use_laya ? ' · Laya on' : ' · rules only'}
        {active ? ` · ${run.status}` : ''}
      </p>
      {run.progress_label && (
        <p className="text-lg font-bold text-[#FFA500]">{run.progress_label}</p>
      )}
      {run.status === 'failed' && run.error && (
        <p className="text-sm text-red-300">{run.error}</p>
      )}
    </div>
  );
}

export default MatchCheckerReviewPanel;