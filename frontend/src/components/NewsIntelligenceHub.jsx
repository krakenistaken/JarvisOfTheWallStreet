/**
 * NewsIntelligenceHub – Multi-Agent News Intelligence Hub (100% English, high legibility).
 */

import { useState, useEffect, useCallback } from 'react';
import {
  Newspaper,
  TrendingUp,
  Scale,
  Search,
  ExternalLink,
  RefreshCw,
  Clock,
  Sparkles,
  Zap,
  BarChart2,
  Calendar,
  Layers,
  ChevronRight,
  Flame,
  Landmark,
  ShieldCheck,
  CheckCircle2,
  AlertTriangle,
} from 'lucide-react';

const QUICK_TICKERS = [
  { ticker: 'NVDA', name: 'NVIDIA' },
  { ticker: 'GOOGL', name: 'Alphabet' },
  { ticker: 'AAPL', name: 'Apple' },
  { ticker: 'MSFT', name: 'Microsoft' },
  { ticker: 'AMZN', name: 'Amazon' },
  { ticker: 'TSLA', name: 'Tesla' },
  { ticker: 'META', name: 'Meta' },
  { ticker: 'LMT', name: 'Lockheed Martin' },
];

function isPositiveSentiment(s = '') {
  const l = String(s).toLowerCase();
  return l.includes('pos') || l.includes('bull') || l.includes('pozitif');
}

function isNegativeSentiment(s = '') {
  const l = String(s).toLowerCase();
  return l.includes('neg') || l.includes('bear') || l.includes('negatif');
}

function isLingeringEvent(eventType = '') {
  const l = String(eventType).toLowerCase();
  return l.includes('ongoing') || l.includes('lingering') || l.includes('süren') || l.includes('structural');
}

export default function NewsIntelligenceHub({ initialTicker = 'NVDA', onSwitchToGraph }) {
  const [tickerInput, setTickerInput] = useState(initialTicker);
  const [activeTicker, setActiveTicker] = useState(initialTicker);
  const [companyName, setCompanyName] = useState('');
  const [newsList, setNewsList] = useState([]);
  const [isLoadingCurate, setIsLoadingCurate] = useState(false);
  const [isCached, setIsCached] = useState(false);
  const [curateNotice, setCurateNotice] = useState(null);
  const [filterType, setFilterType] = useState('ALL');

  const [selectedItem, setSelectedItem] = useState(null);
  const [impactAnalysis, setImpactAnalysis] = useState(null);
  const [isLoadingImpact, setIsLoadingImpact] = useState(false);
  const [impactError, setImpactError] = useState(null);

  const handleSelectItem = useCallback(
    async (item, compNameOverride = '') => {
      setSelectedItem(item);
      setIsLoadingImpact(true);
      setImpactError(null);

      try {
        const res = await fetch('/api/news/analyze-item', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            ticker: item.ticker || activeTicker,
            company_name: compNameOverride || companyName,
            title: item.title,
            original_title: item.original_title || item.title,
            url: item.url,
            date: item.date,
            event_type: item.event_type || 'Live Catalyst',
            agent_name: item.agent_name || '',
            reason: item.reason || '',
          }),
        });

        if (!res.ok) {
          throw new Error(`Could not generate impact analysis (HTTP ${res.status})`);
        }

        const data = await res.json();
        setImpactAnalysis(data);
      } catch (err) {
        console.error('Impact analysis error:', err);
        setImpactError('Failed to load impact analysis for this article.');
      } finally {
        setIsLoadingImpact(false);
      }
    },
    [activeTicker, companyName]
  );

  const fetchCuratedNews = useCallback(
    async (tickerSymbol, force = false) => {
      if (!tickerSymbol) return;
      setIsLoadingCurate(true);
      setCurateNotice(null);
      setImpactError(null);

      try {
        const res = await fetch('/api/news/curate', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            ticker: tickerSymbol,
            force_refresh: force,
          }),
        });

        if (!res.ok) {
          throw new Error(`Failed to fetch news intelligence: ${res.statusText}`);
        }

        const data = await res.json();
        const items = data.news || [];
        const cName = data.company_name || tickerSymbol;

        if (items.length === 0) {
          setCurateNotice(
            'No fresh news articles were returned by upstream feeds. Skipped AI curation ($0.00 spent).'
          );
          return;
        }

        setSelectedItem(null);
        setImpactAnalysis(null);
        setNewsList(items);
        setCompanyName(cName);
        setIsCached(Boolean(data.is_cached));
        handleSelectItem(items[0], cName);
      } catch (err) {
        console.error('Curate news error:', err);
        setCurateNotice('News feed temporarily unavailable. Previous articles preserved.');
      } finally {
        setIsLoadingCurate(false);
      }
    },
    [handleSelectItem]
  );

  useEffect(() => {
    if (activeTicker) {
      fetchCuratedNews(activeTicker, false);
    }
  }, [activeTicker, fetchCuratedNews]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    const clean = tickerInput.trim().toUpperCase();
    if (clean) {
      setActiveTicker(clean);
    }
  };

  const filteredNews = newsList.filter((item) => {
    if (filterType === 'ALL') return true;
    if (filterType === 'CATALYST') return !isLingeringEvent(item.event_type);
    if (filterType === 'LINGERING') return isLingeringEvent(item.event_type);
    return true;
  });

  const lingeringCount = newsList.filter((n) => isLingeringEvent(n.event_type)).length;
  const catalystCount = newsList.length - lingeringCount;

  return (
    <div className="w-full h-full flex flex-col bg-surface-900 text-text-primary overflow-hidden">
      {/* Subheader & Ticker Search */}
      <div className="px-6 py-3.5 border-b border-white/10 bg-surface-800/80 flex flex-wrap items-center justify-between gap-4 shrink-0">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-amber-500 to-rose-500 flex items-center justify-center shadow-md shadow-rose-500/20">
            <Newspaper className="w-5 h-5 text-white" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-base font-bold text-white tracking-tight">
                News Intelligence Hub
              </h1>
              <span className="text-[11px] font-mono font-semibold px-2 py-0.5 rounded-full bg-sky-500/15 text-sky-300 border border-sky-400/35">
                3+1 Agents
              </span>
            </div>
            <p className="text-xs text-slate-300">
              3 parallel curation agents + on-demand short &amp; long-term impact analyst
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2.5 flex-wrap">
          <form onSubmit={handleSearchSubmit} className="flex items-center gap-2">
            <div className="relative">
              <input
                type="text"
                value={tickerInput}
                onChange={(e) => setTickerInput(e.target.value.toUpperCase())}
                placeholder="Ticker (NVDA, GOOGL...)"
                className="w-48 px-3.5 py-2 rounded-xl bg-surface-900 border border-white/15 focus:border-sky-400 text-sm font-mono text-white placeholder:text-slate-400 outline-none transition-colors"
                maxLength={10}
              />
              <Search className="w-4 h-4 text-slate-400 absolute right-3 top-2.5 pointer-events-none" />
            </div>

            <button
              type="submit"
              disabled={isLoadingCurate || !tickerInput.trim()}
              className="px-4 py-2 rounded-xl bg-gradient-to-r from-sky-500 to-blue-600 text-white font-semibold text-xs flex items-center gap-1.5 hover:brightness-110 disabled:opacity-40 transition-all cursor-pointer"
            >
              {isLoadingCurate ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
              <span>{isLoadingCurate ? 'Scanning...' : 'Analyze News'}</span>
            </button>
          </form>

          <button
            type="button"
            onClick={() => fetchCuratedNews(activeTicker, true)}
            disabled={isLoadingCurate}
            title="Bypass cache and rescan with all 3 agents"
            className="p-2 rounded-xl bg-surface-900 hover:bg-surface-700 text-slate-300 hover:text-white border border-white/12 transition-colors cursor-pointer"
          >
            <RefreshCw className={`w-4 h-4 ${isLoadingCurate ? 'animate-spin text-sky-400' : ''}`} />
          </button>

          <div className="hidden xl:flex items-center gap-1.5 border-l border-white/10 pl-3">
            {QUICK_TICKERS.map((qt) => (
              <button
                key={qt.ticker}
                type="button"
                onClick={() => {
                  setTickerInput(qt.ticker);
                  setActiveTicker(qt.ticker);
                }}
                className={`px-2.5 py-1.5 rounded-lg text-xs font-mono font-semibold transition-all cursor-pointer border ${
                  activeTicker === qt.ticker
                    ? 'bg-sky-500/20 text-sky-300 border-sky-400/45'
                    : 'bg-surface-900 text-slate-300 hover:text-white border-white/10'
                }`}
              >
                {qt.ticker}
              </button>
            ))}
          </div>

          {onSwitchToGraph && (
            <button
              type="button"
              onClick={() => onSwitchToGraph(activeTicker)}
              className="px-3 py-2 rounded-xl bg-purple-500/15 text-purple-200 hover:bg-purple-500/25 border border-purple-400/35 text-xs font-semibold flex items-center gap-1.5 transition-colors cursor-pointer"
            >
              <BarChart2 className="w-3.5 h-3.5" />
              <span>Open Graph</span>
            </button>
          )}
        </div>
      </div>

      {/* Status & Agent Strip */}
      <div className="px-6 py-2.5 bg-surface-900/90 border-b border-white/10 flex flex-wrap items-center justify-between gap-3 text-xs shrink-0">
        <div className="flex items-center gap-2.5">
          <span className="font-mono font-bold text-white text-sm">{activeTicker}</span>
          <span className="text-slate-500">·</span>
          <span className="text-slate-300">{companyName || 'Company Coverage'}</span>
          {isCached ? (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-emerald-500/15 text-emerald-300 border border-emerald-400/30 font-mono text-[11px]">
              <Zap className="w-3 h-3" /> Cached (30m)
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-sky-500/15 text-sky-300 border border-sky-400/30 font-mono text-[11px]">
              <CheckCircle2 className="w-3 h-3" /> 3 Parallel Agents
            </span>
          )}
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-emerald-500/10 border border-emerald-400/25 text-emerald-300 text-xs font-medium">
            <TrendingUp className="w-3.5 h-3.5" /> Growth &amp; Earnings
          </span>
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-purple-500/10 border border-purple-400/25 text-purple-300 text-xs font-medium">
            <Scale className="w-3.5 h-3.5" /> Regulatory &amp; Risk
          </span>
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-sky-500/10 border border-sky-400/25 text-sky-300 text-xs font-medium">
            <ShieldCheck className="w-3.5 h-3.5" /> Moat &amp; Governance
          </span>
        </div>
      </div>

      {/* Main Two-Column Content */}
      <div className="flex-1 min-h-0 flex overflow-hidden">
        {/* Left: Curated News Timeline */}
        <div className="w-full lg:w-[46%] xl:w-[44%] h-full flex flex-col border-r border-white/10 overflow-hidden bg-[#0c101a]">
          <div className="px-4 py-2.5 border-b border-white/10 bg-surface-800/50 flex items-center justify-between gap-2 overflow-x-auto shrink-0">
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => setFilterType('ALL')}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all cursor-pointer border ${
                  filterType === 'ALL'
                    ? 'bg-white/15 text-white border-white/25'
                    : 'text-slate-400 hover:text-white border-transparent'
                }`}
              >
                All ({newsList.length})
              </button>
              <button
                type="button"
                onClick={() => setFilterType('CATALYST')}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-all cursor-pointer border ${
                  filterType === 'CATALYST'
                    ? 'bg-amber-500/20 text-amber-200 border-amber-400/40'
                    : 'text-slate-400 hover:text-white border-transparent'
                }`}
              >
                <Flame className="w-3.5 h-3.5 text-amber-400" />
                <span>Catalysts ({catalystCount})</span>
              </button>
              <button
                type="button"
                onClick={() => setFilterType('LINGERING')}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-all cursor-pointer border ${
                  filterType === 'LINGERING'
                    ? 'bg-purple-500/20 text-purple-200 border-purple-400/40'
                    : 'text-slate-400 hover:text-white border-transparent'
                }`}
              >
                <Landmark className="w-3.5 h-3.5 text-purple-400" />
                <span>Ongoing Risks ({lingeringCount})</span>
              </button>
            </div>

            <div className="text-xs text-slate-400 font-mono flex items-center gap-1 shrink-0">
              <Clock className="w-3.5 h-3.5" />
              <span>Newest</span>
            </div>
          </div>

          <div className="flex-1 overflow-y-auto p-4 space-y-3">
            {curateNotice && (
              <div className="p-3 rounded-xl bg-amber-500/12 border border-amber-400/35 text-amber-100 text-xs flex items-center justify-between gap-2">
                <span>{curateNotice}</span>
                <button
                  type="button"
                  onClick={() => setCurateNotice(null)}
                  className="text-amber-300 hover:text-white font-semibold shrink-0 cursor-pointer"
                >
                  Dismiss
                </button>
              </div>
            )}
            {isLoadingCurate ? (
              <div className="py-20 flex flex-col items-center justify-center text-center space-y-4">
                <div className="w-12 h-12 rounded-2xl bg-sky-500/15 border border-sky-400/30 flex items-center justify-center">
                  <RefreshCw className="w-6 h-6 text-sky-300 animate-spin" />
                </div>
                <div className="space-y-1">
                  <h3 className="text-base font-bold text-white">Curating High-Signal News...</h3>
                  <p className="text-xs text-slate-300 max-w-sm leading-relaxed">
                    Filtering noise from Finviz, Google News, and web sources with 3 parallel specialist agents.
                  </p>
                </div>
              </div>
            ) : filteredNews.length === 0 ? (
              <div className="py-20 text-center text-slate-400 text-sm">
                No articles match this filter.
              </div>
            ) : (
              filteredNews.map((item) => {
                const isSelected = selectedItem?.id === item.id;
                const lingering = isLingeringEvent(item.event_type);

                return (
                  <div
                    key={item.id}
                    onClick={() => handleSelectItem(item)}
                    className={`group rounded-xl p-4 transition-all cursor-pointer border ${
                      isSelected
                        ? 'bg-surface-800 border-sky-400/60 shadow-lg shadow-sky-500/10'
                        : 'bg-surface-800/60 hover:bg-surface-800 border-white/10 hover:border-white/20'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 mb-2.5 flex-wrap">
                      <div className="flex items-center gap-2">
                        <span
                          className={`inline-flex items-center gap-1 text-xs font-semibold px-2 py-0.5 rounded-md border ${
                            lingering
                              ? 'bg-purple-500/15 text-purple-200 border-purple-400/35'
                              : 'bg-amber-500/15 text-amber-200 border-amber-400/35'
                          }`}
                        >
                          {lingering ? <Landmark className="w-3 h-3" /> : <Flame className="w-3 h-3" />}
                          <span>{item.event_type}</span>
                        </span>
                        <span className="text-[11px] font-mono px-2 py-0.5 rounded-md bg-surface-700 text-slate-200 border border-white/10">
                          {item.agent_badge || item.agent_name}
                        </span>
                      </div>
                      <div className="flex items-center gap-1 text-xs font-mono text-slate-400">
                        <Calendar className="w-3 h-3" />
                        <span>{item.date}</span>
                      </div>
                    </div>

                    <h3
                      className={`text-[15px] font-bold leading-snug mb-2 transition-colors ${
                        isSelected ? 'text-sky-300' : 'text-white group-hover:text-sky-200'
                      }`}
                    >
                      {item.title}
                    </h3>

                    {item.reason && (
                      <p className="text-[13px] text-slate-300 leading-relaxed line-clamp-2 mb-3 bg-surface-900/70 p-2.5 rounded-lg border border-white/8">
                        {item.reason}
                      </p>
                    )}

                    <div className="flex items-center justify-between text-xs text-slate-400 pt-2 border-t border-white/8">
                      <span className="truncate max-w-[220px]">{item.source || 'News Source'}</span>
                      <div className="flex items-center gap-2.5">
                        <a
                          href={item.url}
                          target="_blank"
                          rel="noreferrer"
                          onClick={(e) => e.stopPropagation()}
                          className="hover:text-sky-300 flex items-center gap-1 transition-colors font-medium"
                        >
                          <span>Source</span>
                          <ExternalLink className="w-3.5 h-3.5" />
                        </a>
                        <ChevronRight className={`w-4 h-4 ${isSelected ? 'text-sky-300' : 'text-slate-400'}`} />
                      </div>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* Right: 4th Agent Impact Analyst */}
        <div className="hidden lg:flex flex-1 h-full flex-col overflow-y-auto bg-surface-900 p-6">
          {!selectedItem ? (
            <div className="h-full flex flex-col items-center justify-center text-center p-8 space-y-3">
              <div className="w-14 h-14 rounded-2xl bg-surface-800 border border-white/10 flex items-center justify-center">
                <BarChart2 className="w-7 h-7 text-slate-400" />
              </div>
              <h3 className="text-base font-bold text-white">Impact Analyst Report</h3>
              <p className="text-sm text-slate-400 max-w-md leading-relaxed">
                Select any article on the left to generate a structured short-term and long-term fundamental impact assessment.
              </p>
            </div>
          ) : isLoadingImpact ? (
            <div className="h-full flex flex-col items-center justify-center text-center p-8 space-y-4">
              <div className="w-12 h-12 rounded-2xl bg-sky-500/15 border border-sky-400/30 flex items-center justify-center">
                <Zap className="w-6 h-6 text-sky-300 animate-pulse" />
              </div>
              <div className="space-y-1">
                <h3 className="text-base font-bold text-white">Evaluating Fundamental Impact...</h3>
                <p className="text-xs text-slate-300 max-w-sm leading-relaxed">
                  Scoring short-term volatility drivers, long-term moat implications, and affected financial metrics.
                </p>
              </div>
            </div>
          ) : impactError ? (
            <div className="p-5 rounded-2xl bg-rose-500/12 border border-rose-400/30 text-rose-200 text-sm flex items-center gap-3">
              <AlertTriangle className="w-5 h-5 shrink-0" />
              <span>{impactError}</span>
            </div>
          ) : impactAnalysis ? (
            <div className="space-y-5 max-w-3xl animate-fade-in-up">
              <div className="rounded-2xl bg-surface-800/90 border border-white/12 p-5 space-y-3">
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-bold font-mono px-2.5 py-1 rounded-lg bg-sky-500/15 text-sky-300 border border-sky-400/30">
                      {impactAnalysis.ticker || activeTicker}
                    </span>
                    <span className="text-xs font-semibold px-2.5 py-1 rounded-lg bg-purple-500/15 text-purple-200 border border-purple-400/30">
                      {impactAnalysis.event_type}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-mono text-slate-400">{impactAnalysis.date}</span>
                    {impactAnalysis.is_cached && (
                      <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-surface-700 text-slate-300">
                        Cached
                      </span>
                    )}
                  </div>
                </div>

                <h2 className="text-xl font-bold text-white leading-snug">{impactAnalysis.title}</h2>

                <div className="flex items-center justify-between pt-3 border-t border-white/10 text-xs text-slate-400">
                  <span>Source: {selectedItem.source || 'Web'}</span>
                  <a
                    href={impactAnalysis.url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1.5 text-sky-300 hover:underline font-semibold"
                  >
                    <span>Read Original Article</span>
                    <ExternalLink className="w-3.5 h-3.5" />
                  </a>
                </div>
              </div>

              <div className="rounded-2xl bg-surface-800/75 border border-white/10 p-5 space-y-2">
                <div className="flex items-center gap-2 text-xs font-bold text-sky-300 uppercase tracking-wider">
                  <Layers className="w-4 h-4" />
                  <span>Event Summary</span>
                </div>
                <p className="text-sm text-slate-100 leading-relaxed">{impactAnalysis.event_summary}</p>
              </div>

              {impactAnalysis.why_it_matters_now && (
                <div className="rounded-2xl bg-purple-500/10 border border-purple-400/30 p-5 space-y-2">
                  <div className="flex items-center gap-2 text-xs font-bold text-purple-200 uppercase tracking-wider">
                    <Landmark className="w-4 h-4 text-purple-300" />
                    <span>Why It Matters Now</span>
                  </div>
                  <p className="text-sm text-purple-50/90 leading-relaxed">{impactAnalysis.why_it_matters_now}</p>
                </div>
              )}

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <ImpactScoreCard
                  title="Short-Term Impact"
                  horizon={impactAnalysis.short_term_impact?.horizon || '1 Day – 3 Months'}
                  sentiment={impactAnalysis.short_term_impact?.sentiment || 'Neutral'}
                  score={impactAnalysis.short_term_impact?.score || 5}
                  reasoning={impactAnalysis.short_term_impact?.reasoning}
                />
                <ImpactScoreCard
                  title="Long-Term Impact"
                  horizon={impactAnalysis.long_term_impact?.horizon || '1 – 5+ Years'}
                  sentiment={impactAnalysis.long_term_impact?.sentiment || 'Neutral'}
                  score={impactAnalysis.long_term_impact?.score || 5}
                  reasoning={impactAnalysis.long_term_impact?.reasoning}
                />
              </div>

              {Array.isArray(impactAnalysis.affected_fundamentals) &&
                impactAnalysis.affected_fundamentals.length > 0 && (
                  <div className="rounded-2xl bg-surface-800/75 border border-white/10 p-5 space-y-3">
                    <div className="flex items-center gap-2 text-xs font-bold text-slate-300 uppercase tracking-wider">
                      <BarChart2 className="w-4 h-4 text-sky-400" />
                      <span>Affected Fundamentals</span>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {impactAnalysis.affected_fundamentals.map((fund, idx) => (
                        <span
                          key={idx}
                          className="px-3 py-1.5 rounded-xl bg-surface-700 border border-white/10 text-xs font-semibold text-white flex items-center gap-2"
                        >
                          <span className="w-1.5 h-1.5 rounded-full bg-sky-400" />
                          <span>{fund}</span>
                        </span>
                      ))}
                    </div>
                  </div>
                )}
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
}

function ImpactScoreCard({ title, horizon, sentiment, score, reasoning }) {
  const pos = isPositiveSentiment(sentiment);
  const neg = isNegativeSentiment(sentiment);

  return (
    <div className="rounded-2xl bg-surface-800/80 border border-white/12 p-5 space-y-3">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-bold text-slate-300 uppercase tracking-wider">{title}</span>
        <span className="text-xs font-mono text-slate-400">{horizon}</span>
      </div>

      <div className="flex items-center justify-between gap-3">
        <span
          className={`px-2.5 py-1 rounded-lg text-xs font-bold border ${
            pos
              ? 'bg-emerald-500/15 text-emerald-300 border-emerald-400/35'
              : neg
              ? 'bg-rose-500/15 text-rose-300 border-rose-400/35'
              : 'bg-amber-500/15 text-amber-200 border-amber-400/35'
          }`}
        >
          {sentiment}
        </span>

        <div className="flex items-baseline gap-1">
          <span className="text-xs text-slate-400">Severity:</span>
          <span className="text-lg font-bold font-mono text-white">{score}</span>
          <span className="text-xs text-slate-400 font-mono">/10</span>
        </div>
      </div>

      <div className="w-full h-2 rounded-full bg-surface-700 overflow-hidden">
        <div
          style={{ width: `${Math.min(100, Math.max(0, score * 10))}%` }}
          className={`h-full rounded-full transition-all duration-500 ${
            pos ? 'bg-emerald-400' : neg ? 'bg-rose-400' : 'bg-amber-400'
          }`}
        />
      </div>

      {reasoning && <p className="text-[13px] text-slate-200 leading-relaxed pt-1">{reasoning}</p>}
    </div>
  );
}
