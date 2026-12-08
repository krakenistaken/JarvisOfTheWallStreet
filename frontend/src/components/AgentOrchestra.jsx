/**
 * AgentOrchestra – Reworked Multi-Agent AI Research Panel (100% English).
 * Responsive agent pill bar (zero overlap at any split width), spacious editorial report cards,
 * and clean command dispatcher.
 */

import { useState, useEffect, useRef } from 'react';
import {
  Brain,
  Landmark,
  Globe,
  ShieldAlert,
  Scale,
  Send,
  Square,
  Sparkles,
  ExternalLink,
  CheckCircle2,
  Loader2,
  AlertCircle,
  TrendingUp,
  TrendingDown,
  ArrowRight,
  MessageSquare,
  Copy,
  Check,
  Radar,
  FileText,
  ChevronRight,
  X,
} from 'lucide-react';

const AGENT_META = {
  director: {
    id: 'director',
    name: 'Jarvis',
    fullName: 'Jarvis Orchestrator',
    role: 'Research Director',
    icon: Brain,
    color: '#38bdf8',
    activePill: 'bg-sky-500/20 text-sky-200 border-sky-400/50',
  },
  sec_auditor: {
    id: 'sec_auditor',
    name: 'Lex SEC',
    fullName: 'Lex SEC',
    role: 'Forensic Filings Auditor',
    icon: Landmark,
    color: '#34d399',
    activePill: 'bg-emerald-500/20 text-emerald-200 border-emerald-400/50',
  },
  web_hunter: {
    id: 'web_hunter',
    name: 'Scout Web',
    fullName: 'Scout Web',
    role: 'Live Press & Catalyst Hunter',
    icon: Globe,
    color: '#c084fc',
    activePill: 'bg-purple-500/20 text-purple-200 border-purple-400/50',
  },
  moat_strategist: {
    id: 'moat_strategist',
    name: 'Vanguard',
    fullName: 'Vanguard Moat',
    role: 'Moat & Risk Strategist',
    icon: ShieldAlert,
    color: '#fb7185',
    activePill: 'bg-rose-500/20 text-rose-200 border-rose-400/50',
  },
  valuation_arbiter: {
    id: 'valuation_arbiter',
    name: 'Nexus',
    fullName: 'Nexus Arbiter',
    role: 'Valuation & Comps Arbiter',
    icon: Scale,
    color: '#fbbf24',
    activePill: 'bg-amber-500/20 text-amber-200 border-amber-400/50',
  },
};

const INITIAL_STATUSES = {
  director: { status: 'idle', task: 'Waiting for research prompt' },
  sec_auditor: { status: 'idle', task: 'Filings scanner ready' },
  web_hunter: { status: 'idle', task: 'Web & news radar ready' },
  moat_strategist: { status: 'idle', task: 'Competitive desk ready' },
  valuation_arbiter: { status: 'idle', task: 'Scenario model ready' },
};

export default function AgentOrchestra({ ticker, companyName }) {
  const [question, setQuestion] = useState('');
  const [running, setRunning] = useState(false);
  const [activeTab, setActiveTab] = useState('feed'); // 'feed' | 'report' | 'sources'
  const [selectedAgentFilter, setSelectedAgentFilter] = useState(null);
  const [copied, setCopied] = useState(false);

  const [agentStatuses, setAgentStatuses] = useState(INITIAL_STATUSES);
  const [feedEvents, setFeedEvents] = useState([]);
  const [finalReport, setFinalReport] = useState(null);
  const [allSources, setAllSources] = useState([]);
  const [suggestions, setSuggestions] = useState([]);

  const eventSourceRef = useRef(null);
  const feedEndRef = useRef(null);

  useEffect(() => {
    if (activeTab === 'feed' && feedEvents.length > 0) {
      feedEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [feedEvents, activeTab]);

  useEffect(() => {
    if (!ticker) return;
    fetch(`/api/orchestra/suggestions?ticker=${encodeURIComponent(ticker)}`)
      .then((r) => r.json())
      .then((data) => {
        if (Array.isArray(data.suggestions)) setSuggestions(data.suggestions);
      })
      .catch(() => {});
  }, [ticker]);

  useEffect(() => {
    return () => {
      eventSourceRef.current?.close();
    };
  }, []);

  const handleStartMission = (queryToRun) => {
    const q = (queryToRun || question).trim();
    if (!q || running) return;

    setRunning(true);
    setFinalReport(null);
    setAllSources([]);
    setActiveTab('feed');
    setFeedEvents([]);
    setSelectedAgentFilter(null);
    setAgentStatuses({
      director: { status: 'working', task: 'Planning research workflow...' },
      sec_auditor: { status: 'assigned', task: 'Awaiting assignment' },
      web_hunter: { status: 'assigned', task: 'Awaiting assignment' },
      moat_strategist: { status: 'assigned', task: 'Awaiting data' },
      valuation_arbiter: { status: 'assigned', task: 'Awaiting synthesis' },
    });

    if (eventSourceRef.current) {
      eventSourceRef.current.close();
    }

    const url = `/api/orchestra/stream?ticker=${encodeURIComponent(ticker)}&question=${encodeURIComponent(q)}&t=${Date.now()}`;
    const es = new EventSource(url);
    eventSourceRef.current = es;

    es.onmessage = (e) => {
      try {
        const event = JSON.parse(e.data);
        const { type } = event;
        const nowStr = new Date().toLocaleTimeString([], {
          hour: '2-digit',
          minute: '2-digit',
          second: '2-digit',
        });

        if (type === 'agent_status') {
          setAgentStatuses((prev) => ({
            ...prev,
            [event.agent_id]: {
              status: event.status,
              task: event.task,
            },
          }));
        } else if (type === 'agent_thought') {
          setFeedEvents((prev) => [
            ...prev,
            {
              id: `${Date.now()}-${Math.random()}`,
              kind: 'thought',
              agent_id: event.agent_id,
              message: event.message,
              time: nowStr,
            },
          ]);
        } else if (type === 'agent_message') {
          setFeedEvents((prev) => [
            ...prev,
            {
              id: `${Date.now()}-${Math.random()}`,
              kind: 'message',
              from_agent: event.from_agent,
              to_agent: event.to_agent,
              message: event.message,
              time: nowStr,
            },
          ]);
        } else if (type === 'director_plan') {
          setFeedEvents((prev) => [
            ...prev,
            {
              id: `${Date.now()}-${Math.random()}`,
              kind: 'plan',
              agent_id: 'director',
              plan: event.plan,
              time: nowStr,
            },
          ]);
        } else if (type === 'agent_finding') {
          setFeedEvents((prev) => [
            ...prev,
            {
              id: `${Date.now()}-${Math.random()}`,
              kind: 'finding',
              agent_id: event.agent_id,
              title: event.title,
              summary: event.summary,
              sources: event.sources || [],
              time: nowStr,
            },
          ]);
          if (event.sources && event.sources.length > 0) {
            setAllSources((prev) => {
              const urls = new Set(prev.map((s) => s.url));
              const additions = event.sources.filter((s) => s.url && !urls.has(s.url));
              return [...prev, ...additions];
            });
          }
        } else if (type === 'final_report') {
          setFinalReport(event.report);
          if (event.all_sources) {
            setAllSources(event.all_sources);
          }
          setActiveTab('report');
        } else if (type === 'complete') {
          setRunning(false);
          es.close();
        } else if (type === 'error') {
          setRunning(false);
          setFeedEvents((prev) => [
            ...prev,
            {
              id: `${Date.now()}-${Math.random()}`,
              kind: 'error',
              agent_id: 'director',
              message: event.message || 'An error occurred during analysis.',
              time: nowStr,
            },
          ]);
          es.close();
        }
      } catch (err) {
        console.error('SSE parse error:', err);
      }
    };

    es.onerror = () => {
      setRunning(false);
      es.close();
    };
  };

  const handleStopMission = () => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }
    setRunning(false);
  };

  const handleCopyReport = () => {
    if (!finalReport) return;
    const text = [
      `# ${finalReport.headline || ''}`,
      '',
      '## Executive Summary',
      finalReport.executive_summary || '',
      '',
      '## Bull Case',
      finalReport.bull_case || '',
      '',
      ...(finalReport.base_case ? ['## Base Case', finalReport.base_case, ''] : []),
      '## Bear Case',
      finalReport.bear_case || '',
      '',
      '## Strategic Verdict',
      finalReport.strategic_verdict || '',
    ].join('\n');
    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const displayEvents = selectedAgentFilter
    ? feedEvents.filter(
        (ev) => ev.agent_id === selectedAgentFilter || ev.from_agent === selectedAgentFilter
      )
    : feedEvents;

  // Find active status line to display cleanly below agent pills
  const highlightedAgentId =
    selectedAgentFilter ||
    Object.keys(agentStatuses).find((id) => agentStatuses[id]?.status === 'working');
  const highlightedMeta = highlightedAgentId ? AGENT_META[highlightedAgentId] : null;
  const highlightedState = highlightedAgentId ? agentStatuses[highlightedAgentId] : null;

  return (
    <div className="h-full flex flex-col bg-[#0c101a] border-l border-white/10 overflow-hidden select-text">
      {/* 1. Clean Header + Tabs */}
      <div className="px-5 py-3.5 border-b border-white/10 bg-surface-800/80 flex flex-wrap items-center justify-between gap-3 shrink-0">
        <div className="flex items-center gap-3 min-w-0">
          <div className="relative w-9 h-9 rounded-xl bg-sky-500/15 border border-sky-400/30 flex items-center justify-center shrink-0">
            <Brain className="w-4 h-4 text-sky-300" />
            {running && (
              <span className="absolute -top-0.5 -right-0.5 w-2.5 h-2.5 rounded-full bg-emerald-400 animate-ping" />
            )}
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-bold text-white tracking-tight truncate">
                Research Orchestra
              </h2>
              <span className="text-[11px] px-2 py-0.5 rounded-full bg-sky-500/15 text-sky-300 border border-sky-400/30 font-mono font-semibold shrink-0">
                5 Agents
              </span>
            </div>
            <div className="text-xs text-slate-400 truncate mt-0.5">
              {companyName || ticker}
            </div>
          </div>
        </div>

        {/* Segmented Tabs */}
        <div className="flex items-center gap-1 bg-surface-900/90 p-1 rounded-xl border border-white/10 text-xs shrink-0">
          <button
            type="button"
            onClick={() => setActiveTab('feed')}
            className={`px-3 py-1.5 rounded-lg font-semibold transition-all flex items-center gap-1.5 cursor-pointer ${
              activeTab === 'feed'
                ? 'bg-sky-500/20 text-sky-300 border border-sky-400/35'
                : 'text-slate-400 hover:text-white border border-transparent'
            }`}
          >
            <MessageSquare className="w-3.5 h-3.5" />
            <span>Live Feed</span>
            {feedEvents.length > 0 && (
              <span className="px-1.5 py-0.2 rounded-full bg-white/10 text-[11px] font-mono text-white">
                {feedEvents.length}
              </span>
            )}
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('report')}
            className={`px-3 py-1.5 rounded-lg font-semibold transition-all flex items-center gap-1.5 cursor-pointer ${
              activeTab === 'report'
                ? 'bg-purple-500/20 text-purple-200 border border-purple-400/35'
                : 'text-slate-400 hover:text-white border border-transparent'
            }`}
          >
            <FileText className="w-3.5 h-3.5" />
            <span>Report</span>
            {finalReport && <span className="w-2 h-2 rounded-full bg-emerald-400" />}
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('sources')}
            className={`px-3 py-1.5 rounded-lg font-semibold transition-all flex items-center gap-1.5 cursor-pointer ${
              activeTab === 'sources'
                ? 'bg-emerald-500/20 text-emerald-200 border border-emerald-400/35'
                : 'text-slate-400 hover:text-white border border-transparent'
            }`}
          >
            <ExternalLink className="w-3.5 h-3.5" />
            <span>Sources ({allSources.length})</span>
          </button>
        </div>
      </div>

      {/* 2. Responsive Agent Pill Strip (zero text collisions at any width) */}
      <div className="px-5 py-3 bg-surface-900/75 border-b border-white/10 shrink-0 space-y-2">
        <div className="flex flex-wrap items-center gap-2">
          {Object.entries(AGENT_META).map(([id, meta]) => {
            const Icon = meta.icon;
            const state = agentStatuses[id] || { status: 'idle', task: 'Ready' };
            const isWorking = state.status === 'working';
            const isCompleted = state.status === 'completed';
            const isSelected = selectedAgentFilter === id;

            return (
              <button
                key={id}
                type="button"
                onClick={() => setSelectedAgentFilter(isSelected ? null : id)}
                title={`${meta.fullName} — ${meta.role}: ${state.task}`}
                className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-semibold border transition-all cursor-pointer ${
                  isSelected
                    ? `${meta.activePill} shadow-sm`
                    : isWorking
                    ? `${meta.activePill} animate-pulse-glow`
                    : 'bg-surface-800/90 border-white/10 text-slate-300 hover:text-white hover:border-white/25'
                }`}
              >
                {isWorking ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin shrink-0" style={{ color: meta.color }} />
                ) : isCompleted ? (
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                ) : (
                  <Icon className="w-3.5 h-3.5 shrink-0" style={{ color: meta.color }} />
                )}
                <span>{meta.name}</span>
              </button>
            );
          })}

          {selectedAgentFilter && (
            <button
              type="button"
              onClick={() => setSelectedAgentFilter(null)}
              className="ml-auto inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs text-sky-300 hover:bg-sky-500/10 transition-colors cursor-pointer"
            >
              <X className="w-3.5 h-3.5" />
              <span>Clear filter</span>
            </button>
          )}
        </div>

        {highlightedMeta && highlightedState && (
          <div className="flex items-center gap-2 text-xs text-slate-300 bg-surface-800/70 border border-white/8 rounded-lg px-3 py-1.5">
            <span className="font-semibold text-white shrink-0">{highlightedMeta.fullName}</span>
            <span className="text-slate-500">·</span>
            <span className="text-slate-400 shrink-0">{highlightedMeta.role}</span>
            <span className="text-slate-500">—</span>
            <span className="truncate font-mono text-[12px]" style={{ color: highlightedMeta.color }}>
              {highlightedState.task}
            </span>
          </div>
        )}
      </div>

      {/* 3. Main Scrollable Content */}
      <div className="flex-1 min-h-0 overflow-y-auto p-5 space-y-4">
        {/* TAB 1: LIVE FEED */}
        {activeTab === 'feed' && (
          <div className="space-y-4">
            {feedEvents.length === 0 && !running && (
              <div className="max-w-xl mx-auto py-6 space-y-6">
                <div className="text-center space-y-3">
                  <div className="w-12 h-12 rounded-2xl bg-sky-500/12 border border-sky-400/30 flex items-center justify-center mx-auto">
                    <Radar className="w-6 h-6 text-sky-300" />
                  </div>
                  <h3 className="text-lg font-bold text-white tracking-tight">
                    Ready for Deep Research
                  </h3>
                  <p className="text-sm text-slate-300 leading-relaxed max-w-md mx-auto">
                    Ask any strategic or financial question about{' '}
                    <span className="text-white font-semibold">{companyName || ticker}</span>. Our
                    5-agent team will inspect filings, live news, competitive moats, and valuation
                    scenarios.
                  </p>
                </div>

                {suggestions.length > 0 && (
                  <div className="space-y-2.5">
                    <div className="text-xs font-semibold text-slate-400 uppercase tracking-wider px-1">
                      Suggested Research Prompts
                    </div>
                    <div className="space-y-2">
                      {suggestions.slice(0, 4).map((sug, i) => (
                        <button
                          key={i}
                          type="button"
                          onClick={() => {
                            setQuestion(sug);
                            handleStartMission(sug);
                          }}
                          className="w-full text-left p-3.5 rounded-xl bg-surface-800/90 hover:bg-surface-700 border border-white/10 hover:border-sky-400/40 text-[13px] leading-snug text-slate-200 hover:text-white transition-all flex items-center justify-between gap-3 group cursor-pointer"
                        >
                          <span>{sug}</span>
                          <ChevronRight className="w-4 h-4 text-slate-400 group-hover:text-sky-300 group-hover:translate-x-0.5 transition-all shrink-0" />
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Event Timeline */}
            {displayEvents.map((evt) => {
              const meta = AGENT_META[evt.agent_id || evt.from_agent] || AGENT_META.director;
              const Icon = meta.icon;

              return (
                <div
                  key={evt.id}
                  className="rounded-xl bg-surface-800/90 border border-white/10 p-4 space-y-3 animate-fade-in-up"
                >
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <div className="flex items-center gap-2 min-w-0 flex-wrap">
                      <div
                        className="w-6 h-6 rounded-lg flex items-center justify-center shrink-0"
                        style={{ backgroundColor: `${meta.color}22`, color: meta.color }}
                      >
                        <Icon className="w-3.5 h-3.5" />
                      </div>
                      <span className="font-bold text-white">{meta.fullName}</span>
                      <span className="text-[11px] px-2 py-0.5 rounded-md bg-surface-700 text-slate-300 font-medium">
                        {meta.role}
                      </span>
                      {evt.to_agent && (
                        <div className="flex items-center gap-1 text-slate-400 text-xs">
                          <ArrowRight className="w-3 h-3" />
                          <span className="text-slate-200">
                            {evt.to_agent === 'all' ? 'All Agents' : evt.to_agent}
                          </span>
                        </div>
                      )}
                    </div>
                    <span className="text-[11px] font-mono text-slate-400 shrink-0">{evt.time}</span>
                  </div>

                  {evt.kind === 'thought' && (
                    <div className="text-[13px] text-slate-300 flex items-start gap-2.5 bg-surface-900/70 p-3 rounded-lg border border-white/8">
                      <Loader2 className="w-4 h-4 text-sky-400 animate-spin shrink-0 mt-0.5" />
                      <p className="leading-relaxed">{evt.message}</p>
                    </div>
                  )}

                  {evt.kind === 'message' && (
                    <div className="text-[13px] text-slate-100 bg-sky-500/10 border border-sky-400/25 p-3 rounded-lg leading-relaxed">
                      {evt.message}
                    </div>
                  )}

                  {evt.kind === 'plan' && evt.plan && (
                    <div className="bg-surface-900/80 rounded-xl p-3.5 border border-sky-400/30 space-y-2.5">
                      <div className="text-sm font-bold text-sky-300 flex items-center gap-2">
                        <Sparkles className="w-4 h-4 shrink-0" />
                        <span>Objective: {evt.plan.objective}</span>
                      </div>
                      {evt.plan.director_directive && (
                        <p className="text-[13px] text-slate-300 leading-relaxed">
                          {evt.plan.director_directive}
                        </p>
                      )}
                      {Array.isArray(evt.plan.web_queries) && evt.plan.web_queries.length > 0 && (
                        <div className="flex flex-wrap gap-1.5 pt-1">
                          {evt.plan.web_queries.map((q, idx) => (
                            <span
                              key={idx}
                              className="px-2.5 py-1 rounded-md bg-purple-500/15 text-purple-200 border border-purple-400/25 text-xs font-mono"
                            >
                              {q}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  )}

                  {evt.kind === 'finding' && (
                    <div className="space-y-3">
                      <div className="text-sm font-bold text-white">{evt.title}</div>
                      <p className="text-[13px] text-slate-200 whitespace-pre-line leading-relaxed bg-surface-900/70 p-3.5 rounded-lg border border-white/8">
                        {evt.summary}
                      </p>

                      {evt.sources && evt.sources.length > 0 && (
                        <div className="space-y-1.5 pt-1">
                          <div className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">
                            Verified Sources
                          </div>
                          <div className="grid grid-cols-1 gap-1.5">
                            {evt.sources.map((src, sIdx) => (
                              <a
                                key={sIdx}
                                href={src.url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="flex items-center justify-between gap-3 p-2.5 rounded-lg bg-surface-900/80 hover:bg-surface-700 border border-white/8 hover:border-sky-400/35 transition-colors group"
                              >
                                <div className="min-w-0">
                                  <div className="text-xs font-semibold text-slate-100 group-hover:text-sky-300 truncate">
                                    {src.title}
                                  </div>
                                  <div className="text-[11px] text-slate-400 font-mono truncate mt-0.5">
                                    {src.url}
                                  </div>
                                </div>
                                <ExternalLink className="w-3.5 h-3.5 text-sky-400 shrink-0" />
                              </a>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  )}

                  {evt.kind === 'error' && (
                    <div className="text-[13px] text-rose-200 bg-rose-500/12 border border-rose-400/30 p-3 rounded-lg flex items-start gap-2.5">
                      <AlertCircle className="w-4 h-4 shrink-0 mt-0.5 text-rose-300" />
                      <span className="leading-relaxed">{evt.message}</span>
                    </div>
                  )}
                </div>
              );
            })}

            <div ref={feedEndRef} />
          </div>
        )}

        {/* TAB 2: EXECUTIVE REPORT */}
        {activeTab === 'report' && (
          <div className="space-y-4 animate-fade-in-up">
            {!finalReport ? (
              <div className="p-10 text-center rounded-2xl bg-surface-800/70 border border-white/10">
                <FileText className="w-9 h-9 text-slate-400 mx-auto mb-3" />
                <div className="text-base font-semibold text-white">No report generated yet</div>
                <div className="text-sm text-slate-400 mt-1">
                  Submit a research question below to generate an executive memo.
                </div>
              </div>
            ) : (
              <div className="rounded-2xl bg-surface-800/95 p-6 border border-sky-400/30 shadow-2xl space-y-6">
                {/* Report Header */}
                <div className="flex items-start justify-between gap-4 border-b border-white/10 pb-4">
                  <div className="space-y-2">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="text-[11px] px-2.5 py-0.5 rounded-md bg-sky-500/20 text-sky-300 font-bold border border-sky-400/30 font-mono uppercase tracking-wider">
                        IC Research Memo
                      </span>
                      {finalReport.verdict_badge && (
                        <span className="text-[11px] px-2.5 py-0.5 rounded-md bg-emerald-500/15 text-emerald-200 font-semibold border border-emerald-400/30">
                          {finalReport.verdict_badge}
                        </span>
                      )}
                      {finalReport.valuation_stance && (
                        <span className="text-[11px] px-2.5 py-0.5 rounded-md bg-amber-500/15 text-amber-200 font-semibold border border-amber-400/30">
                          Valuation: {finalReport.valuation_stance}
                        </span>
                      )}
                      {finalReport.moat_rating && (
                        <span className="text-[11px] px-2.5 py-0.5 rounded-md bg-rose-500/15 text-rose-200 font-semibold border border-rose-400/30">
                          Moat: {finalReport.moat_rating}
                        </span>
                      )}
                      {finalReport.confidence_score && (
                        <span className="text-xs text-slate-300 font-medium">
                          {finalReport.confidence_score}
                        </span>
                      )}
                    </div>
                    <h2 className="text-xl font-bold text-white leading-snug">
                      {finalReport.headline}
                    </h2>
                  </div>

                  <button
                    type="button"
                    onClick={handleCopyReport}
                    className="px-3 py-2 rounded-xl bg-surface-700 hover:bg-surface-600 text-slate-200 hover:text-white border border-white/10 transition-colors shrink-0 flex items-center gap-1.5 text-xs font-semibold cursor-pointer"
                  >
                    {copied ? <Check className="w-4 h-4 text-emerald-400" /> : <Copy className="w-4 h-4" />}
                    <span>{copied ? 'Copied' : 'Copy'}</span>
                  </button>
                </div>

                {/* Executive Summary */}
                <div className="space-y-2">
                  <div className="text-xs font-bold text-sky-300 uppercase tracking-wider flex items-center gap-1.5">
                    <Sparkles className="w-3.5 h-3.5" />
                    <span>Executive Summary</span>
                  </div>
                  <p className="text-sm text-slate-100 leading-relaxed whitespace-pre-line bg-surface-900/75 p-4 rounded-xl border border-white/10">
                    {finalReport.executive_summary}
                  </p>
                </div>

                {/* Live Peer Comps Table (from Nexus Arbiter) */}
                {Array.isArray(finalReport.peer_comps) && finalReport.peer_comps.length > 1 && (
                  <div className="space-y-2">
                    <div className="text-xs font-bold text-amber-300 uppercase tracking-wider flex items-center gap-1.5">
                      <Scale className="w-3.5 h-3.5" />
                      <span>Live Sector Peer Comps</span>
                    </div>
                    <div className="overflow-x-auto rounded-xl border border-white/10 bg-surface-900/75">
                      <table className="w-full text-left border-collapse text-xs font-mono">
                        <thead>
                          <tr className="border-b border-white/10 text-[11px] text-slate-400 uppercase">
                            <th className="py-2.5 px-3">Ticker</th>
                            <th className="py-2.5 px-2.5 text-right">Mkt Cap</th>
                            <th className="py-2.5 px-2.5 text-right">P/E</th>
                            <th className="py-2.5 px-2.5 text-right">Fwd P/E</th>
                            <th className="py-2.5 px-2.5 text-right">EV/EBITDA</th>
                            <th className="py-2.5 px-2.5 text-right">Gross Mgn</th>
                            <th className="py-2.5 px-2.5 text-right">Net Mgn</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-white/6">
                          {finalReport.peer_comps.map((row, rIdx) => (
                            <tr
                              key={rIdx}
                              className={row.is_target ? 'bg-sky-500/12 text-white font-semibold' : 'text-slate-300'}
                            >
                              <td className="py-2 px-3 flex items-center gap-1.5">
                                <span>{row.ticker}</span>
                                {row.is_target && (
                                  <span className="text-[10px] px-1.5 py-0.5 rounded bg-sky-500/25 text-sky-200 font-sans">
                                    TARGET
                                  </span>
                                )}
                              </td>
                              <td className="py-2 px-2.5 text-right">{row.market_cap}</td>
                              <td className="py-2 px-2.5 text-right">{row.trailing_pe}</td>
                              <td className="py-2 px-2.5 text-right">{row.forward_pe}</td>
                              <td className="py-2 px-2.5 text-right">{row.ev_to_ebitda}</td>
                              <td className="py-2 px-2.5 text-right">{row.gross_margin}</td>
                              <td className="py-2 px-2.5 text-right">{row.net_margin}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}

                {/* Key Takeaways */}
                {Array.isArray(finalReport.key_takeaways) && finalReport.key_takeaways.length > 0 && (
                  <div className="space-y-2">
                    <div className="text-xs font-bold text-slate-300 uppercase tracking-wider">
                      Key Findings &amp; Evidence
                    </div>
                    <div className="space-y-2">
                      {finalReport.key_takeaways.map((item, idx) => (
                        <div
                          key={idx}
                          className="flex items-start gap-3 p-3.5 rounded-xl bg-surface-900/65 border border-white/8 text-[13px] text-slate-100"
                        >
                          <div className="w-1.5 h-1.5 rounded-full bg-sky-400 mt-2 shrink-0" />
                          <span className="leading-relaxed">{item}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Bull vs Base vs Bear Scenarios */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-400/30 space-y-2">
                    <div className="text-sm font-bold text-emerald-300 flex items-center gap-2">
                      <TrendingUp className="w-4 h-4" />
                      <span>Bull Case</span>
                    </div>
                    <p className="text-[13px] text-emerald-50/90 leading-relaxed">
                      {finalReport.bull_case}
                    </p>
                  </div>

                  <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-400/30 space-y-2">
                    <div className="text-sm font-bold text-rose-300 flex items-center gap-2">
                      <TrendingDown className="w-4 h-4" />
                      <span>Bear Case</span>
                    </div>
                    <p className="text-[13px] text-rose-50/90 leading-relaxed">
                      {finalReport.bear_case}
                    </p>
                  </div>
                </div>

                {finalReport.base_case && (
                  <div className="p-4 rounded-xl bg-sky-500/8 border border-sky-400/25 space-y-1.5">
                    <div className="text-xs font-bold text-sky-300 uppercase tracking-wider">
                      Base Case (12-Month Consensus)
                    </div>
                    <p className="text-[13px] text-slate-200 leading-relaxed">
                      {finalReport.base_case}
                    </p>
                  </div>
                )}

                {/* Key Watchpoints */}
                {Array.isArray(finalReport.key_watchpoints) && finalReport.key_watchpoints.length > 0 && (
                  <div className="space-y-2">
                    <div className="text-xs font-bold text-slate-300 uppercase tracking-wider">
                      Key Watchpoints to Monitor
                    </div>
                    <div className="grid grid-cols-1 gap-2">
                      {finalReport.key_watchpoints.map((wp, idx) => (
                        <div
                          key={idx}
                          className="flex items-start gap-2.5 p-3 rounded-xl bg-surface-900/60 border border-white/8 text-[13px] text-slate-200"
                        >
                          <span className="text-amber-300 font-mono text-xs mt-0.5 shrink-0">0{idx + 1}</span>
                          <span className="leading-relaxed">{wp}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Strategic Verdict */}
                {finalReport.strategic_verdict && (
                  <div className="p-4 rounded-xl bg-amber-500/10 border border-amber-400/30 space-y-1.5">
                    <div className="text-xs font-bold text-amber-300 uppercase tracking-wider">
                      Strategic Verdict
                    </div>
                    <p className="text-sm text-amber-50 leading-relaxed font-medium">
                      {finalReport.strategic_verdict}
                    </p>
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* TAB 3: SOURCES */}
        {activeTab === 'sources' && (
          <div className="space-y-3 animate-fade-in-up">
            <div className="text-xs font-bold text-slate-400 uppercase tracking-wider">
              Verified Web &amp; Filing Sources ({allSources.length})
            </div>

            {allSources.length === 0 ? (
              <div className="p-10 text-center rounded-2xl bg-surface-800/70 border border-white/10">
                <Globe className="w-9 h-9 text-slate-400 mx-auto mb-3" />
                <div className="text-sm text-slate-300">
                  Sources discovered during agent research will appear here.
                </div>
              </div>
            ) : (
              <div className="space-y-2.5">
                {allSources.map((src, i) => (
                  <a
                    key={i}
                    href={src.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="block p-3.5 rounded-xl bg-surface-800/90 hover:bg-surface-700 border border-white/10 hover:border-sky-400/40 transition-all group"
                  >
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <span className="text-[13px] font-bold text-white group-hover:text-sky-300 transition-colors truncate">
                        {src.title || src.url}
                      </span>
                      <ExternalLink className="w-4 h-4 text-sky-400 shrink-0" />
                    </div>
                    {src.snippet && (
                      <p className="text-xs text-slate-300 line-clamp-2 mb-1.5 leading-relaxed">
                        {src.snippet}
                      </p>
                    )}
                    <div className="text-[11px] font-mono text-sky-400/80 truncate">
                      {src.url}
                    </div>
                  </a>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* 4. Clean Bottom Command Bar */}
      <div className="p-4 border-t border-white/10 bg-surface-800/95 shrink-0">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleStartMission();
          }}
          className="flex items-center gap-2.5"
        >
          <div className="relative flex-1">
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder={`Ask about ${ticker} (e.g. "How does AI CapEx impact margins?")...`}
              disabled={running}
              className="w-full pl-4 pr-9 py-2.5 rounded-xl bg-surface-900 border border-white/15 focus:border-sky-400/60 text-sm text-white placeholder:text-slate-400 focus:outline-none transition-colors"
            />
            {question && !running && (
              <button
                type="button"
                onClick={() => setQuestion('')}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-white cursor-pointer"
                aria-label="Clear prompt"
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </div>

          {running ? (
            <button
              type="button"
              onClick={handleStopMission}
              className="px-4 py-2.5 rounded-xl bg-rose-500/20 text-rose-200 hover:bg-rose-500/30 border border-rose-400/40 text-sm font-semibold flex items-center gap-2 transition-colors cursor-pointer shrink-0"
            >
              <Square className="w-3.5 h-3.5 fill-current" />
              <span>Stop</span>
            </button>
          ) : (
            <button
              type="submit"
              disabled={!question.trim()}
              className="px-4 py-2.5 rounded-xl bg-gradient-to-r from-sky-500 to-blue-600 hover:from-sky-400 hover:to-blue-500 disabled:opacity-40 disabled:cursor-not-allowed text-white text-sm font-semibold flex items-center gap-2 transition-all shadow-lg shadow-sky-500/20 cursor-pointer shrink-0"
            >
              <Send className="w-4 h-4" />
              <span>Analyze</span>
            </button>
          )}
        </form>
      </div>
    </div>
  );
}
