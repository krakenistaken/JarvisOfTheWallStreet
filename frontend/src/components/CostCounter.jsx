/**
 * CostCounter – Real-time API spend counter with instant 1-click reset button
 * and provider/model pricing breakdown popover.
 * Streams live updates over SSE (/api/cost/stream) after every LLM call.
 */

import { useState, useEffect, useRef } from 'react';
import { DollarSign, RotateCcw, Activity, Cpu, Layers, Clock } from 'lucide-react';

function formatUsd(amount) {
  const n = Number(amount || 0);
  if (n === 0) return '$0.0000';
  if (n < 0.01) return `$${n.toFixed(5)}`;
  if (n < 1) return `$${n.toFixed(4)}`;
  return `$${n.toFixed(2)}`;
}

function formatTokens(n) {
  const num = Number(n || 0);
  if (num >= 1_000_000) return `${(num / 1_000_000).toFixed(2)}M`;
  if (num >= 1_000) return `${(num / 1_000).toFixed(1)}K`;
  return String(num);
}

function formatRate(perMillion) {
  if (typeof perMillion !== 'number' || Number.isNaN(perMillion)) return 'N/A';
  if (perMillion < 0.01) return `$${perMillion.toFixed(4)}/1M`;
  return `$${perMillion.toFixed(2)}/1M`;
}

export default function CostCounter() {
  const [costData, setCostData] = useState({
    total_cost_usd: 0,
    total_requests: 0,
    total_prompt_tokens: 0,
    total_completion_tokens: 0,
    total_tokens: 0,
    active_provider: 'orcarouter',
    active_model: '',
    active_model_pricing: null,
    breakdown: [],
    recent_calls: [],
    started_at: null,
  });
  const [isOpen, setIsOpen] = useState(false);
  const [isResetting, setIsResetting] = useState(false);
  const [justUpdated, setJustUpdated] = useState(false);

  const containerRef = useRef(null);
  const prevReqRef = useRef(0);

  useEffect(() => {
    let active = true;
    let es = null;

    // Initial fetch for instant render
    fetch('/api/cost')
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (active && data) {
          prevReqRef.current = data.total_requests || 0;
          setCostData(data);
        }
      })
      .catch(() => {});

    // Real-time SSE subscription
    try {
      es = new EventSource('/api/cost/stream');
      es.onmessage = (evt) => {
        if (!active) return;
        try {
          const snap = JSON.parse(evt.data);
          if (snap && typeof snap.total_cost_usd === 'number') {
            if ((snap.total_requests || 0) > prevReqRef.current) {
              setJustUpdated(true);
              setTimeout(() => setJustUpdated(false), 1200);
            }
            prevReqRef.current = snap.total_requests || 0;
            setCostData(snap);
          }
        } catch {
          // Ignore malformed heartbeat
        }
      };
    } catch {
      // EventSource unsupported fallback
    }

    return () => {
      active = false;
      es?.close();
    };
  }, []);

  // Close popover on outside click or Escape
  useEffect(() => {
    if (!isOpen) return;
    const onOutside = (e) => {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setIsOpen(false);
      }
    };
    const onKey = (e) => {
      if (e.key === 'Escape') setIsOpen(false);
    };
    document.addEventListener('mousedown', onOutside);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onOutside);
      document.removeEventListener('keydown', onKey);
    };
  }, [isOpen]);

  const handleReset = async (e) => {
    e?.stopPropagation();
    if (isResetting) return;
    setIsResetting(true);
    try {
      const res = await fetch('/api/cost/reset', { method: 'POST' });
      if (res.ok) {
        const snap = await res.json();
        prevReqRef.current = 0;
        setCostData(snap);
      }
    } catch (err) {
      console.error('Failed to reset API cost counter:', err);
    } finally {
      setIsResetting(false);
    }
  };

  const pricing = costData.active_model_pricing;
  const breakdown = costData.breakdown || [];
  const recentCalls = costData.recent_calls || [];

  return (
    <div ref={containerRef} className="relative flex items-center gap-1.5">
      {/* Live Cost Pill */}
      <button
        type="button"
        onClick={() => setIsOpen((v) => !v)}
        className={`rounded-xl px-2.5 py-1.5 bg-surface-900/90 hover:bg-surface-700 flex items-center gap-1.5 border transition-all text-xs font-mono cursor-pointer ${
          justUpdated
            ? 'border-emerald-400/70 shadow-md shadow-emerald-500/20 text-emerald-200'
            : 'border-white/12 hover:border-emerald-400/45 text-white'
        }`}
        title={`Live API Cost: ${formatUsd(costData.total_cost_usd)} (${costData.total_requests} calls · ${formatTokens(costData.total_tokens)} tokens)`}
      >
        <DollarSign className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
        <span className="font-bold tabular-nums">
          {formatUsd(costData.total_cost_usd).replace('$', '')}
        </span>
        {costData.total_requests > 0 && (
          <span className="px-1.5 py-0.2 rounded-md bg-emerald-500/15 text-emerald-300 text-[10px] font-semibold">
            {costData.total_requests}
          </span>
        )}
      </button>

      {/* Dedicated Reset Button Right Beside Counter */}
      <button
        type="button"
        onClick={handleReset}
        disabled={isResetting || (costData.total_cost_usd === 0 && costData.total_requests === 0)}
        title="Reset API cost counter"
        aria-label="Reset API cost counter"
        className="p-1.5 rounded-xl bg-surface-900/90 hover:bg-surface-700 text-slate-300 hover:text-rose-300 border border-white/12 hover:border-rose-400/40 disabled:opacity-35 disabled:cursor-not-allowed transition-colors cursor-pointer"
      >
        <RotateCcw className={`w-3.5 h-3.5 ${isResetting ? 'animate-spin' : ''}`} />
      </button>

      {/* Breakdown Popover */}
      {isOpen && (
        <div className="absolute right-0 top-full mt-2 w-[370px] max-w-[calc(100vw-2rem)] rounded-2xl bg-[#0f1420] border border-white/15 shadow-2xl shadow-black/70 animate-fade-in-up z-50 overflow-hidden">
          {/* Header Total */}
          <div className="p-4 border-b border-white/10 bg-surface-800/70 flex items-center justify-between gap-3">
            <div>
              <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                <Activity className="w-3.5 h-3.5 text-emerald-400" />
                <span>Real-Time API Spend</span>
              </div>
              <div className="text-2xl font-extrabold font-mono text-emerald-300 tabular-nums mt-0.5">
                {formatUsd(costData.total_cost_usd)}
              </div>
              <div className="text-[11px] font-mono text-slate-400 mt-0.5">
                {costData.total_requests} calls · {formatTokens(costData.total_prompt_tokens)} in /{' '}
                {formatTokens(costData.total_completion_tokens)} out
              </div>
            </div>

            <button
              type="button"
              onClick={handleReset}
              disabled={isResetting || (costData.total_cost_usd === 0 && costData.total_requests === 0)}
              className="px-3 py-1.5 rounded-lg bg-rose-500/15 hover:bg-rose-500/25 text-rose-200 border border-rose-400/35 disabled:opacity-35 disabled:cursor-not-allowed text-xs font-semibold flex items-center gap-1.5 transition-colors cursor-pointer shrink-0"
            >
              <RotateCcw className={`w-3.5 h-3.5 ${isResetting ? 'animate-spin' : ''}`} />
              <span>Reset</span>
            </button>
          </div>

          {/* Active Provider & Model Pricing */}
          <div className="p-3.5 border-b border-white/10 bg-surface-900/60 space-y-1.5">
            <div className="flex items-center justify-between text-[11px]">
              <span className="text-slate-400 uppercase font-bold tracking-wider flex items-center gap-1.5">
                <Cpu className="w-3.5 h-3.5 text-sky-400" />
                <span>Active Model Rate</span>
              </span>
              <span className="font-mono text-sky-300 font-semibold">
                {costData.active_provider || 'orcarouter'}
              </span>
            </div>
            <div className="text-xs font-mono text-white font-semibold truncate">
              {costData.active_model || 'orcarouter/auto'}
            </div>
            {pricing && (
              <div className="flex items-center justify-between text-[11px] font-mono text-slate-300 pt-0.5">
                <span>Input: {formatRate(pricing.prompt_per_million)}</span>
                <span>Output: {formatRate(pricing.completion_per_million)}</span>
              </div>
            )}
          </div>

          {/* Breakdown by Provider & Model */}
          <div className="p-3.5 border-b border-white/10 space-y-2">
            <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
              <Layers className="w-3.5 h-3.5 text-purple-400" />
              <span>Spend by Provider &amp; Model</span>
            </div>

            {breakdown.length === 0 ? (
              <div className="text-xs text-slate-400 py-2">
                No LLM calls recorded yet. Spend updates live as agents run.
              </div>
            ) : (
              <div className="max-h-36 overflow-y-auto space-y-1.5 pr-0.5">
                {breakdown.map((b) => (
                  <div
                    key={`${b.provider}-${b.model}`}
                    className="rounded-lg bg-surface-800/80 border border-white/8 px-3 py-2 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-semibold text-white truncate">
                        {b.model}
                      </span>
                      <span className="font-mono font-bold text-emerald-300 shrink-0">
                        {formatUsd(b.cost_usd)}
                      </span>
                    </div>
                    <div className="flex items-center justify-between text-[11px] font-mono text-slate-400 mt-0.5">
                      <span>
                        {b.provider} · {b.requests} req
                      </span>
                      <span>
                        {formatTokens(b.prompt_tokens)} in / {formatTokens(b.completion_tokens)} out
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Recent Calls */}
          {recentCalls.length > 0 && (
            <div className="p-3.5 space-y-1.5">
              <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                <Clock className="w-3.5 h-3.5 text-amber-400" />
                <span>Recent Calls</span>
              </div>
              <div className="max-h-28 overflow-y-auto space-y-1 pr-0.5">
                {recentCalls.slice(0, 5).map((call, idx) => (
                  <div
                    key={`${call.timestamp}-${idx}`}
                    className="flex items-center justify-between gap-2 text-[11px] font-mono text-slate-300 py-1 border-b border-white/5 last:border-b-0"
                  >
                    <span className="truncate text-slate-200">{call.model}</span>
                    <span className="text-slate-400 shrink-0">{formatTokens(call.total_tokens)} tok</span>
                    <span className="text-emerald-300 font-semibold shrink-0">
                      {formatUsd(call.cost_usd)}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
