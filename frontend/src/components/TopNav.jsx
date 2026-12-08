/**
 * TopNav – Clean, non-overlapping top navigation bar (flex child, never covers workspace content).
 */

import { Terminal, ArrowLeft, Network, Newspaper, Radar } from 'lucide-react';
import ModelSelector from './ModelSelector';
import CostCounter from './CostCounter';

export default function TopNav({ ticker, companyName, onNewSearch, activeView = 'graph', onViewChange }) {
  const currentView =
    activeView ||
    (typeof window !== 'undefined' && new URLSearchParams(window.location.search).get('view') === 'news'
      ? 'news'
      : 'graph');

  const handleModeSwitch = (mode) => {
    if (onViewChange) {
      onViewChange(mode);
    } else if (typeof window !== 'undefined') {
      const url = new URL(window.location);
      url.searchParams.set('view', mode);
      window.history.pushState({}, '', url);
      window.dispatchEvent(new Event('popstate'));
    }
  };

  return (
    <header className="h-14 shrink-0 px-5 flex items-center justify-between gap-4 bg-surface-800/95 backdrop-blur-md border-b border-white/10 z-40 relative">
      {/* Left: Brand + Active Ticker Breadcrumb */}
      <div className="flex items-center gap-3 min-w-0">
        <button
          type="button"
          onClick={onNewSearch}
          className="flex items-center gap-2.5 group focus:outline-none cursor-pointer shrink-0"
          title="Back to Home"
        >
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-sky-400 to-blue-600 flex items-center justify-center shadow-md shadow-sky-500/20 group-hover:scale-105 transition-transform">
            <Terminal className="w-4 h-4 text-white" />
          </div>
          <div className="text-left leading-tight">
            <div className="text-sm font-extrabold tracking-tight text-white">
              JARVIS
            </div>
            <div className="text-[10px] text-text-muted font-mono tracking-wider uppercase">
              Wall Street AI
            </div>
          </div>
        </button>

        {ticker && (
          <div className="flex items-center gap-2.5 pl-3 border-l border-white/10 min-w-0">
            <button
              type="button"
              onClick={onNewSearch}
              className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-surface-700 hover:bg-surface-600 text-text-secondary hover:text-white text-xs font-medium border border-white/10 transition-colors cursor-pointer shrink-0"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>New Search</span>
            </button>

            <div className="hidden md:flex items-center gap-2 px-2.5 py-1 rounded-lg bg-surface-900/70 border border-white/10 min-w-0">
              <span className="w-2 h-2 rounded-full bg-accent-cyan shrink-0" />
              <span className="text-xs font-mono font-bold text-accent-cyan shrink-0">{ticker}</span>
              {companyName && companyName !== ticker && (
                <span className="text-xs text-text-secondary truncate max-w-[180px]">{companyName}</span>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Center: Mode Switcher */}
      <div className="flex items-center p-1 rounded-xl bg-surface-900/90 border border-white/10 shrink-0">
        <button
          type="button"
          onClick={() => handleModeSwitch('graph')}
          className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-all cursor-pointer ${
            currentView === 'graph'
              ? 'bg-sky-500/20 text-sky-300 border border-sky-400/40'
              : 'text-text-secondary hover:text-white border border-transparent'
          }`}
        >
          <Network className="w-3.5 h-3.5" />
          <span>Knowledge Graph</span>
        </button>
        <button
          type="button"
          onClick={() => handleModeSwitch('news')}
          className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-all cursor-pointer ${
            currentView === 'news'
              ? 'bg-amber-500/20 text-amber-200 border border-amber-400/40'
              : 'text-text-secondary hover:text-white border border-transparent'
          }`}
        >
          <Newspaper className="w-3.5 h-3.5" />
          <span>News Intelligence</span>
        </button>
        <button
          type="button"
          onClick={() => handleModeSwitch('logistics')}
          className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-all cursor-pointer ${
            currentView === 'logistics'
              ? 'bg-emerald-500/20 text-emerald-200 border border-emerald-400/40'
              : 'text-text-secondary hover:text-white border border-transparent'
          }`}
        >
          <Radar className="w-3.5 h-3.5" />
          <span>Air &amp; Sea Radar</span>
        </button>
      </div>

      {/* Right: Real-Time API Cost Counter + Multi-Provider & Model Selector */}
      <div className="flex items-center gap-2.5 shrink-0">
        <CostCounter />
        <ModelSelector />
      </div>
    </header>
  );
}
