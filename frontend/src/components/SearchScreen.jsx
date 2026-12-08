/**
 * SearchScreen – Clean, editorial landing page for Wall Street equity research & global macro radar (100% English).
 */

import { useState } from 'react';
import { Search, Sparkles, Terminal, Network, Newspaper, Radar, ArrowRight } from 'lucide-react';
import TopNav from './TopNav';

const POPULAR_STOCKS = [
  { ticker: 'NVDA', name: 'NVIDIA' },
  { ticker: 'AAPL', name: 'Apple' },
  { ticker: 'MSFT', name: 'Microsoft' },
  { ticker: 'GOOGL', name: 'Alphabet' },
  { ticker: 'AMZN', name: 'Amazon' },
  { ticker: 'TSLA', name: 'Tesla' },
  { ticker: 'META', name: 'Meta' },
  { ticker: 'LMT', name: 'Lockheed Martin' },
  { ticker: 'XOM', name: 'Exxon Mobil' },
];

export default function SearchScreen({ onSearch, activeView = 'graph', onViewChange }) {
  const [query, setQuery] = useState('');
  const [targetMode, setTargetMode] = useState(activeView === 'news' ? 'news' : 'graph');

  const handleSubmit = (e) => {
    e.preventDefault();
    const ticker = query.trim().toUpperCase();
    if (ticker) {
      onSearch(ticker, targetMode);
    }
  };

  return (
    <div className="w-screen h-screen flex flex-col bg-surface-900 overflow-hidden relative">
      {/* Persistent TopNav */}
      <TopNav
        onNewSearch={() => {}}
        activeView={targetMode}
        onViewChange={(v) => {
          if (v === 'logistics') {
            if (onViewChange) onViewChange('logistics');
            return;
          }
          setTargetMode(v);
          if (onViewChange) onViewChange(v);
        }}
      />

      {/* Ambient background glow */}
      <div className="absolute inset-0 overflow-hidden pointer-events-none">
        <div className="absolute top-1/4 left-1/4 w-[520px] h-[520px] bg-sky-500/6 rounded-full blur-[130px]" />
        <div className="absolute bottom-1/4 right-1/4 w-[420px] h-[420px] bg-purple-500/6 rounded-full blur-[120px]" />
      </div>

      {/* Main Centered Content */}
      <main className="flex-1 min-h-0 flex flex-col items-center justify-center relative z-10 px-6">
        <div className="w-full max-w-2xl animate-fade-in-up">
          {/* Brand */}
          <div className="flex items-center justify-center gap-3.5 mb-3">
            <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-sky-400 to-blue-600 flex items-center justify-center shadow-lg shadow-sky-500/25">
              <Terminal className="w-6 h-6 text-white" />
            </div>
            <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight text-white">
              JARVIS
            </h1>
          </div>

          <p className="text-center text-slate-300 text-base mb-7">
            <span className="text-amber-300 font-semibold">Wall Street</span>
            <span className="text-slate-500 mx-2">·</span>
            <span>Multi-Agent AI Equity Research Platform</span>
          </p>

          {/* Mode Toggle */}
          <div className="flex flex-col items-center mb-5">
            <div className="flex items-center justify-center gap-2.5 mb-2.5">
              <button
                type="button"
                onClick={() => setTargetMode('graph')}
                className={`px-4 py-2.5 rounded-xl text-sm font-semibold transition-all flex items-center gap-2 cursor-pointer border ${
                  targetMode === 'graph'
                    ? 'bg-sky-500/20 text-sky-300 border-sky-400/50 shadow-lg shadow-sky-500/10'
                    : 'text-slate-300 hover:text-white bg-surface-800 border-white/10 hover:border-white/20'
                }`}
              >
                <Network className="w-4 h-4" />
                <span>Knowledge Graph &amp; Orchestra</span>
              </button>
              <button
                type="button"
                onClick={() => setTargetMode('news')}
                className={`px-4 py-2.5 rounded-xl text-sm font-semibold transition-all flex items-center gap-2 cursor-pointer border ${
                  targetMode === 'news'
                    ? 'bg-amber-500/20 text-amber-200 border-amber-400/50 shadow-lg shadow-amber-500/10'
                    : 'text-slate-300 hover:text-white bg-surface-800 border-white/10 hover:border-white/20'
                }`}
              >
                <Newspaper className="w-4 h-4" />
                <span>News Intelligence Hub</span>
              </button>
            </div>
            <p className="text-xs text-slate-400 text-center max-w-lg">
              {targetMode === 'news'
                ? '3 specialized agents curate critical catalysts & lingering risks, plus an on-demand impact analyst.'
                : 'Interactive company knowledge graph paired with a 5-agent Wall Street research orchestra.'}
            </p>
          </div>

          {/* Search Form */}
          <form onSubmit={handleSubmit} className="mb-5">
            <div className="rounded-2xl bg-surface-800/95 border border-white/15 focus-within:border-sky-400/60 shadow-2xl shadow-black/40 flex items-center px-5 py-3.5 gap-3.5 transition-all">
              <Search className="w-5 h-5 text-slate-400 shrink-0" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value.toUpperCase())}
                placeholder={
                  targetMode === 'news'
                    ? 'Enter a US ticker for news intelligence... (e.g. NVDA, GOOGL, TSLA)'
                    : 'Enter a US ticker symbol... (e.g. GOOGL, AAPL, NVDA, MSFT)'
                }
                className="flex-1 bg-transparent text-base sm:text-lg font-mono text-white placeholder:text-slate-400 outline-none"
                autoFocus
                maxLength={12}
              />
              <button
                type="submit"
                disabled={!query.trim()}
                className={`px-5 py-2.5 rounded-xl text-white font-semibold text-sm disabled:opacity-35 disabled:cursor-not-allowed transition-all cursor-pointer shrink-0 ${
                  targetMode === 'news'
                    ? 'bg-gradient-to-r from-amber-500 to-rose-500 hover:brightness-110'
                    : 'bg-gradient-to-r from-sky-500 to-blue-600 hover:brightness-110'
                }`}
              >
                {targetMode === 'news' ? 'Analyze News' : 'Start Analysis'}
              </button>
            </div>
          </form>

          {/* Popular US Tickers */}
          <div className="flex flex-wrap justify-center gap-2">
            {POPULAR_STOCKS.map(({ ticker, name }) => (
              <button
                key={ticker}
                type="button"
                onClick={() => onSearch(ticker, targetMode)}
                className="rounded-xl bg-surface-800/90 hover:bg-surface-700 border border-white/10 hover:border-sky-400/45 px-3.5 py-2 flex items-center gap-2 transition-all group cursor-pointer"
              >
                <span className="text-sm font-mono font-bold text-sky-300 group-hover:text-white transition-colors">
                  {ticker}
                </span>
                <span className="text-xs text-slate-300 group-hover:text-white transition-colors">
                  {name}
                </span>
              </button>
            ))}
          </div>

          {/* Air & Maritime Alternative Data Radar Entry Card */}
          <div className="mt-6">
            <button
              type="button"
              onClick={() => onViewChange && onViewChange('logistics')}
              className="w-full text-left rounded-2xl bg-gradient-to-r from-[#101829] via-[#131f35] to-[#0f1f26] hover:from-[#142038] hover:to-[#132930] border border-sky-400/30 hover:border-sky-400/60 px-5 py-4 flex items-center justify-between gap-4 shadow-xl shadow-black/35 transition-all cursor-pointer group"
            >
              <div className="flex items-center gap-3.5 min-w-0">
                <div className="w-11 h-11 rounded-xl bg-gradient-to-br from-sky-500 to-emerald-500 flex items-center justify-center shadow-md shadow-sky-500/20 shrink-0">
                  <Radar className="w-5 h-5 text-white" />
                </div>
                <div className="min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="text-sm font-bold text-white group-hover:text-sky-200 transition-colors">
                      Air &amp; Maritime Intelligence — Global Macro Radar
                    </span>
                    <span className="text-[10px] font-mono font-bold px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-400/30">
                      Alternative Data
                    </span>
                  </div>
                  <p className="text-xs text-slate-300 mt-0.5 truncate">
                    Live military &amp; cargo ADS-B flights, executive jets, Hormuz/Suez/Panama chokepoints &amp; commodity AI signals
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-1.5 text-xs font-bold text-sky-300 group-hover:translate-x-0.5 transition-transform shrink-0">
                <span>Open Radar</span>
                <ArrowRight className="w-4 h-4" />
              </div>
            </button>
          </div>

          {/* Footer */}
          <div className="flex items-center justify-center gap-2 mt-6 text-xs text-slate-400">
            <Sparkles className="w-3.5 h-3.5 text-sky-400 shrink-0" />
            <span>OrcaRouter Multi-Model AI · SEC EDGAR · Finviz · ADS-B &amp; AIS Radar</span>
          </div>
        </div>
      </main>
    </div>
  );
}
