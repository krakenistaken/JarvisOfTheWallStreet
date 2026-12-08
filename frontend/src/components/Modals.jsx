/**
 * Modal components for node details and executive intelligence (100% English).
 */

import { useState, useEffect, useCallback } from 'react';
import {
  X,
  Loader2,
  User,
  ExternalLink,
  AlertCircle,
  Sparkles,
  Quote,
  TrendingUp,
  TrendingDown,
  Newspaper,
  Building2,
  BarChart2,
  RefreshCw,
  Clock,
  ShieldCheck,
  Briefcase,
  GraduationCap,
} from 'lucide-react';

function organizeSources(primaryUrl, primaryName, rawSources = [], liveNews = []) {
  const seen = new Set();
  const all = [];

  if (primaryUrl) {
    seen.add(primaryUrl);
    const isSec = primaryUrl.includes('sec.gov');
    const isTv = primaryUrl.includes('tradingview.com') || primaryUrl.includes('finance.yahoo');
    const type = isSec ? 'official' : isTv ? 'market' : 'web';
    all.push({
      title: primaryName || (isSec ? 'SEC EDGAR Filing' : 'Official Document'),
      url: primaryUrl,
      type,
      source: isSec ? 'SEC EDGAR' : isTv ? 'Market Data' : 'Official Source',
      isPrimary: true,
    });
  }

  if (Array.isArray(rawSources)) {
    for (const s of rawSources) {
      if (!s || !s.url || seen.has(s.url)) continue;
      seen.add(s.url);
      let t = s.type;
      const u = s.url.toLowerCase();
      if (!t) {
        if (u.includes('sec.gov')) {
          t = 'official';
        } else if (u.includes('tradingview.com') || u.includes('finance.yahoo')) {
          t = 'market';
        } else if (
          u.includes('google.com/rss') ||
          u.includes('news') ||
          u.includes('bloomberg') ||
          u.includes('reuters') ||
          u.includes('investing')
        ) {
          t = 'news';
        } else {
          t = 'web';
        }
      }
      all.push({
        ...s,
        type: t,
        source: s.source || s.source_name || (t === 'official' ? 'SEC EDGAR' : t === 'market' ? 'Market Data' : 'Press'),
      });
    }
  }

  if (Array.isArray(liveNews)) {
    for (const n of liveNews) {
      if (!n || !n.url || seen.has(n.url)) continue;
      seen.add(n.url);
      all.push({
        title: n.title,
        url: n.url,
        type: 'news',
        source: n.source || n.source_name || 'Google News',
        published: n.published,
      });
    }
  }

  const officials = all.filter((s) => s.type === 'official');
  const markets = all.filter((s) => s.type === 'market');
  const news = all.filter((s) => s.type === 'news');
  const others = all.filter((s) => s.type !== 'official' && s.type !== 'market' && s.type !== 'news');

  return { officials, markets, news, others, totalCount: all.length };
}

/* ═══════════════════════════════════════════
 *  DETAIL MODAL – Segment / Cost / Subsidiary / Competitor
 * ═══════════════════════════════════════════ */
export function DetailModal({ data, companyName, ticker, onClose }) {
  const [liveNews, setLiveNews] = useState([]);
  const [loadingNews, setLoadingNews] = useState(false);
  const [newsFetched, setNewsFetched] = useState(false);

  const itemName = data?.segment_name || data?.cost_name || data?.name || '';
  const compName = data?.company_name || companyName || ticker || '';

  const fetchLiveNews = useCallback(async () => {
    if (!compName && !itemName) return;
    setLoadingNews(true);
    try {
      const resp = await fetch('/api/node-news', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          company_name: compName,
          topic: itemName,
          max_results: 6,
        }),
      });
      if (resp.ok) {
        const result = await resp.json();
        setLiveNews(result.news || []);
      }
    } catch (err) {
      console.warn('Live news error:', err);
    } finally {
      setLoadingNews(false);
      setNewsFetched(true);
    }
  }, [compName, itemName]);

  useEffect(() => {
    setLiveNews([]);
    setNewsFetched(false);
    fetchLiveNews();
  }, [data, fetchLiveNews]);

  if (!data) return null;

  const { officials, markets, news, others, totalCount } = organizeSources(
    data.source_url,
    data.source_name,
    data.sources,
    liveNews
  );

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" onClick={onClose}>
      <div className="absolute inset-0 bg-black/70 backdrop-blur-sm" />
      <div
        className="relative bg-[#101624] rounded-2xl p-6 max-w-xl w-full max-h-[85vh] overflow-y-auto animate-fade-in-up border border-white/15 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <button
          type="button"
          onClick={onClose}
          className="absolute top-4 right-4 w-8 h-8 rounded-lg bg-surface-700 hover:bg-surface-600 flex items-center justify-center text-slate-300 hover:text-white transition-colors cursor-pointer"
        >
          <X className="w-4 h-4" />
        </button>

        <div className="flex items-start gap-2.5 mb-3 pr-10">
          <h3 className="text-xl font-bold text-white leading-snug">{itemName || 'Details'}</h3>
          {data.ticker && (
            <button
              type="button"
              onClick={() => window.open(`/?ticker=${data.ticker}`, '_blank')}
              className="inline-flex items-center gap-1 text-xs font-mono font-bold text-sky-300 bg-sky-500/15 hover:bg-sky-500/25 px-2.5 py-1 rounded-md border border-sky-400/30 transition-colors cursor-pointer shrink-0"
              title="Analyze this company in a new tab"
            >
              {data.ticker} <ExternalLink className="w-3 h-3" />
            </button>
          )}
        </div>

        {/* Badges */}
        <div className="flex flex-wrap gap-2 mb-5">
          {data.category && (
            <span className="text-xs px-2.5 py-1 rounded-lg bg-sky-500/15 text-sky-300 font-semibold border border-sky-400/30">
              {data.category}
            </span>
          )}
          {data.relationship && (
            <span className="text-xs px-2.5 py-1 rounded-lg bg-emerald-500/15 text-emerald-300 font-semibold border border-emerald-400/30">
              {data.relationship} {data.equity_share ? `(${data.equity_share})` : ''}
            </span>
          )}
          {data.competition_front && (
            <span className="text-xs px-2.5 py-1 rounded-lg bg-rose-500/15 text-rose-200 font-semibold border border-rose-400/30">
              Overlap: {data.competition_front}
            </span>
          )}
          {data.threat_level && (
            <span className="text-xs px-2.5 py-1 rounded-lg bg-amber-500/15 text-amber-200 font-semibold border border-amber-400/30">
              Threat: {data.threat_level}
            </span>
          )}
        </div>

        <div className="space-y-4">
          {data.description && (
            <div>
              <div className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-1">Overview</div>
              <p className="text-sm text-slate-200 leading-relaxed">{data.description}</p>
            </div>
          )}

          {data.market_context && (
            <div>
              <div className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-1">Market Context</div>
              <p className="text-sm text-slate-200 leading-relaxed">{data.market_context}</p>
            </div>
          )}

          {data.strategic_assessment && (
            <div className="bg-sky-500/10 border border-sky-400/25 rounded-xl p-4">
              <div className="text-xs font-bold text-sky-300 uppercase tracking-wider mb-1">Strategic Assessment</div>
              <p className="text-sm text-slate-100 leading-relaxed">{data.strategic_assessment}</p>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            {data.revenue_share && <DetailMetric label="Revenue Share" value={data.revenue_share} accent="text-amber-300" />}
            {data.growth_trend && <DetailMetric label="Growth Trend" value={data.growth_trend} />}
            {data.margin_quality && <DetailMetric label="Margin Quality" value={data.margin_quality} />}
            {data.magnitude && <DetailMetric label="Cost Magnitude" value={data.magnitude} />}
            {data.significance && <DetailMetric label="Strategic Importance" value={data.significance} />}
          </div>
        </div>

        {data.evidence_quote && (
          <div className="my-5 p-4 rounded-xl bg-surface-900 border-l-4 border-sky-400">
            <div className="flex items-center gap-1.5 text-xs font-bold text-sky-300 uppercase tracking-wider mb-1.5">
              <Quote className="w-3.5 h-3.5" />
              <span>Filing Evidence Quote</span>
            </div>
            <p className="text-xs text-slate-200 italic font-mono leading-relaxed">
              &ldquo;{data.evidence_quote}&rdquo;
            </p>
          </div>
        )}

        {totalCount > 0 && (
          <div className="pt-5 border-t border-white/10 mt-5 space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-xs font-bold text-sky-300 uppercase tracking-wider">
                <ShieldCheck className="w-4 h-4" />
                <span>Verified Sources ({totalCount})</span>
              </div>
              <button
                type="button"
                onClick={fetchLiveNews}
                disabled={loadingNews}
                className="flex items-center gap-1.5 text-xs text-slate-300 hover:text-sky-300 px-2.5 py-1 rounded-lg hover:bg-surface-700 transition-colors cursor-pointer"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${loadingNews ? 'animate-spin text-sky-400' : ''}`} />
                <span>{loadingNews ? 'Scanning...' : 'Refresh News'}</span>
              </button>
            </div>

            {officials.length > 0 && (
              <div className="space-y-1.5">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-emerald-300">
                  <Building2 className="w-3.5 h-3.5" />
                  <span>Official Filings</span>
                </div>
                {officials.map((s, idx) => (
                  <a
                    key={`off-${idx}`}
                    href={s.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="group flex items-center justify-between p-3 rounded-xl bg-emerald-500/10 hover:bg-emerald-500/20 border border-emerald-400/25 transition-colors text-xs"
                  >
                    <span className="text-white group-hover:text-emerald-200 font-medium truncate mr-3">{s.title}</span>
                    <span className="text-emerald-300 shrink-0 font-semibold flex items-center gap-1">
                      Open <ExternalLink className="w-3.5 h-3.5" />
                    </span>
                  </a>
                ))}
              </div>
            )}

            {markets.length > 0 && (
              <div className="space-y-1.5">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-sky-300">
                  <BarChart2 className="w-3.5 h-3.5" />
                  <span>Market Analytics</span>
                </div>
                {markets.map((s, idx) => (
                  <a
                    key={`mkt-${idx}`}
                    href={s.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="group flex items-center justify-between p-2.5 rounded-xl bg-sky-500/10 hover:bg-sky-500/20 border border-sky-400/25 text-xs transition-colors"
                  >
                    <span className="text-white truncate mr-3">{s.title}</span>
                    <ExternalLink className="w-3.5 h-3.5 text-sky-300 shrink-0" />
                  </a>
                ))}
              </div>
            )}

            <div className="space-y-1.5">
              <div className="flex items-center justify-between text-xs font-semibold text-rose-300">
                <div className="flex items-center gap-1.5">
                  <Newspaper className="w-3.5 h-3.5" />
                  <span>Recent Press &amp; News</span>
                </div>
                {loadingNews && (
                  <span className="text-xs text-slate-400 flex items-center gap-1">
                    <Loader2 className="w-3 h-3 animate-spin" /> Loading
                  </span>
                )}
              </div>

              {news.length > 0 ? (
                <div className="space-y-1.5">
                  {news.map((s, idx) => (
                    <a
                      key={`news-${idx}`}
                      href={s.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="group flex flex-col p-3 rounded-xl bg-surface-800 hover:bg-surface-700 border border-white/10 transition-colors text-xs"
                    >
                      <div className="flex items-start justify-between gap-2 mb-1">
                        <span className="text-white group-hover:text-sky-300 font-medium leading-snug line-clamp-2">
                          {s.title}
                        </span>
                        <ExternalLink className="w-3.5 h-3.5 text-slate-400 group-hover:text-sky-300 shrink-0 mt-0.5" />
                      </div>
                      <div className="flex items-center gap-2 text-[11px] text-slate-400">
                        <span className="font-semibold text-rose-200">{s.source || 'Google News'}</span>
                        {s.published && (
                          <span className="flex items-center gap-1 font-mono">
                            <Clock className="w-3 h-3" />
                            {s.published.split(' ').slice(0, 4).join(' ')}
                          </span>
                        )}
                      </div>
                    </a>
                  ))}
                </div>
              ) : (
                !loadingNews &&
                newsFetched && (
                  <div className="text-xs text-slate-400 p-3 rounded-xl bg-surface-800/60 border border-white/8">
                    No additional press coverage found for this item.
                  </div>
                )
              )}
            </div>

            {others.length > 0 && (
              <div className="space-y-1.5">
                {others.map((s, idx) => (
                  <a
                    key={`oth-${idx}`}
                    href={s.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex items-center justify-between p-2.5 rounded-xl bg-surface-800 hover:bg-surface-700 border border-white/10 text-xs text-slate-200 hover:text-white transition-colors"
                  >
                    <span className="truncate mr-2 font-mono">{s.title || s.url}</span>
                    <ExternalLink className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                  </a>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

function DetailMetric({ label, value, accent = 'text-white' }) {
  return (
    <div className="rounded-xl bg-surface-800 border border-white/8 px-3.5 py-2.5">
      <div className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">{label}</div>
      <div className={`text-sm font-semibold mt-0.5 ${accent}`}>{value}</div>
    </div>
  );
}

/* ═══════════════════════════════════════════
 *  PERSON INTEL MODAL – Institutional Executive Dossier
 * ═══════════════════════════════════════════ */
export function PersonIntelModal({ person, companyName, ticker, onClose }) {
  const [intel, setIntel] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [execNews, setExecNews] = useState([]);

  const compName = companyName || ticker || '';

  const loadDossier = useCallback(
    async (forceRefresh = false) => {
      if (!person) return;
      setLoading(true);
      setError(null);
      try {
        const res = await fetchPersonIntel(
          person.name,
          compName,
          person.title,
          ticker || '',
          forceRefresh
        );
        setIntel(res);
      } catch (e) {
        setError(e.message);
      } finally {
        setLoading(false);
      }
    },
    [person, compName, ticker]
  );

  useEffect(() => {
    if (!person) return;
    let cancelled = false;
    fetchPersonIntel(person.name, compName, person.title, ticker || '', false)
      .then((res) => {
        if (!cancelled) setIntel(res);
      })
      .catch((e) => {
        if (!cancelled) setError(e.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    fetch('/api/node-news', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        company_name: compName,
        topic: person.name,
        max_results: 5,
      }),
    })
      .then((r) => (r.ok ? r.json() : { news: [] }))
      .then((res) => {
        if (!cancelled) setExecNews(res.news || []);
      })
      .catch(() => {});

    return () => {
      cancelled = true;
    };
  }, [person, compName, ticker]);

  if (!person) return null;

  const { officials, news, others, totalCount } = organizeSources(
    person.source_url,
    person.source_name,
    intel?.sources,
    execNews
  );

  const dataSourcesUsed = Array.isArray(intel?.data_sources_used) ? intel.data_sources_used : [];
  const careerTimeline = Array.isArray(intel?.career_timeline) ? intel.career_timeline : [];
  const boards = Array.isArray(intel?.board_and_affiliations) ? intel.board_and_affiliations : [];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" onClick={onClose}>
      <div className="absolute inset-0 bg-black/75 backdrop-blur-sm" />
      <div
        className="relative bg-[#101624] rounded-2xl p-6 max-w-2xl w-full max-h-[88vh] overflow-y-auto animate-fade-in-up border border-purple-400/25 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="absolute top-4 right-4 flex items-center gap-2">
          <button
            type="button"
            onClick={() => loadDossier(true)}
            disabled={loading}
            title="Rescan SEC filings, Wikipedia & financial press"
            className="h-8 px-2.5 rounded-lg bg-surface-700 hover:bg-surface-600 flex items-center gap-1.5 text-xs font-semibold text-slate-200 hover:text-white transition-colors cursor-pointer disabled:opacity-40"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin text-purple-300' : ''}`} />
            <span>Refresh</span>
          </button>
          <button
            type="button"
            onClick={onClose}
            className="w-8 h-8 rounded-lg bg-surface-700 hover:bg-surface-600 flex items-center justify-center text-slate-300 hover:text-white transition-colors cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Header */}
        <div className="flex items-center gap-3.5 mb-4 pr-28">
          <div className="w-12 h-12 rounded-2xl bg-purple-500/15 flex items-center justify-center border border-purple-400/30 shrink-0">
            <User className="w-6 h-6 text-purple-300" />
          </div>
          <div className="min-w-0">
            <h3 className="text-xl font-bold text-white leading-snug">{person.name}</h3>
            <div className="text-sm text-slate-300">{person.title}</div>
            <div className="flex items-center gap-2 mt-1 flex-wrap">
              {person.role_type && (
                <span className="text-xs font-semibold text-purple-300">{person.role_type}</span>
              )}
              {intel?.is_cached && (
                <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-300 border border-emerald-400/25">
                  Cached (0 Tokens)
                </span>
              )}
            </div>
          </div>
        </div>

        {/* Active Evidence Badges */}
        {dataSourcesUsed.length > 0 && !loading && (
          <div className="flex flex-wrap items-center gap-1.5 mb-4">
            {dataSourcesUsed.map((src) => (
              <span
                key={src}
                className="inline-flex items-center gap-1 text-[11px] font-mono font-semibold px-2 py-0.5 rounded-md bg-sky-500/12 text-sky-300 border border-sky-400/25"
              >
                <ShieldCheck className="w-3 h-3" />
                <span>{src}</span>
              </span>
            ))}
          </div>
        )}

        {/* Insider Summary */}
        {person.insider_summary && (
          <div
            className={`p-3.5 rounded-xl mb-4 border flex items-center justify-between gap-3 text-xs ${
              person.insider_sentiment === 'positive'
                ? 'bg-emerald-500/10 border-emerald-400/30 text-emerald-200'
                : person.insider_sentiment === 'negative'
                ? 'bg-rose-500/10 border-rose-400/30 text-rose-200'
                : 'bg-surface-800 border-white/10 text-slate-200'
            }`}
          >
            <div className="flex items-center gap-2.5 min-w-0">
              {person.insider_sentiment === 'positive' && <TrendingUp className="w-4 h-4 text-emerald-400 shrink-0" />}
              {person.insider_sentiment === 'negative' && <TrendingDown className="w-4 h-4 text-rose-400 shrink-0" />}
              <div className="min-w-0">
                <div className="text-[11px] uppercase font-bold tracking-wider opacity-80">
                  SEC Form 4 Insider Activity
                </div>
                <div className="font-semibold text-white mt-0.5">{person.insider_summary}</div>
              </div>
            </div>
            {person.source_url && (
              <a
                href={person.source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="text-xs text-sky-300 hover:underline flex items-center gap-1 shrink-0 font-semibold"
              >
                Filing <ExternalLink className="w-3.5 h-3.5" />
              </a>
            )}
          </div>
        )}

        {loading && (
          <div className="flex flex-col items-center justify-center py-12 gap-3 text-center">
            <Loader2 className="w-8 h-8 text-purple-400 animate-spin" />
            <div>
              <div className="text-sm font-semibold text-white">Building Executive Dossier...</div>
              <div className="text-xs text-slate-400 mt-1">
                Cross-checking SEC DEF 14A proxy filings, Wikipedia biography, and financial press...
              </div>
            </div>
          </div>
        )}

        {error && (
          <div className="flex items-center gap-2.5 p-4 rounded-xl bg-rose-500/12 text-rose-200 border border-rose-400/30">
            <AlertCircle className="w-5 h-5 shrink-0" />
            <p className="text-sm">{error}</p>
          </div>
        )}

        {intel && !loading && (
          <div className="space-y-5">
            {intel.biography && (
              <div className="rounded-xl bg-surface-800/75 border border-white/10 p-4">
                <div className="text-xs font-bold text-purple-300 uppercase tracking-wider mb-1.5 flex items-center gap-1.5">
                  <Sparkles className="w-3.5 h-3.5" />
                  <span>Executive Biography</span>
                </div>
                <p className="text-sm text-slate-100 leading-relaxed">{intel.biography}</p>
              </div>
            )}

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {intel.current_role && (
                <div className="rounded-xl bg-surface-800/60 border border-white/8 p-3.5">
                  <div className="text-[11px] font-bold text-slate-400 uppercase tracking-wider mb-1 flex items-center gap-1.5">
                    <Briefcase className="w-3.5 h-3.5 text-sky-400" />
                    <span>Current Role &amp; Scope</span>
                  </div>
                  <p className="text-[13px] text-slate-200 leading-relaxed">{intel.current_role}</p>
                </div>
              )}

              {intel.education && (
                <div className="rounded-xl bg-surface-800/60 border border-white/8 p-3.5">
                  <div className="text-[11px] font-bold text-slate-400 uppercase tracking-wider mb-1 flex items-center gap-1.5">
                    <GraduationCap className="w-3.5 h-3.5 text-amber-400" />
                    <span>Education</span>
                  </div>
                  <p className="text-[13px] text-slate-200 leading-relaxed">{intel.education}</p>
                </div>
              )}
            </div>

            {careerTimeline.length > 0 && (
              <div>
                <div className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">
                  Career Timeline
                </div>
                <div className="space-y-2 border-l-2 border-purple-400/35 pl-3.5">
                  {careerTimeline.map((item, idx) => (
                    <div
                      key={idx}
                      className="rounded-xl bg-surface-800/55 border border-white/8 px-3.5 py-2.5 flex items-start justify-between gap-3"
                    >
                      <div className="min-w-0">
                        <div className="text-[13px] font-bold text-white">{item.role}</div>
                        <div className="text-xs text-slate-300 mt-0.5">{item.organization}</div>
                      </div>
                      {item.period && (
                        <span className="text-[11px] font-mono font-semibold text-purple-300 bg-purple-500/12 px-2 py-0.5 rounded-md border border-purple-400/25 shrink-0">
                          {item.period}
                        </span>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {boards.length > 0 && (
              <div>
                <div className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">
                  Board Seats &amp; Affiliations
                </div>
                <div className="flex flex-wrap gap-2">
                  {boards.map((b, i) => (
                    <span
                      key={i}
                      className="text-xs px-2.5 py-1 rounded-lg bg-surface-800 border border-white/10 text-slate-200 font-medium"
                    >
                      {b}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {Array.isArray(intel.notable_achievements) && intel.notable_achievements.length > 0 && (
              <div>
                <div className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-2">
                  Notable Achievements
                </div>
                <ul className="space-y-1.5">
                  {intel.notable_achievements.map((a, i) => (
                    <li
                      key={i}
                      className="text-[13px] text-slate-200 flex items-start gap-2.5 bg-surface-800/45 border border-white/6 rounded-lg px-3 py-2"
                    >
                      <span className="text-amber-400 mt-0.5 shrink-0">•</span>
                      <span className="leading-relaxed">{a}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {intel.recent_news && (
              <div>
                <div className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-1">
                  Recent Press &amp; Developments
                </div>
                <p className="text-sm text-slate-200 leading-relaxed">{intel.recent_news}</p>
              </div>
            )}

            {intel.governance_assessment && (
              <div className="rounded-xl bg-sky-500/10 border border-sky-400/25 p-4">
                <div className="text-xs font-bold text-sky-300 uppercase tracking-wider mb-1">
                  Governance &amp; Investor Takeaway
                </div>
                <p className="text-[13px] text-slate-100 leading-relaxed">
                  {intel.governance_assessment}
                </p>
              </div>
            )}

            {intel.confidence && (
              <div className="flex items-center justify-between pt-3 border-t border-white/10 text-xs">
                <div className="flex items-center gap-2">
                  <span className="text-slate-400">Verification Confidence:</span>
                  <span
                    className={`font-bold ${
                      intel.confidence === 'High'
                        ? 'text-emerald-300'
                        : intel.confidence === 'Medium'
                        ? 'text-amber-300'
                        : 'text-rose-300'
                    }`}
                  >
                    {intel.confidence}
                  </span>
                </div>
                {intel.source_quality && (
                  <span className="text-slate-400">
                    Source Depth: <strong className="text-white">{intel.source_quality}</strong>
                  </span>
                )}
              </div>
            )}

            {totalCount > 0 && (
              <div className="pt-4 border-t border-white/10 space-y-2.5">
                <div className="flex items-center gap-2 text-xs font-bold text-purple-300 uppercase tracking-wider">
                  <ShieldCheck className="w-4 h-4" />
                  <span>Verified Sources ({totalCount})</span>
                </div>

                {officials.map((s, i) => (
                  <a
                    key={`off-p-${i}`}
                    href={s.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="group flex items-center justify-between p-3 rounded-xl bg-emerald-500/10 hover:bg-emerald-500/20 border border-emerald-400/25 transition-colors text-xs"
                  >
                    <span className="text-white font-medium truncate mr-3">{s.title}</span>
                    <span className="text-emerald-300 shrink-0 flex items-center gap-1 font-semibold">
                      SEC Filing <ExternalLink className="w-3.5 h-3.5" />
                    </span>
                  </a>
                ))}

                {others.map((src, i) => (
                  <a
                    key={`oth-p-${i}`}
                    href={src.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex items-center justify-between p-2.5 rounded-xl bg-surface-800 hover:bg-surface-700 border border-white/10 text-xs text-slate-200 hover:text-white transition-colors"
                  >
                    <div className="flex items-center gap-2 min-w-0 mr-3">
                      <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-purple-500/15 text-purple-200 shrink-0">
                        {src.source || 'Web'}
                      </span>
                      <span className="truncate font-medium">{src.title || src.url}</span>
                    </div>
                    <ExternalLink className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                  </a>
                ))}

                {news.map((n, i) => (
                  <a
                    key={`news-p-${i}`}
                    href={n.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="group flex items-center justify-between p-2.5 rounded-xl bg-surface-800/70 hover:bg-surface-700 border border-white/10 text-xs transition-colors"
                  >
                    <div className="flex items-center gap-2 min-w-0 mr-3">
                      <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-rose-500/15 text-rose-200 shrink-0">
                        {n.source || 'Press'}
                      </span>
                      <span className="text-slate-100 group-hover:text-purple-200 font-medium truncate">
                        {n.title}
                      </span>
                    </div>
                    <ExternalLink className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                  </a>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

async function fetchPersonIntel(
  personName,
  companyName,
  personTitle,
  ticker = '',
  forceRefresh = false
) {
  const resp = await fetch('/api/person-intel', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      person_name: personName,
      company_name: companyName,
      person_title: personTitle || '',
      ticker: ticker || '',
      force_refresh: forceRefresh,
    }),
  });
  if (!resp.ok) throw new Error('Failed to load executive dossier.');
  const data = await resp.json();
  return data.person_intel;
}
