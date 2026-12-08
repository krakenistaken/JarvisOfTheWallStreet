/**
 * LogisticsIntelHub – Air & Maritime Intelligence (Alternative Data Radar).
 * 100% English, US / Wall Street focused macro & logistics telemetry dashboard.
 */

import { useState, useEffect, useRef, useCallback } from 'react';
import {
  Radar,
  ArrowLeft,
  RefreshCw,
  Plane,
  Ship,
  ShieldAlert,
  TrendingUp,
  TrendingDown,
  Minus,
  ExternalLink,
  Clock,
  Sparkles,
  Flame,
  Package,
  Briefcase,
  AlertTriangle,
  Activity,
  CheckCircle2,
  Database,
  Globe,
  Square,
} from 'lucide-react';

function formatTimestamp(iso) {
  if (!iso) return 'No scans yet';
  try {
    const d = new Date(iso);
    return d.toLocaleString('en-US', {
      month: 'short',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return iso;
  }
}

function directionBadge(dir = 'NEUTRAL') {
  const upper = String(dir).toUpperCase();
  if (upper === 'BULLISH') {
    return {
      label: 'BULLISH',
      cls: 'bg-emerald-500/15 text-emerald-300 border-emerald-400/35',
      bar: 'bg-emerald-400',
      Icon: TrendingUp,
    };
  }
  if (upper === 'BEARISH') {
    return {
      label: 'BEARISH',
      cls: 'bg-rose-500/15 text-rose-300 border-rose-400/35',
      bar: 'bg-rose-400',
      Icon: TrendingDown,
    };
  }
  return {
    label: 'NEUTRAL',
    cls: 'bg-amber-500/15 text-amber-200 border-amber-400/35',
    bar: 'bg-amber-400',
    Icon: Minus,
  };
}

function impactBadge(impact = 'WATCH') {
  const upper = String(impact).toUpperCase();
  if (upper === 'POSITIVE') {
    return { label: 'POSITIVE', cls: 'bg-emerald-500/15 text-emerald-300 border-emerald-400/35' };
  }
  if (upper === 'NEGATIVE') {
    return { label: 'NEGATIVE', cls: 'bg-rose-500/15 text-rose-300 border-rose-400/35' };
  }
  return { label: 'WATCH', cls: 'bg-amber-500/15 text-amber-200 border-amber-400/35' };
}

function chokepointBadge(status = 'NORMAL') {
  const upper = String(status).toUpperCase();
  if (upper === 'ELEVATED') {
    return { label: 'ELEVATED', cls: 'bg-rose-500/15 text-rose-300 border-rose-400/35' };
  }
  if (upper === 'WATCH') {
    return { label: 'WATCH', cls: 'bg-amber-500/15 text-amber-200 border-amber-400/35' };
  }
  return { label: 'NORMAL', cls: 'bg-emerald-500/15 text-emerald-300 border-emerald-400/30' };
}

function formatPct(val) {
  if (typeof val !== 'number' || Number.isNaN(val)) return null;
  const sign = val > 0 ? '+' : '';
  return `${sign}${val.toFixed(2)}%`;
}

export default function LogisticsIntelHub({ onBackHome }) {
  const [telemetry, setTelemetry] = useState(null);
  const [report, setReport] = useState(null);
  const [createdAt, setCreatedAt] = useState(null);
  const [isCached, setIsCached] = useState(false);
  const [modelInfo, setModelInfo] = useState({ provider: '', model: '' });
  const [history, setHistory] = useState([]);

  const [isScanning, setIsScanning] = useState(false);
  const [scanStep, setScanStep] = useState({ step: 0, total: 4, message: '' });
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [loadingInitial, setLoadingInitial] = useState(true);

  const [impactFilter, setImpactFilter] = useState('ALL'); // 'ALL' | 'POSITIVE' | 'NEGATIVE' | 'WATCH'
  const [activeAgentTab, setActiveAgentTab] = useState('geopolitics');

  const esRef = useRef(null);

  const loadHistory = useCallback(async () => {
    try {
      const res = await fetch('/api/logistics/history?days=7');
      if (res.ok) {
        const data = await res.json();
        setHistory(data.snapshots || []);
      }
    } catch {
      // Non-critical
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      fetch('/api/logistics/latest').then((r) => (r.ok ? r.json() : null)),
      fetch('/api/logistics/history?days=7').then((r) => (r.ok ? r.json() : null)),
    ])
      .then(([latest, hist]) => {
        if (cancelled) return;
        if (latest && latest.has_data) {
          setTelemetry(latest.telemetry || null);
          setReport(latest.report || null);
          setCreatedAt(latest.created_at || null);
          setIsCached(Boolean(latest.cached));
          setModelInfo({ provider: latest.provider || '', model: latest.model || '' });
        }
        if (hist && Array.isArray(hist.snapshots)) {
          setHistory(hist.snapshots);
        }
      })
      .catch(() => {})
      .finally(() => {
        if (!cancelled) setLoadingInitial(false);
      });

    return () => {
      cancelled = true;
      esRef.current?.close();
    };
  }, []);

  const handleStopScan = () => {
    if (esRef.current) {
      esRef.current.close();
      esRef.current = null;
    }
    setIsScanning(false);
  };

  const handleStartLiveScan = () => {
    if (isScanning) return;
    setIsScanning(true);
    setError(null);
    setNotice(null);
    setScanStep({ step: 1, total: 4, message: 'Connecting to live radar stream...' });

    if (esRef.current) {
      esRef.current.close();
    }

    const es = new EventSource(`/api/logistics/stream?t=${Date.now()}`);
    esRef.current = es;

    es.onmessage = (evt) => {
      try {
        const payload = JSON.parse(evt.data);
        if (payload.type === 'step') {
          setScanStep({
            step: payload.step || 1,
            total: payload.total_steps || 4,
            message: payload.message || 'Processing...',
          });
        } else if (payload.type === 'telemetry') {
          if (payload.telemetry) setTelemetry(payload.telemetry);
        } else if (payload.type === 'skipped') {
          setNotice(payload.message || 'No new data available — skipped AI analysis ($0.00 spent).');
          setIsScanning(false);
          es.close();
          esRef.current = null;
        } else if (payload.type === 'result') {
          setTelemetry(payload.telemetry || null);
          setReport(payload.report || null);
          setCreatedAt(payload.created_at || new Date().toISOString());
          setIsCached(false);
          setModelInfo({ provider: payload.provider || '', model: payload.model || '' });
          setIsScanning(false);
          es.close();
          esRef.current = null;
          loadHistory();
        } else if (payload.type === 'error') {
          setError(payload.message || 'An error occurred during the live scan.');
          setIsScanning(false);
          es.close();
          esRef.current = null;
        }
      } catch (e) {
        console.error('Logistics SSE parse error:', e);
      }
    };

    es.onerror = () => {
      setError('SSE stream interrupted. Verify that the backend server is running.');
      setIsScanning(false);
      es.close();
      esRef.current = null;
    };
  };

  const openStockAnalysis = (ticker) => {
    if (!ticker) return;
    window.open(`/?ticker=${encodeURIComponent(ticker)}&view=graph`, '_blank', 'noopener,noreferrer');
  };

  const aviation = telemetry?.aviation || null;
  const maritime = telemetry?.maritime || null;
  const deltas = telemetry?.deltas || null;
  const benchmarks = maritime?.benchmarks || {};
  const macroSignals = report?.macro_signals || {};

  const macroCards = [
    {
      key: 'gold',
      title: 'Gold (XAU)',
      subtitle: 'Safe-Haven & Geopolitical Risk Premium',
      benchmark: benchmarks['GC=F'],
      signal: macroSignals.gold,
      accent: 'border-amber-400/35',
    },
    {
      key: 'oil',
      title: 'Brent Crude',
      subtitle: 'Maritime Chokepoints & Energy Supply',
      benchmark: benchmarks['BZ=F'],
      signal: macroSignals.oil,
      accent: 'border-orange-400/35',
    },
    {
      key: 'global_trade',
      title: 'Global Trade & Freight',
      subtitle: 'Dry Bulk (BDRY) & Air Cargo Volume',
      benchmark: benchmarks['BDRY'],
      signal: macroSignals.global_trade,
      accent: 'border-sky-400/35',
    },
    {
      key: 'geopolitical_risk',
      title: 'Geopolitical Risk & Defense',
      subtitle: 'US Defense ETF (ITA) & Military ADS-B',
      benchmark: benchmarks['ITA'],
      signal: macroSignals.geopolitical_risk,
      accent: 'border-rose-400/35',
    },
  ];

  const allAffectedStocks = Array.isArray(report?.affected_stocks) ? report.affected_stocks : [];
  const filteredStocks = allAffectedStocks.filter((s) => {
    if (impactFilter === 'ALL') return true;
    return String(s.impact || 'WATCH').toUpperCase() === impactFilter;
  });

  const specialists = report?.specialist_reports || {};
  const activeSpecialist = specialists[activeAgentTab] || null;
  const hotspotList = aviation?.hotspots ? Object.values(aviation.hotspots) : [];
  const chokepoints = maritime?.chokepoints || [];
  const cargoFleets = aviation?.cargo_fleets || [];
  const activeJets = aviation?.corporate_jets_active || [];
  const jetAlerts = Array.isArray(report?.corporate_jet_alerts) ? report.corporate_jet_alerts : [];

  const progressPct = isScanning ? Math.min(95, Math.round((scanStep.step / scanStep.total) * 100)) : 0;

  return (
    <div className="w-full h-full flex flex-col bg-surface-900 text-text-primary overflow-hidden">
      {/* Subheader Action Bar */}
      <div className="px-6 py-3.5 border-b border-white/10 bg-surface-800/85 flex flex-wrap items-center justify-between gap-4 shrink-0">
        <div className="flex items-center gap-3.5 min-w-0">
          {onBackHome && (
            <button
              type="button"
              onClick={onBackHome}
              className="flex items-center gap-1.5 px-3 py-2 rounded-xl bg-surface-900 hover:bg-surface-700 text-slate-200 hover:text-white border border-white/12 text-xs font-semibold transition-colors cursor-pointer shrink-0"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>Home</span>
            </button>
          )}

          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-sky-500 via-cyan-500 to-emerald-500 flex items-center justify-center shadow-lg shadow-sky-500/20 shrink-0">
            <Radar className="w-5 h-5 text-white" />
          </div>

          <div className="min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <h1 className="text-base font-bold text-white tracking-tight">
                Air &amp; Maritime Intelligence — Global Macro Radar
              </h1>
              <span className="text-[11px] font-mono font-semibold px-2 py-0.5 rounded-full bg-sky-500/15 text-sky-300 border border-sky-400/35">
                Alternative Data
              </span>
            </div>
            <div className="flex items-center gap-3 text-xs text-slate-400 mt-0.5 flex-wrap">
              <span className="inline-flex items-center gap-1">
                <Clock className="w-3.5 h-3.5 text-slate-400" />
                <span>Last Updated: {formatTimestamp(createdAt)}</span>
              </span>
              {createdAt && (
                <span
                  className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md font-mono text-[11px] border ${
                    isCached
                      ? 'bg-emerald-500/10 text-emerald-300 border-emerald-400/25'
                      : 'bg-sky-500/10 text-sky-300 border-sky-400/25'
                  }`}
                >
                  <Database className="w-3 h-3" />
                  <span>{isCached ? 'SQLite Cache (0 Tokens)' : 'Live Scan'}</span>
                </span>
              )}
              {modelInfo.model && (
                <span className="hidden md:inline text-[11px] font-mono text-slate-400">
                  {modelInfo.provider ? `${modelInfo.provider} / ` : ''}
                  {modelInfo.model}
                </span>
              )}
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2.5 shrink-0">
          {isScanning ? (
            <button
              type="button"
              onClick={handleStopScan}
              className="px-4 py-2.5 rounded-xl bg-rose-500/20 hover:bg-rose-500/30 text-rose-200 border border-rose-400/40 text-xs font-bold flex items-center gap-2 transition-colors cursor-pointer"
            >
              <Square className="w-3.5 h-3.5 fill-current" />
              <span>Stop Scan</span>
            </button>
          ) : (
            <button
              type="button"
              onClick={handleStartLiveScan}
              className="px-4 py-2.5 rounded-xl bg-gradient-to-r from-sky-500 via-blue-600 to-emerald-500 hover:brightness-110 text-white text-xs font-bold flex items-center gap-2 shadow-lg shadow-sky-500/20 transition-all cursor-pointer"
            >
              <RefreshCw className="w-4 h-4" />
              <span>Run Live Scan &amp; AI Analysis</span>
            </button>
          )}
        </div>
      </div>

      {/* Live SSE Progress Bar */}
      {isScanning && (
        <div className="px-6 py-2.5 bg-sky-500/10 border-b border-sky-400/25 shrink-0 space-y-1.5">
          <div className="flex items-center justify-between text-xs">
            <div className="flex items-center gap-2 text-sky-200 font-semibold">
              <RefreshCw className="w-3.5 h-3.5 animate-spin text-sky-300" />
              <span>{scanStep.message}</span>
            </div>
            <span className="font-mono text-sky-300 text-[11px]">
              Step {scanStep.step} / {scanStep.total}
            </span>
          </div>
          <div className="w-full h-1.5 rounded-full bg-surface-800 overflow-hidden">
            <div
              style={{ width: `${progressPct}%` }}
              className="h-full bg-gradient-to-r from-sky-400 to-emerald-400 transition-all duration-500"
            />
          </div>
        </div>
      )}

      {/* Skipped / No-Data Notice Banner */}
      {notice && (
        <div className="mx-6 mt-4 p-4 rounded-xl bg-amber-500/12 border border-amber-400/35 text-amber-100 text-xs flex items-center justify-between gap-3 shrink-0">
          <div className="flex items-center gap-2.5">
            <AlertTriangle className="w-4 h-4 shrink-0 text-amber-300" />
            <span>{notice}</span>
          </div>
          <button
            type="button"
            onClick={() => setNotice(null)}
            className="text-amber-300 hover:text-white font-semibold shrink-0 cursor-pointer"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* Error Banner */}
      {error && (
        <div className="mx-6 mt-4 p-4 rounded-xl bg-rose-500/12 border border-rose-400/35 text-rose-200 text-xs flex items-center gap-2.5 shrink-0">
          <AlertTriangle className="w-4 h-4 shrink-0 text-rose-300" />
          <span>{error}</span>
        </div>
      )}

      {/* Main Scrollable Dashboard */}
      <div className="flex-1 min-h-0 overflow-y-auto p-6 space-y-6">
        {loadingInitial ? (
          <div className="py-24 flex flex-col items-center justify-center text-slate-400 gap-3">
            <RefreshCw className="w-7 h-7 animate-spin text-sky-400" />
            <span className="text-sm">Loading latest cached radar intelligence...</span>
          </div>
        ) : !telemetry && !report && !isScanning ? (
          <div className="max-w-2xl mx-auto my-12 rounded-2xl bg-surface-800/90 border border-white/12 p-8 text-center space-y-5 shadow-2xl">
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-sky-500/20 to-emerald-500/20 border border-sky-400/35 flex items-center justify-center mx-auto">
              <Radar className="w-8 h-8 text-sky-300" />
            </div>
            <div className="space-y-2">
              <h2 className="text-xl font-bold text-white">
                Global Air &amp; Maritime Alternative Data Radar
              </h2>
              <p className="text-sm text-slate-300 leading-relaxed max-w-lg mx-auto">
                Stream live military ADS-B flights, global air cargo freighters, US corporate &amp;
                billionaire jets, critical maritime chokepoints (Hormuz, Suez, Panama, Malacca), and
                live commodity prices analyzed by 3 specialist AI agents + Chief Macro Strategist.
              </p>
            </div>
            <div className="flex flex-wrap justify-center gap-2 text-xs text-slate-300">
              <span className="px-3 py-1 rounded-lg bg-surface-900 border border-white/10">adsb.lol v2 Live ADS-B</span>
              <span className="px-3 py-1 rounded-lg bg-surface-900 border border-white/10">Open AIS &amp; Chokepoints</span>
              <span className="px-3 py-1 rounded-lg bg-surface-900 border border-white/10">Live Commodity Benchmarks</span>
              <span className="px-3 py-1 rounded-lg bg-surface-900 border border-white/10">SQLite 7-Day History</span>
            </div>
            <div>
              <button
                type="button"
                onClick={handleStartLiveScan}
                className="px-6 py-3 rounded-xl bg-gradient-to-r from-sky-500 via-blue-600 to-emerald-500 hover:brightness-110 text-white text-sm font-bold inline-flex items-center gap-2 shadow-xl shadow-sky-500/20 transition-all cursor-pointer"
              >
                <Sparkles className="w-4 h-4" />
                <span>Start First Live Scan</span>
              </button>
            </div>
          </div>
        ) : (
          <>
            {/* Executive Brief */}
            {report?.executive_brief && (
              <section className="rounded-2xl bg-gradient-to-r from-surface-800 via-[#121a2d] to-surface-800 border border-sky-400/30 p-5 shadow-xl">
                <div className="flex items-center justify-between gap-2 mb-2 flex-wrap">
                  <div className="flex items-center gap-2 text-xs font-bold text-sky-300 uppercase tracking-wider">
                    <Sparkles className="w-4 h-4" />
                    <span>Chief Macro Strategist — Executive Brief</span>
                  </div>
                  {history.length > 0 && (
                    <span className="text-xs font-mono text-slate-400">
                      7-Day History: {history.length} snapshot{history.length === 1 ? '' : 's'}
                    </span>
                  )}
                </div>
                <p className="text-sm text-slate-100 leading-relaxed">
                  {report.executive_brief}
                </p>
              </section>
            )}

            {/* SECTION 1: 4 MACRO IMPACT CARDS */}
            <section className="space-y-3">
              <div className="flex items-center justify-between flex-wrap gap-2">
                <h2 className="text-xs font-bold uppercase tracking-wider text-slate-300 flex items-center gap-2">
                  <Activity className="w-4 h-4 text-sky-400" />
                  <span>Macro Signals &amp; Live Market Benchmarks</span>
                </h2>
                <div className="hidden sm:flex items-center gap-3 text-xs font-mono text-slate-400">
                  {['CL=F', 'FRO', 'FDX', 'UPS'].map((sym) => {
                    const b = benchmarks[sym];
                    if (!b || b.price == null) return null;
                    const chg = formatPct(b.change_7d_pct);
                    return (
                      <span key={sym} className="inline-flex items-center gap-1">
                        <span className="text-slate-300 font-semibold">{sym}:</span>
                        <span className="text-white">${b.price}</span>
                        {chg && (
                          <span className={b.change_7d_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'}>
                            ({chg})
                          </span>
                        )}
                      </span>
                    );
                  })}
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
                {macroCards.map((card) => {
                  const sig = card.signal || {};
                  const badge = directionBadge(sig.direction);
                  const BadgeIcon = badge.Icon;
                  const bench = card.benchmark;
                  const chg7d = formatPct(bench?.change_7d_pct);
                  const confidence = typeof sig.confidence === 'number' ? sig.confidence : null;

                  return (
                    <div
                      key={card.key}
                      className={`rounded-2xl bg-surface-800/95 border ${card.accent} p-4 flex flex-col justify-between gap-3 shadow-lg`}
                    >
                      <div className="space-y-2.5">
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <h3 className="text-sm font-bold text-white">{card.title}</h3>
                            <p className="text-[11px] text-slate-400">{card.subtitle}</p>
                          </div>
                          <span
                            className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-bold font-mono border shrink-0 ${badge.cls}`}
                          >
                            <BadgeIcon className="w-3 h-3" />
                            <span>{badge.label}</span>
                          </span>
                        </div>

                        <div className="flex items-baseline justify-between bg-surface-900/80 border border-white/8 rounded-xl px-3 py-2">
                          <div className="flex items-baseline gap-1.5">
                            <span className="text-lg font-bold font-mono text-white tabular-nums">
                              {bench?.price != null ? `$${bench.price}` : 'N/A'}
                            </span>
                            <span className="text-[11px] font-mono text-slate-400">
                              {bench?.symbol || ''}
                            </span>
                          </div>
                          {chg7d && (
                            <span
                              className={`text-xs font-mono font-bold ${
                                bench.change_7d_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'
                              }`}
                            >
                              7d: {chg7d}
                            </span>
                          )}
                        </div>

                        <p className="text-xs text-slate-200 leading-relaxed">
                          {sig.summary || 'Awaiting AI macro synthesis...'}
                        </p>
                      </div>

                      {confidence !== null && (
                        <div className="pt-2 border-t border-white/8 space-y-1">
                          <div className="flex items-center justify-between text-[11px]">
                            <span className="text-slate-400">AI Confidence</span>
                            <span className="font-mono font-bold text-white">{confidence}/100</span>
                          </div>
                          <div className="w-full h-1.5 rounded-full bg-surface-900 overflow-hidden">
                            <div
                              style={{ width: `${Math.min(100, Math.max(0, confidence))}%` }}
                              className={`h-full rounded-full ${badge.bar}`}
                            />
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </section>

            {/* SECTION 2: LIVE TELEMETRY SUMMARY (3 COLUMNS) */}
            <section className="space-y-3">
              <h2 className="text-xs font-bold uppercase tracking-wider text-slate-300 flex items-center gap-2">
                <Globe className="w-4 h-4 text-emerald-400" />
                <span>Live Telemetry Overview (ADS-B + Open AIS + Chokepoints)</span>
              </h2>

              <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
                {/* Column 1: Military & Hotspot Air Traffic */}
                <div className="rounded-2xl bg-surface-800/90 border border-white/12 p-4 flex flex-col gap-3.5">
                  <div className="flex items-center justify-between gap-2 pb-2.5 border-b border-white/10">
                    <div className="flex items-center gap-2">
                      <div className="w-8 h-8 rounded-lg bg-rose-500/15 border border-rose-400/30 flex items-center justify-center">
                        <ShieldAlert className="w-4 h-4 text-rose-300" />
                      </div>
                      <div>
                        <h3 className="text-sm font-bold text-white">Military &amp; Hotspot Traffic</h3>
                        <p className="text-[11px] text-slate-400">adsb.lol /v2/mil live feed</p>
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="text-lg font-mono font-bold text-white">
                        {aviation?.military_total_global ?? 0}
                      </div>
                      <div className="text-[10px] font-mono text-slate-400">
                        {deltas?.is_baseline
                          ? 'Baseline'
                          : deltas?.military_delta_7d_pct != null
                          ? `7d: ${formatPct(deltas.military_delta_7d_pct)}`
                          : 'Global'}
                      </div>
                    </div>
                  </div>

                  <div className="space-y-2.5 flex-1">
                    {hotspotList.map((hs) => {
                      const hd = deltas?.hotspots?.[hs.id];
                      const deltaStr =
                        hd?.status === 'baseline' || hd?.delta_7d_pct == null
                          ? 'Baseline'
                          : formatPct(hd.delta_7d_pct);
                      return (
                        <div
                          key={hs.id}
                          className="rounded-xl bg-surface-900/80 border border-white/8 p-3 space-y-1.5"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-xs font-bold text-white">{hs.name}</span>
                            <div className="flex items-center gap-2 shrink-0">
                              <span className="text-xs font-mono font-bold text-rose-300 bg-rose-500/15 px-2 py-0.5 rounded-md border border-rose-400/25">
                                {hs.count} aircraft
                              </span>
                              <span className="text-[11px] font-mono text-slate-400">{deltaStr}</span>
                            </div>
                          </div>
                          <p className="text-[11px] text-slate-400 leading-snug">{hs.risk_focus}</p>
                          {hs.sample_aircraft && hs.sample_aircraft.length > 0 && (
                            <div className="flex flex-wrap gap-1 pt-0.5">
                              {hs.sample_aircraft.slice(0, 4).map((ac, idx) => (
                                <span
                                  key={idx}
                                  className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-surface-800 text-slate-300 border border-white/8"
                                >
                                  {ac.callsign || ac.type} ({ac.type})
                                </span>
                              ))}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </div>

                {/* Column 2: Global Maritime Chokepoints */}
                <div className="rounded-2xl bg-surface-800/90 border border-white/12 p-4 flex flex-col gap-3.5">
                  <div className="flex items-center justify-between gap-2 pb-2.5 border-b border-white/10">
                    <div className="flex items-center gap-2">
                      <div className="w-8 h-8 rounded-lg bg-sky-500/15 border border-sky-400/30 flex items-center justify-center">
                        <Ship className="w-4 h-4 text-sky-300" />
                      </div>
                      <div>
                        <h3 className="text-sm font-bold text-white">Maritime Chokepoints</h3>
                        <p className="text-[11px] text-slate-400">
                          Open AIS: {maritime?.ais_live?.vessels_total ?? 0} live vessels
                        </p>
                      </div>
                    </div>
                    <span
                      className={`text-[10px] font-mono font-semibold px-2 py-0.5 rounded-md border ${
                        maritime?.ais_live?.status === 'online'
                          ? 'bg-emerald-500/15 text-emerald-300 border-emerald-400/30'
                          : 'bg-amber-500/15 text-amber-200 border-amber-400/30'
                      }`}
                    >
                      AIS {maritime?.ais_live?.status === 'online' ? 'LIVE' : 'PARTIAL'}
                    </span>
                  </div>

                  <div className="space-y-2.5 flex-1 overflow-y-auto max-h-[430px] pr-1">
                    {chokepoints.map((cp) => {
                      const st = chokepointBadge(cp.status);
                      return (
                        <div
                          key={cp.id}
                          className="rounded-xl bg-surface-900/80 border border-white/8 p-3 space-y-2"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-xs font-bold text-white">{cp.name}</span>
                            <span
                              className={`text-[10px] font-mono font-bold px-2 py-0.5 rounded-md border shrink-0 ${st.cls}`}
                            >
                              {st.label}
                            </span>
                          </div>
                          <p className="text-[11px] text-slate-400">{cp.share_note}</p>
                          {cp.headlines && cp.headlines.length > 0 && (
                            <div className="space-y-1 pt-1 border-t border-white/6">
                              {cp.headlines.slice(0, 2).map((h, idx) => (
                                <a
                                  key={idx}
                                  href={h.url}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="flex items-start justify-between gap-2 text-[11px] text-slate-200 hover:text-sky-300 transition-colors group"
                                >
                                  <span className="line-clamp-1">{h.title}</span>
                                  <ExternalLink className="w-3 h-3 shrink-0 text-slate-400 group-hover:text-sky-300 mt-0.5" />
                                </a>
                              ))}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </div>

                {/* Column 3: Air Cargo & Corporate/VIP Jet Radar */}
                <div className="rounded-2xl bg-surface-800/90 border border-white/12 p-4 flex flex-col gap-3.5">
                  <div className="flex items-center justify-between gap-2 pb-2.5 border-b border-white/10">
                    <div className="flex items-center gap-2">
                      <div className="w-8 h-8 rounded-lg bg-amber-500/15 border border-amber-400/30 flex items-center justify-center">
                        <Plane className="w-4 h-4 text-amber-300" />
                      </div>
                      <div>
                        <h3 className="text-sm font-bold text-white">Air Cargo &amp; Executive Jets</h3>
                        <p className="text-[11px] text-slate-400">
                          LADD Private Jets: {aviation?.ladd_private_jets_global ?? 0} airborne
                        </p>
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="text-lg font-mono font-bold text-amber-300">
                        {aviation?.cargo_total_active ?? 0}
                      </div>
                      <div className="text-[10px] font-mono text-slate-400">Active Cargo</div>
                    </div>
                  </div>

                  <div>
                    <div className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider mb-1.5 flex items-center gap-1.5">
                      <Package className="w-3.5 h-3.5 text-amber-400" />
                      <span>Air Cargo Fleets</span>
                    </div>
                    <div className="grid grid-cols-2 gap-1.5">
                      {cargoFleets.map((fl) => (
                        <div
                          key={fl.id}
                          onClick={() => fl.ticker && openStockAnalysis(fl.ticker)}
                          className={`flex items-center justify-between px-2.5 py-1.5 rounded-lg bg-surface-900/80 border border-white/8 text-xs ${
                            fl.ticker ? 'cursor-pointer hover:border-sky-400/40' : ''
                          }`}
                        >
                          <span className="text-slate-200 truncate mr-2">{fl.name}</span>
                          <span className="font-mono font-bold text-amber-300 shrink-0">
                            {fl.active_count}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="flex-1 flex flex-col min-h-0">
                    <div className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider mb-1.5 flex items-center justify-between">
                      <span className="inline-flex items-center gap-1.5">
                        <Briefcase className="w-3.5 h-3.5 text-purple-400" />
                        <span>Corporate &amp; Billionaire Jets</span>
                      </span>
                      <span className="font-mono text-purple-300">
                        {activeJets.length} / {aviation?.corporate_jets_tracked_count ?? 22}
                      </span>
                    </div>

                    {activeJets.length === 0 ? (
                      <div className="rounded-xl bg-surface-900/70 border border-white/8 p-3.5 text-xs text-slate-400 leading-relaxed">
                        None of the {aviation?.corporate_jets_tracked_count ?? 22} curated executive
                        tail numbers are currently broadcasting open ADS-B. Global LADD private
                        aviation activity: <span className="text-white font-mono font-semibold">{aviation?.ladd_private_jets_global ?? 0}</span> active jets.
                      </div>
                    ) : (
                      <div className="space-y-2 overflow-y-auto max-h-[210px] pr-1">
                        {activeJets.map((jet) => (
                          <div
                            key={jet.hex}
                            onClick={() => openStockAnalysis(jet.ticker)}
                            className="rounded-xl bg-surface-900/85 hover:bg-surface-700 border border-purple-400/25 hover:border-purple-400/55 p-2.5 transition-colors cursor-pointer"
                            title={`Open ${jet.ticker} analysis in a new tab`}
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="text-xs font-bold text-white truncate">{jet.owner}</span>
                              <span className="text-[11px] font-mono font-bold px-2 py-0.5 rounded bg-sky-500/15 text-sky-300 border border-sky-400/30 shrink-0 inline-flex items-center gap-1">
                                {jet.ticker}
                                <ExternalLink className="w-2.5 h-2.5" />
                              </span>
                            </div>
                            <div className="flex items-center justify-between text-[11px] font-mono text-slate-400 mt-1">
                              <span>
                                {jet.registration} · {jet.aircraft_type}
                              </span>
                              <span className="text-emerald-300">
                                {jet.alt_ft ? `${jet.alt_ft} ft` : jet.status}
                                {jet.speed_kt ? ` · ${jet.speed_kt} kt` : ''}
                              </span>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              </div>
            </section>

            {/* SECTION 3: AFFECTED US EQUITIES & SPECIALIST AGENTS */}
            <section className="grid grid-cols-1 xl:grid-cols-12 gap-5">
              {/* Affected Stocks */}
              <div className="xl:col-span-7 rounded-2xl bg-surface-800/90 border border-white/12 p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-sm font-bold text-white flex items-center gap-2">
                      <Flame className="w-4 h-4 text-amber-400" />
                      <span>Impacted Wall Street Equities</span>
                    </h2>
                    <p className="text-xs text-slate-400 mt-0.5">
                      Click any ticker to launch its full Knowledge Graph &amp; AI Orchestra in a new tab.
                    </p>
                  </div>

                  <div className="flex items-center gap-1 p-1 rounded-xl bg-surface-900 border border-white/10 text-xs">
                    {[
                      { id: 'ALL', label: `All (${allAffectedStocks.length})` },
                      {
                        id: 'POSITIVE',
                        label: `Positive (${allAffectedStocks.filter((s) => String(s.impact).toUpperCase() === 'POSITIVE').length})`,
                      },
                      {
                        id: 'NEGATIVE',
                        label: `Negative (${allAffectedStocks.filter((s) => String(s.impact).toUpperCase() === 'NEGATIVE').length})`,
                      },
                      {
                        id: 'WATCH',
                        label: `Watch (${allAffectedStocks.filter((s) => String(s.impact).toUpperCase() === 'WATCH').length})`,
                      },
                    ].map((tab) => (
                      <button
                        key={tab.id}
                        type="button"
                        onClick={() => setImpactFilter(tab.id)}
                        className={`px-2.5 py-1 rounded-lg font-semibold transition-colors cursor-pointer ${
                          impactFilter === tab.id
                            ? 'bg-sky-500/20 text-sky-300 border border-sky-400/35'
                            : 'text-slate-400 hover:text-white border border-transparent'
                        }`}
                      >
                        {tab.label}
                      </button>
                    ))}
                  </div>
                </div>

                {filteredStocks.length === 0 ? (
                  <div className="py-10 text-center text-xs text-slate-400 rounded-xl bg-surface-900/60 border border-white/8">
                    No equities match this filter.
                  </div>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {filteredStocks.map((st, idx) => {
                      const imp = impactBadge(st.impact);
                      return (
                        <button
                          key={`${st.ticker}-${idx}`}
                          type="button"
                          onClick={() => openStockAnalysis(st.ticker)}
                          className="text-left rounded-xl bg-surface-900/85 hover:bg-surface-700 border border-white/10 hover:border-sky-400/50 p-3.5 space-y-2 transition-all cursor-pointer group"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <div className="flex items-center gap-2 min-w-0">
                              <span className="text-sm font-mono font-bold text-sky-300 group-hover:text-white">
                                {st.ticker}
                              </span>
                              {st.sector && (
                                <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-surface-800 text-slate-300 border border-white/10 shrink-0">
                                  {st.sector}
                                </span>
                              )}
                              {st.company && (
                                <span className="text-xs text-slate-400 truncate">{st.company}</span>
                              )}
                            </div>
                            <span
                              className={`text-[10px] font-mono font-bold px-2 py-0.5 rounded-md border shrink-0 ${imp.cls}`}
                            >
                              {imp.label}
                            </span>
                          </div>
                          <p className="text-xs text-slate-200 leading-relaxed">{st.reason}</p>
                          <div className="flex items-center justify-end gap-1 text-[11px] font-semibold text-sky-400 group-hover:text-sky-300">
                            <span>Open Stock Analysis</span>
                            <ExternalLink className="w-3 h-3" />
                          </div>
                        </button>
                      );
                    })}
                  </div>
                )}

                {jetAlerts.length > 0 && (
                  <div className="pt-3 border-t border-white/10 space-y-2">
                    <div className="text-xs font-bold text-purple-300 uppercase tracking-wider flex items-center gap-1.5">
                      <Briefcase className="w-3.5 h-3.5" />
                      <span>Corporate Jet Alerts</span>
                    </div>
                    <div className="space-y-2">
                      {jetAlerts.map((ja, idx) => (
                        <div
                          key={idx}
                          onClick={() => ja.ticker && openStockAnalysis(ja.ticker)}
                          className="rounded-xl bg-purple-500/10 border border-purple-400/25 p-3 text-xs cursor-pointer hover:bg-purple-500/15 transition-colors"
                        >
                          <div className="flex items-center justify-between gap-2 mb-1">
                            <span className="font-bold text-white">
                              {ja.owner} ({ja.registration})
                            </span>
                            {ja.ticker && (
                              <span className="font-mono font-bold text-purple-200">{ja.ticker}</span>
                            )}
                          </div>
                          <p className="text-slate-200 leading-relaxed">{ja.interpretation}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {/* Tabbed 3 Specialist Agent Reports */}
              <div className="xl:col-span-5 rounded-2xl bg-surface-800/90 border border-white/12 p-5 flex flex-col gap-4">
                <div>
                  <h2 className="text-sm font-bold text-white flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                    <span>Specialist Agent Reports</span>
                  </h2>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Sector-level breakdowns generated by 3 parallel AI agents.
                  </p>
                </div>

                <div className="grid grid-cols-3 gap-1.5 p-1 rounded-xl bg-surface-900 border border-white/10 text-xs">
                  {[
                    { id: 'geopolitics', label: 'Geopolitics' },
                    { id: 'energy_maritime', label: 'Energy & Sea' },
                    { id: 'trade_jets', label: 'Trade & Jets' },
                  ].map((t) => (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() => setActiveAgentTab(t.id)}
                      className={`px-2 py-2 rounded-lg font-semibold transition-all cursor-pointer text-center ${
                        activeAgentTab === t.id
                          ? 'bg-sky-500/20 text-sky-200 border border-sky-400/40'
                          : 'text-slate-400 hover:text-white border border-transparent'
                      }`}
                    >
                      {t.label}
                    </button>
                  ))}
                </div>

                {activeSpecialist ? (
                  <div className="space-y-4 flex-1">
                    <div className="flex items-center justify-between gap-2 flex-wrap">
                      <span className="text-sm font-bold text-white">
                        {activeSpecialist.agent_title || 'Specialist Agent'}
                      </span>
                      <div className="flex items-center gap-1.5 flex-wrap">
                        {activeSpecialist.risk_level && (
                          <span className="text-[11px] font-mono font-bold px-2 py-0.5 rounded bg-rose-500/15 text-rose-300 border border-rose-400/30">
                            Risk: {activeSpecialist.risk_level}
                          </span>
                        )}
                        {activeSpecialist.chokepoint_stress && (
                          <span className="text-[11px] font-mono font-bold px-2 py-0.5 rounded bg-amber-500/15 text-amber-200 border border-amber-400/30">
                            Stress: {activeSpecialist.chokepoint_stress}
                          </span>
                        )}
                        {activeSpecialist.trade_momentum && (
                          <span className="text-[11px] font-mono font-bold px-2 py-0.5 rounded bg-sky-500/15 text-sky-300 border border-sky-400/30">
                            Trade: {activeSpecialist.trade_momentum}
                          </span>
                        )}
                      </div>
                    </div>

                    <p className="text-[13px] text-slate-100 leading-relaxed bg-surface-900/75 border border-white/8 rounded-xl p-3.5">
                      {activeSpecialist.summary}
                    </p>

                    {Array.isArray(activeSpecialist.key_observations) &&
                      activeSpecialist.key_observations.length > 0 && (
                        <div className="space-y-2">
                          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                            Key Observations
                          </div>
                          <ul className="space-y-1.5">
                            {activeSpecialist.key_observations.map((obs, idx) => (
                              <li
                                key={idx}
                                className="flex items-start gap-2.5 text-xs text-slate-200 bg-surface-900/50 border border-white/6 rounded-lg p-2.5"
                              >
                                <span className="w-1.5 h-1.5 rounded-full bg-sky-400 mt-1.5 shrink-0" />
                                <span className="leading-relaxed">{obs}</span>
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}

                    {Array.isArray(activeSpecialist.top_tickers) &&
                      activeSpecialist.top_tickers.length > 0 && (
                        <div className="pt-2 border-t border-white/10">
                          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400 mb-2">
                            Key Tickers (Click to Analyze)
                          </div>
                          <div className="flex flex-wrap gap-2">
                            {activeSpecialist.top_tickers.map((tk) => (
                              <button
                                key={tk}
                                type="button"
                                onClick={() => openStockAnalysis(tk)}
                                className="px-3 py-1 rounded-lg bg-sky-500/15 hover:bg-sky-500/25 text-sky-300 hover:text-white border border-sky-400/30 text-xs font-mono font-bold inline-flex items-center gap-1.5 transition-colors cursor-pointer"
                              >
                                <span>{tk}</span>
                                <ExternalLink className="w-3 h-3" />
                              </button>
                            ))}
                          </div>
                        </div>
                      )}
                  </div>
                ) : (
                  <div className="py-10 text-center text-xs text-slate-400">
                    Run a live scan to generate specialist reports.
                  </div>
                )}
              </div>
            </section>
          </>
        )}
      </div>
    </div>
  );
}
