/**
 * Custom React Flow nodes for the Knowledge Graph.
 * Clean, spacious, high-legibility institutional card design — 100% English.
 */

import { Handle, Position } from '@xyflow/react';
import {
  Building2,
  Users,
  Swords,
  GitBranch,
  TrendingUp,
  TrendingDown,
  ExternalLink,
  Target,
  AlertTriangle,
  Zap,
  Crown,
  BadgeDollarSign,
  Factory,
  Info,
} from 'lucide-react';

function getInitials(name = '') {
  const parts = String(name).trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return '?';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

/* ═══════════════════════════════════════════
 *  ROOT NODE – Company Core
 * ═══════════════════════════════════════════ */
export function RootNode({ data }) {
  const d = data;
  const currencySymbol = d.currency_symbol || '$';
  const priceDisplay =
    typeof d.current_price === 'number'
      ? d.current_price.toFixed(2)
      : d.current_price || '0.00';

  return (
    <div className="w-[440px] rounded-2xl bg-[#111726] border border-sky-400/35 shadow-2xl shadow-black/60 overflow-hidden animate-fade-in-up cursor-default">
      <Handle type="source" position={Position.Right} className="!bg-sky-400 !w-3 !h-3 !border-2 !border-[#111726]" id="right" />
      <Handle type="source" position={Position.Bottom} className="!bg-sky-400 !w-3 !h-3 !border-2 !border-[#111726]" id="bottom" />
      <Handle type="source" position={Position.Left} className="!bg-sky-400 !w-3 !h-3 !border-2 !border-[#111726]" id="left" />
      <Handle type="source" position={Position.Top} className="!bg-sky-400 !w-3 !h-3 !border-2 !border-[#111726]" id="top" />

      {/* Top accent strip */}
      <div className="h-1 w-full bg-gradient-to-r from-sky-400 via-blue-500 to-purple-500" />

      <div className="p-5 space-y-4">
        {/* Header */}
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-11 h-11 rounded-xl bg-sky-500/15 border border-sky-400/25 flex items-center justify-center shrink-0">
              <Building2 className="w-5 h-5 text-sky-300" />
            </div>
            <div className="min-w-0">
              <h2 className="text-xl font-bold text-white leading-tight truncate">
                {d.company_name || d.ticker}
              </h2>
              <div className="flex items-center gap-2 mt-1">
                <span className="px-2 py-0.5 rounded-md bg-sky-500/15 border border-sky-400/30 text-xs font-mono font-bold text-sky-300">
                  {d.ticker}
                </span>
                <span className="text-xs text-slate-300 truncate">
                  {d.sector || 'US Equity'}
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Price Hero */}
        <div className="rounded-xl bg-[#0b101b] border border-white/10 px-4 py-3.5">
          <div className="flex items-baseline gap-2">
            <span className="text-3xl font-bold text-white font-mono tabular-nums tracking-tight">
              {currencySymbol}{priceDisplay}
            </span>
            <span className="text-xs font-mono font-semibold text-slate-400 uppercase">
              {d.currency || 'USD'}
            </span>
          </div>
          {d.industry && (
            <div className="text-xs text-slate-400 mt-1 truncate">{d.industry}</div>
          )}
        </div>

        {/* Financial Metrics Grid */}
        <div className="grid grid-cols-2 gap-2">
          <MetricRow label="Market Cap" value={d.market_cap_fmt} />
          <MetricRow label="Trailing P/E" value={typeof d.trailing_pe === 'number' ? d.trailing_pe.toFixed(1) : (d.trailing_pe || 'N/A')} />
          <MetricRow label="Forward P/E" value={typeof d.forward_pe === 'number' ? d.forward_pe.toFixed(1) : (d.forward_pe || 'N/A')} />
          <MetricRow label="Price / Book" value={typeof d.price_to_book === 'number' ? d.price_to_book.toFixed(2) : (d.price_to_book || 'N/A')} />
          <MetricRow label="EV / EBITDA" value={typeof d.ev_to_ebitda === 'number' ? d.ev_to_ebitda.toFixed(1) : (d.ev_to_ebitda || 'N/A')} />
          <MetricRow label="ROE" value={d.roe_fmt} />
          <MetricRow label="Gross Margin" value={d.gross_margins_fmt} />
          <MetricRow label="Net Margin" value={d.profit_margins_fmt} />
          <MetricRow label="Free Cash Flow" value={d.free_cash_flow_fmt} />
          <MetricRow label="Total Debt" value={d.total_debt_fmt} />
          <MetricRow label="Revenue" value={d.revenue_fmt} />
          <MetricRow label="EBITDA" value={d.ebitda_fmt} />
        </div>

        {/* Source Links */}
        <div className="flex items-center gap-2.5 pt-1">
          {d.source_url && (
            <a
              href={d.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="flex-1 flex items-center justify-center gap-1.5 py-2 px-3 rounded-xl bg-sky-500/12 hover:bg-sky-500/20 text-sky-300 border border-sky-400/30 transition-colors text-xs font-semibold truncate"
            >
              <span>SEC 10-K Filing</span>
              <ExternalLink className="w-3.5 h-3.5 shrink-0" />
            </a>
          )}
          <a
            href={`https://finance.yahoo.com/quote/${d.ticker}`}
            target="_blank"
            rel="noopener noreferrer"
            className="flex-1 flex items-center justify-center gap-1.5 py-2 px-3 rounded-xl bg-surface-700 hover:bg-surface-600 text-slate-200 hover:text-white border border-white/10 transition-colors text-xs font-semibold truncate"
          >
            <span>Yahoo Finance</span>
            <ExternalLink className="w-3.5 h-3.5 shrink-0" />
          </a>
        </div>
      </div>
    </div>
  );
}

function MetricRow({ label, value }) {
  return (
    <div className="flex justify-between items-center gap-2 bg-[#161e30] border border-white/6 rounded-lg px-3 py-2">
      <span className="text-xs text-slate-400 font-medium truncate">{label}</span>
      <span className="text-[13px] text-white font-mono font-semibold tabular-nums shrink-0">
        {value || 'N/A'}
      </span>
    </div>
  );
}

/* ═══════════════════════════════════════════
 *  BRANCH HEADER NODE – Category Pill
 * ═══════════════════════════════════════════ */
const branchConfig = {
  management: {
    icon: Users,
    color: '#c084fc',
    textColor: 'text-purple-200',
    bg: 'bg-purple-500/20',
    border: 'border-purple-400/35',
    label: 'Leadership & Board',
  },
  competitors: {
    icon: Swords,
    color: '#fb7185',
    textColor: 'text-rose-200',
    bg: 'bg-rose-500/20',
    border: 'border-rose-400/35',
    label: 'Key Competitors',
  },
  subsidiaries: {
    icon: GitBranch,
    color: '#34d399',
    textColor: 'text-emerald-200',
    bg: 'bg-emerald-500/20',
    border: 'border-emerald-400/35',
    label: 'Subsidiaries & Holdings',
  },
  revenue: {
    icon: TrendingUp,
    color: '#fbbf24',
    textColor: 'text-amber-200',
    bg: 'bg-amber-500/20',
    border: 'border-amber-400/35',
    label: 'Revenue Streams',
  },
  costs: {
    icon: TrendingDown,
    color: '#fb7185',
    textColor: 'text-rose-200',
    bg: 'bg-rose-500/20',
    border: 'border-rose-400/35',
    label: 'Costs & Risk Drivers',
  },
};

export function BranchHeaderNode({ data }) {
  const config = branchConfig[data.branch] || branchConfig.management;
  const Icon = config.icon;

  return (
    <div
      className={`rounded-xl px-4 py-3 min-w-[250px] bg-[#131929] border ${config.border} shadow-xl shadow-black/50 animate-fade-in-up cursor-default relative`}
    >
      <Handle type="target" position={Position.Left} id="left-target" style={{ background: config.color, width: 9, height: 9, border: 0 }} />
      <Handle type="source" position={Position.Left} id="left-source" style={{ background: config.color, width: 9, height: 9, border: 0 }} />
      <Handle type="target" position={Position.Right} id="right-target" style={{ background: config.color, width: 9, height: 9, border: 0 }} />
      <Handle type="source" position={Position.Right} id="right-source" style={{ background: config.color, width: 9, height: 9, border: 0 }} />
      <Handle type="target" position={Position.Top} id="top-target" style={{ background: config.color, width: 9, height: 9, border: 0 }} />
      <Handle type="source" position={Position.Bottom} id="bottom-source" style={{ background: config.color, width: 9, height: 9, border: 0 }} />

      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className={`w-8 h-8 rounded-lg ${config.bg} flex items-center justify-center shrink-0`} style={{ color: config.color }}>
            <Icon className="w-4 h-4" />
          </div>
          <span className={`text-sm font-bold tracking-tight ${config.textColor}`}>{config.label}</span>
        </div>
        {typeof data.count === 'number' && (
          <span className="px-2 py-0.5 rounded-full bg-white/8 text-xs font-mono font-semibold text-slate-300">
            {data.count}
          </span>
        )}
      </div>
    </div>
  );
}

/* ═══════════════════════════════════════════
 *  PERSON NODE – Executive / Board Member
 * ═══════════════════════════════════════════ */
export function PersonNode({ data }) {
  const roleLower = (data.role_type || '').toLowerCase();
  const isFounder = roleLower.includes('founder') || roleLower.includes('kurucu');
  const isCeo = Boolean(data.is_ceo);

  const badgeLabel = isCeo
    ? 'CEO'
    : isFounder
    ? 'Founder'
    : data.role_type && data.role_type.length <= 22
    ? data.role_type
    : null;

  const hasFooter =
    Boolean(data.insider_summary) || (data.total_pay_fmt && data.total_pay_fmt !== 'N/A');

  return (
    <div
      className="w-[300px] rounded-2xl bg-[#121827] border border-white/12 border-l-[3px] border-l-purple-400 p-4 hover:border-purple-400/60 hover:bg-[#171f33] shadow-xl shadow-black/45 transition-all duration-200 cursor-pointer group animate-fade-in-up relative"
      onClick={data.onClick}
      title="Click to inspect full biography, career history, and verified sources"
    >
      <Handle type="target" position={Position.Right} id="right" className="!bg-purple-400 !w-2.5 !h-2.5 !border-0" />
      <Handle type="target" position={Position.Left} id="left" className="!bg-purple-400 !w-2.5 !h-2.5 !border-0" />

      <div className="flex items-start gap-3">
        {/* Initials Avatar */}
        <div
          className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 font-bold text-sm border ${
            isCeo
              ? 'bg-amber-500/15 text-amber-300 border-amber-400/35'
              : isFounder
              ? 'bg-sky-500/15 text-sky-300 border-sky-400/35'
              : 'bg-purple-500/15 text-purple-200 border-purple-400/30'
          }`}
        >
          {isCeo || isFounder ? <Crown className="w-4 h-4" /> : getInitials(data.name)}
        </div>

        <div className="min-w-0 flex-1">
          <div className="flex items-start justify-between gap-2">
            <h3 className="text-[15px] font-bold text-white leading-snug group-hover:text-purple-200 transition-colors truncate">
              {data.name}
            </h3>
            {badgeLabel && (
              <span
                className={`px-2 py-0.5 rounded-md text-[11px] font-semibold shrink-0 border ${
                  isCeo
                    ? 'bg-amber-500/15 text-amber-200 border-amber-400/30'
                    : isFounder
                    ? 'bg-sky-500/15 text-sky-200 border-sky-400/30'
                    : 'bg-purple-500/15 text-purple-200 border-purple-400/25'
                }`}
              >
                {badgeLabel}
              </span>
            )}
          </div>

          <p className="text-[13px] text-slate-300 leading-snug line-clamp-2 mt-1">
            {data.title || 'Executive Leadership'}
          </p>
        </div>
      </div>

      {hasFooter && (
        <div className="mt-3 pt-2.5 border-t border-white/8 flex items-center justify-between gap-2">
          {data.insider_summary ? (
            <div
              className={`text-xs font-medium px-2 py-1 rounded-lg truncate inline-flex items-center gap-1.5 border max-w-full ${
                data.insider_sentiment === 'positive'
                  ? 'bg-emerald-500/12 text-emerald-300 border-emerald-400/30'
                  : data.insider_sentiment === 'negative'
                  ? 'bg-rose-500/12 text-rose-300 border-rose-400/30'
                  : 'bg-surface-700 text-slate-300 border-white/10'
              }`}
              title={data.insider_summary}
            >
              {data.insider_sentiment === 'positive' && <TrendingUp className="w-3.5 h-3.5 shrink-0" />}
              {data.insider_sentiment === 'negative' && <TrendingDown className="w-3.5 h-3.5 shrink-0" />}
              <span className="truncate">{data.insider_summary}</span>
            </div>
          ) : (
            <span className="text-xs text-slate-400">Compensation</span>
          )}

          {data.total_pay_fmt && data.total_pay_fmt !== 'N/A' && (
            <span className="text-xs font-mono font-bold text-emerald-300 shrink-0">
              {data.total_pay_fmt}
            </span>
          )}
        </div>
      )}
    </div>
  );
}

/* ═══════════════════════════════════════════
 *  COMPETITOR NODE
 * ═══════════════════════════════════════════ */
function getThreatBadge(level = '') {
  const l = String(level).toLowerCase();
  if (l.includes('high') || l.includes('yüksek')) {
    return { label: 'High Threat', cls: 'bg-rose-500/15 text-rose-200 border-rose-400/30' };
  }
  if (l.includes('med') || l.includes('orta')) {
    return { label: 'Medium Threat', cls: 'bg-amber-500/15 text-amber-200 border-amber-400/30' };
  }
  if (l.includes('low') || l.includes('düşük')) {
    return { label: 'Low Threat', cls: 'bg-emerald-500/15 text-emerald-200 border-emerald-400/30' };
  }
  return level ? { label: level, cls: 'bg-surface-700 text-slate-300 border-white/10' } : null;
}

export function CompetitorNode({ data }) {
  const isPublic = Boolean(data.is_public && data.ticker);
  const threat = getThreatBadge(data.threat_level);

  const handleClick = () => {
    if (isPublic) {
      window.open(`/?ticker=${encodeURIComponent(data.ticker)}`, '_blank');
    } else if (data.onShowDetail) {
      data.onShowDetail(data);
    }
  };

  return (
    <div
      className="w-[300px] rounded-2xl bg-[#121827] border border-white/12 border-l-[3px] border-l-rose-400 p-4 hover:border-rose-400/60 hover:bg-[#171f33] shadow-xl shadow-black/45 transition-all duration-200 cursor-pointer group animate-fade-in-up relative"
      onClick={handleClick}
      title={
        isPublic
          ? `Open ${data.name} (${data.ticker}) analysis in a new tab`
          : 'View competitive analysis and filing evidence'
      }
    >
      <Handle type="target" position={Position.Right} id="right" className="!bg-rose-400 !w-2.5 !h-2.5 !border-0" />
      <Handle type="target" position={Position.Left} id="left" className="!bg-rose-400 !w-2.5 !h-2.5 !border-0" />

      <div className="flex items-start gap-3">
        <div className="w-9 h-9 rounded-xl bg-rose-500/15 border border-rose-400/25 flex items-center justify-center shrink-0">
          <Target className="w-4 h-4 text-rose-300" />
        </div>

        <div className="min-w-0 flex-1">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-[15px] font-bold text-white leading-snug truncate group-hover:text-rose-200 transition-colors">
              {data.name}
            </h3>
            <div className="flex items-center gap-1 shrink-0">
              {isPublic ? (
                <span className="text-xs font-mono font-bold text-rose-200 bg-rose-500/15 px-2 py-0.5 rounded-md border border-rose-400/30 flex items-center gap-1">
                  {data.ticker}
                  <ExternalLink className="w-3 h-3" />
                </span>
              ) : (
                <span className="text-[11px] font-medium text-slate-300 bg-surface-700 px-2 py-0.5 rounded-md border border-white/10">
                  Private
                </span>
              )}
              {isPublic && data.onShowDetail && (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    data.onShowDetail(data);
                  }}
                  className="p-1 hover:bg-white/10 rounded-md text-slate-400 hover:text-white transition-colors"
                  title="View filing evidence & details"
                >
                  <Info className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>

          {data.competition_front && (
            <p className="text-[13px] text-slate-300 leading-relaxed mt-1.5 line-clamp-2">
              {data.competition_front}
            </p>
          )}
        </div>
      </div>

      {threat && (
        <div className="mt-3 pt-2.5 border-t border-white/8 flex items-center justify-between">
          <span className={`text-xs font-semibold px-2.5 py-0.5 rounded-md border ${threat.cls}`}>
            {threat.label}
          </span>
          <span className="text-xs text-slate-400">
            {isPublic ? 'Click to analyze →' : 'Click for details →'}
          </span>
        </div>
      )}
    </div>
  );
}

/* ═══════════════════════════════════════════
 *  SUBSIDIARY NODE
 * ═══════════════════════════════════════════ */
export function SubsidiaryNode({ data }) {
  const isPublic = Boolean(data.is_public && data.ticker);

  const handleClick = () => {
    if (isPublic) {
      window.open(`/?ticker=${encodeURIComponent(data.ticker)}`, '_blank');
    } else if (data.onShowDetail) {
      data.onShowDetail(data);
    }
  };

  return (
    <div
      className="w-[300px] rounded-2xl bg-[#121827] border border-white/12 border-l-[3px] border-l-emerald-400 p-4 hover:border-emerald-400/60 hover:bg-[#171f33] shadow-xl shadow-black/45 transition-all duration-200 cursor-pointer group animate-fade-in-up relative"
      onClick={handleClick}
      title={
        isPublic
          ? `Open ${data.name} (${data.ticker}) analysis in a new tab`
          : 'View subsidiary details & filing evidence'
      }
    >
      <Handle type="target" position={Position.Top} id="top" className="!bg-emerald-400 !w-2.5 !h-2.5 !border-0" />
      <Handle type="target" position={Position.Left} id="left" className="!bg-emerald-400 !w-2.5 !h-2.5 !border-0" />
      <Handle type="target" position={Position.Right} id="right" className="!bg-emerald-400 !w-2.5 !h-2.5 !border-0" />

      <div className="flex items-start gap-3">
        <div className="w-9 h-9 rounded-xl bg-emerald-500/15 border border-emerald-400/25 flex items-center justify-center shrink-0">
          {isPublic ? (
            <Factory className="w-4 h-4 text-emerald-300" />
          ) : (
            <GitBranch className="w-4 h-4 text-emerald-300" />
          )}
        </div>

        <div className="min-w-0 flex-1">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-[15px] font-bold text-white leading-snug truncate group-hover:text-emerald-200 transition-colors">
              {data.name}
            </h3>
            <div className="flex items-center gap-1 shrink-0">
              {isPublic ? (
                <span className="text-xs font-mono font-bold text-emerald-200 bg-emerald-500/15 px-2 py-0.5 rounded-md border border-emerald-400/30 flex items-center gap-1">
                  {data.ticker}
                  <ExternalLink className="w-3 h-3" />
                </span>
              ) : (
                <span className="text-[11px] font-medium text-slate-300 bg-surface-700 px-2 py-0.5 rounded-md border border-white/10">
                  Private
                </span>
              )}
              {isPublic && data.onShowDetail && (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    data.onShowDetail(data);
                  }}
                  className="p-1 hover:bg-white/10 rounded-md text-slate-400 hover:text-white transition-colors"
                  title="View filing evidence & details"
                >
                  <Info className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>

          {data.relationship && (
            <div className="text-xs text-sky-300 font-semibold mt-1">{data.relationship}</div>
          )}
          {data.description && (
            <p className="text-[13px] text-slate-300 leading-relaxed mt-1 line-clamp-2">
              {data.description}
            </p>
          )}
        </div>
      </div>
    </div>
  );
}

/* ═══════════════════════════════════════════
 *  REVENUE NODE
 * ═══════════════════════════════════════════ */
export function RevenueNode({ data }) {
  const trendLower = String(data.growth_trend || '').toLowerCase();
  const isGrowing = trendLower.includes('grow') || trendLower.includes('büyü') || trendLower.includes('up');
  const isDeclining = trendLower.includes('declin') || trendLower.includes('azal') || trendLower.includes('down');

  return (
    <div
      className="w-[300px] rounded-2xl bg-[#121827] border border-white/12 border-l-[3px] border-l-amber-400 p-4 hover:border-amber-400/60 hover:bg-[#171f33] shadow-xl shadow-black/45 transition-all duration-200 cursor-pointer group animate-fade-in-up relative"
      onClick={() => data.onShowDetail && data.onShowDetail(data)}
    >
      <Handle type="target" position={Position.Left} id="left" className="!bg-amber-400 !w-2.5 !h-2.5 !border-0" />

      <div className="flex items-start gap-3">
        <div className="w-9 h-9 rounded-xl bg-amber-500/15 border border-amber-400/25 flex items-center justify-center shrink-0">
          <BadgeDollarSign className="w-4 h-4 text-amber-300" />
        </div>

        <div className="min-w-0 flex-1">
          <h3 className="text-[15px] font-bold text-white leading-snug truncate group-hover:text-amber-200 transition-colors">
            {data.segment_name || data.name || 'Revenue Segment'}
          </h3>
          {data.revenue_share && (
            <div className="text-[13px] font-mono font-semibold text-amber-300 mt-1">
              {data.revenue_share}
            </div>
          )}
        </div>
      </div>

      {(data.growth_trend || data.margin_quality) && (
        <div className="mt-3 pt-2.5 border-t border-white/8 flex flex-wrap gap-2">
          {data.growth_trend && (
            <span
              className={`text-xs px-2.5 py-0.5 rounded-md font-semibold border ${
                isGrowing
                  ? 'bg-emerald-500/15 text-emerald-200 border-emerald-400/30'
                  : isDeclining
                  ? 'bg-rose-500/15 text-rose-200 border-rose-400/30'
                  : 'bg-surface-700 text-slate-200 border-white/10'
              }`}
            >
              {data.growth_trend}
            </span>
          )}
          {data.margin_quality && (
            <span className="text-xs px-2.5 py-0.5 rounded-md bg-surface-700 text-slate-200 border border-white/10 font-medium">
              {data.margin_quality}
            </span>
          )}
        </div>
      )}
    </div>
  );
}

/* ═══════════════════════════════════════════
 *  COST NODE
 * ═══════════════════════════════════════════ */
export function CostNode({ data }) {
  const catLower = String(data.category || '').toLowerCase();
  const isStrategic =
    catLower.includes('strategic') ||
    catLower.includes('r&d') ||
    catLower.includes('capex') ||
    catLower.includes('stratejik') ||
    catLower.includes('ar-ge');

  const trendLower = String(data.trend || '').toLowerCase();
  const isRising = trendLower.includes('ris') || trendLower.includes('increas') || trendLower.includes('art');
  const isFalling = trendLower.includes('fall') || trendLower.includes('decreas') || trendLower.includes('azal');

  return (
    <div
      className={`w-[300px] rounded-2xl bg-[#121827] border border-white/12 border-l-[3px] ${
        isStrategic ? 'border-l-sky-400 hover:border-sky-400/60' : 'border-l-rose-400 hover:border-rose-400/60'
      } p-4 hover:bg-[#171f33] shadow-xl shadow-black/45 transition-all duration-200 cursor-pointer group animate-fade-in-up relative`}
      onClick={() => data.onShowDetail && data.onShowDetail(data)}
    >
      <Handle type="target" position={Position.Left} id="left" className="!bg-rose-400 !w-2.5 !h-2.5 !border-0" />

      <div className="flex items-start gap-3">
        <div
          className={`w-9 h-9 rounded-xl border flex items-center justify-center shrink-0 ${
            isStrategic
              ? 'bg-sky-500/15 border-sky-400/25 text-sky-300'
              : 'bg-rose-500/15 border-rose-400/25 text-rose-300'
          }`}
        >
          {isStrategic ? <Zap className="w-4 h-4" /> : <AlertTriangle className="w-4 h-4" />}
        </div>

        <div className="min-w-0 flex-1">
          <h3 className="text-[15px] font-bold text-white leading-snug truncate">
            {data.cost_name || data.name || 'Cost Driver'}
          </h3>
          {data.category && (
            <div className={`text-xs font-semibold mt-1 ${isStrategic ? 'text-sky-300' : 'text-rose-300'}`}>
              {data.category}
            </div>
          )}
        </div>
      </div>

      {(data.magnitude || data.trend) && (
        <div className="mt-3 pt-2.5 border-t border-white/8 flex flex-wrap gap-2">
          {data.magnitude && (
            <span className="text-xs px-2.5 py-0.5 rounded-md bg-surface-700 text-slate-200 border border-white/10 font-medium">
              {data.magnitude}
            </span>
          )}
          {data.trend && (
            <span
              className={`text-xs px-2.5 py-0.5 rounded-md font-semibold border ${
                isRising
                  ? 'bg-rose-500/15 text-rose-200 border-rose-400/30'
                  : isFalling
                  ? 'bg-emerald-500/15 text-emerald-200 border-emerald-400/30'
                  : 'bg-surface-700 text-slate-200 border-white/10'
              }`}
            >
              {data.trend}
            </span>
          )}
        </div>
      )}
    </div>
  );
}

/* ═══════════════════════════════════════════
 *  LOADING NODE
 * ═══════════════════════════════════════════ */
export function LoadingNode({ data }) {
  return (
    <div className="rounded-2xl bg-[#121827] border border-white/12 px-4 py-3.5 min-w-[220px] animate-pulse">
      <Handle type="target" position={Position.Left} className="!bg-slate-400 !w-2.5 !h-2.5 !border-0" />
      <div className="flex items-center gap-3">
        <div className="w-5 h-5 border-2 border-sky-400/30 border-t-sky-400 rounded-full animate-spin" />
        <span className="text-sm text-slate-300 font-medium">{data.message || 'Analyzing...'}</span>
      </div>
    </div>
  );
}

export const nodeTypes = {
  root: RootNode,
  branchHeader: BranchHeaderNode,
  person: PersonNode,
  competitor: CompetitorNode,
  subsidiary: SubsidiaryNode,
  revenue: RevenueNode,
  cost: CostNode,
  loading: LoadingNode,
};
