/**
 * AnalysisWorkspace – Resizable Split-Screen Workspace with non-overlapping TopNav.
 * Left Pane: Interactive Fundamental Knowledge Graph (React Flow)
 * Center: Draggable Divider Bar (Drag to resize, double-click to reset 50/50)
 * Right Pane: Multi-Agent AI Research Orchestra
 */

import { useState, useCallback, useRef } from 'react';
import TopNav from './TopNav';
import KnowledgeGraph from './KnowledgeGraph';
import AgentOrchestra from './AgentOrchestra';
import { GripVertical } from 'lucide-react';

export default function AnalysisWorkspace({ ticker, onViewChange, onNewSearch }) {
  const [splitPercent, setSplitPercent] = useState(55);
  const [companyName, setCompanyName] = useState(ticker);
  const [isDragging, setIsDragging] = useState(false);
  const containerRef = useRef(null);

  const handleMouseDown = useCallback((e) => {
    e.preventDefault();
    setIsDragging(true);
    document.body.style.cursor = 'col-resize';
    document.body.style.userSelect = 'none';

    const onMouseMove = (moveEvent) => {
      if (!containerRef.current) return;
      const rect = containerRef.current.getBoundingClientRect();
      const relativeX = moveEvent.clientX - rect.left;
      const newPercent = (relativeX / rect.width) * 100;
      setSplitPercent(Math.min(78, Math.max(25, newPercent)));
    };

    const onMouseUp = () => {
      setIsDragging(false);
      document.body.style.cursor = '';
      document.body.style.userSelect = '';
      window.removeEventListener('mousemove', onMouseMove);
      window.removeEventListener('mouseup', onMouseUp);
    };

    window.addEventListener('mousemove', onMouseMove);
    window.addEventListener('mouseup', onMouseUp);
  }, []);

  const handleTouchStart = useCallback(() => {
    setIsDragging(true);

    const onTouchMove = (moveEvent) => {
      if (!containerRef.current || !moveEvent.touches[0]) return;
      const rect = containerRef.current.getBoundingClientRect();
      const relativeX = moveEvent.touches[0].clientX - rect.left;
      const newPercent = (relativeX / rect.width) * 100;
      setSplitPercent(Math.min(78, Math.max(25, newPercent)));
    };

    const onTouchEnd = () => {
      setIsDragging(false);
      window.removeEventListener('touchmove', onTouchMove);
      window.removeEventListener('touchend', onTouchEnd);
    };

    window.addEventListener('touchmove', onTouchMove);
    window.addEventListener('touchend', onTouchEnd);
  }, []);

  return (
    <div className="w-screen h-screen flex flex-col bg-surface-900 overflow-hidden">
      {/* Persistent Top Navigation (zero overlap with panes) */}
      <TopNav
        ticker={ticker}
        companyName={companyName}
        activeView="graph"
        onViewChange={onViewChange}
        onNewSearch={onNewSearch}
      />

      {/* Split-Screen Workspace */}
      <div
        ref={containerRef}
        className="flex-1 min-h-0 flex overflow-hidden relative select-none"
      >
        {isDragging && (
          <div className="absolute inset-0 z-50 cursor-col-resize pointer-events-auto" />
        )}

        {/* Left Pane: Knowledge Graph */}
        <div
          style={{ width: `${splitPercent}%` }}
          className="h-full relative overflow-hidden shrink-0"
        >
          <KnowledgeGraph
            ticker={ticker}
            companyName={companyName}
            onCompanyNameChange={setCompanyName}
          />
        </div>

        {/* Center Draggable Divider */}
        <div
          onMouseDown={handleMouseDown}
          onTouchStart={handleTouchStart}
          onDoubleClick={() => setSplitPercent(50)}
          title="Drag to resize panels (double-click to reset 50/50)"
          className={`group relative w-3 -mx-1.5 h-full z-30 cursor-col-resize flex items-center justify-center shrink-0 transition-colors ${
            isDragging ? 'bg-sky-500/20' : 'hover:bg-sky-500/10'
          }`}
        >
          <div
            className={`w-px h-full transition-all duration-150 ${
              isDragging
                ? 'bg-accent-cyan w-0.5 shadow-[0_0_12px_rgba(56,189,248,0.8)]'
                : 'bg-white/12 group-hover:bg-sky-400/70'
            }`}
          />
          <div
            className={`absolute z-40 rounded-full px-0.5 py-2.5 transition-all flex items-center justify-center border shadow-lg ${
              isDragging
                ? 'bg-accent-cyan text-surface-900 border-sky-300 scale-110'
                : 'bg-surface-800 text-text-muted border-white/15 group-hover:text-accent-cyan group-hover:border-sky-400/50'
            }`}
          >
            <GripVertical className="w-3.5 h-3.5" />
          </div>

          {isDragging && (
            <div className="absolute top-4 z-50 px-2.5 py-1 rounded-lg bg-surface-900 border border-sky-400/40 text-xs font-mono font-semibold text-accent-cyan shadow-xl pointer-events-none whitespace-nowrap">
              {Math.round(splitPercent)}% │ {Math.round(100 - splitPercent)}%
            </div>
          )}
        </div>

        {/* Right Pane: AI Research Orchestra */}
        <div
          style={{ width: `${100 - splitPercent}%` }}
          className="h-full relative overflow-hidden shrink-0"
        >
          <AgentOrchestra
            ticker={ticker}
            companyName={companyName}
          />
        </div>

        {/* Floating Split Preset Pill */}
        <div className="absolute bottom-4 left-1/2 -translate-x-1/2 z-20 flex items-center gap-1 p-1 rounded-xl bg-surface-800/95 backdrop-blur-md border border-white/15 shadow-2xl text-xs">
          <button
            type="button"
            onClick={() => setSplitPercent(65)}
            className={`px-3 py-1.5 rounded-lg transition-all font-semibold cursor-pointer ${
              splitPercent > 58
                ? 'bg-sky-500/20 text-sky-300 border border-sky-400/40'
                : 'text-text-secondary hover:text-white border border-transparent'
            }`}
            title="Graph-focused layout (65% / 35%)"
          >
            Graph
          </button>
          <button
            type="button"
            onClick={() => setSplitPercent(50)}
            className={`px-3 py-1.5 rounded-lg transition-all font-semibold cursor-pointer ${
              splitPercent >= 45 && splitPercent <= 58
                ? 'bg-white/12 text-white border border-white/20'
                : 'text-text-secondary hover:text-white border border-transparent'
            }`}
            title="Balanced layout (50% / 50%)"
          >
            50 / 50
          </button>
          <button
            type="button"
            onClick={() => setSplitPercent(35)}
            className={`px-3 py-1.5 rounded-lg transition-all font-semibold cursor-pointer ${
              splitPercent < 45
                ? 'bg-purple-500/20 text-purple-300 border border-purple-400/40'
                : 'text-text-secondary hover:text-white border border-transparent'
            }`}
            title="Agents-focused layout (35% / 65%)"
          >
            Agents
          </button>
        </div>
      </div>
    </div>
  );
}
