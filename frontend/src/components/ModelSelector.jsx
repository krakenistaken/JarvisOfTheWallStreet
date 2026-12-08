/**
 * ModelSelector – Multi-provider & model selector with dedicated search bars
 * for providers and models, plus inline persistent API key management (100% English).
 */

import { useState, useEffect, useRef, useMemo, useCallback } from 'react';
import {
  ChevronDown,
  Check,
  Search,
  X,
  RefreshCw,
  Layers,
  Cpu,
  AlertCircle,
  KeyRound,
  Eye,
  EyeOff,
  Loader2,
  Trash2,
} from 'lucide-react';

const DEFAULT_PROVIDERS = [
  {
    id: 'orcarouter',
    name: 'OrcaRouter',
    description: 'OpenAI-compatible multi-model AI gateway',
    default_model: 'orcarouter/auto',
    configured: false,
    masked_key: '',
  },
];

const DEFAULT_MODELS = [
  'orcarouter/auto',
  'openai/gpt-4o',
  'openai/gpt-4o-mini',
  'anthropic/claude-3.5-sonnet',
  'google/gemini-2.5-pro',
  'google/gemini-2.5-flash',
  'deepseek/deepseek-chat',
  'deepseek/deepseek-reasoner',
];

export default function ModelSelector() {
  const [providers, setProviders] = useState(DEFAULT_PROVIDERS);
  const [activeProvider, setActiveProvider] = useState('orcarouter');
  const [models, setModels] = useState(DEFAULT_MODELS);
  const [activeModel, setActiveModel] = useState('orcarouter/auto');
  const [status, setStatus] = useState('online');
  const [statusMessage, setStatusMessage] = useState('');

  const [isOpen, setIsOpen] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [providerQuery, setProviderQuery] = useState('');
  const [modelQuery, setModelQuery] = useState('');

  const [apiKeyInput, setApiKeyInput] = useState('');
  const [showApiKey, setShowApiKey] = useState(false);
  const [isEditingKey, setIsEditingKey] = useState(false);
  const [isSavingKey, setIsSavingKey] = useState(false);
  const [keyFeedback, setKeyFeedback] = useState(null);

  const containerRef = useRef(null);

  const applyModelsResponse = useCallback((data, fallbackProviderId = null) => {
    if (Array.isArray(data.providers) && data.providers.length > 0) {
      setProviders(data.providers);
    }
    if (Array.isArray(data.models) && data.models.length > 0) {
      setModels(data.models);
    }
    if (data.active_provider) {
      setActiveProvider(data.active_provider);
    } else if (fallbackProviderId) {
      setActiveProvider(fallbackProviderId);
    }
    if (data.active_model) {
      setActiveModel(data.active_model);
    }
    setStatus(data.status || 'online');
    setStatusMessage(data.message || data.error || '');
  }, []);

  const fetchProviderModels = useCallback(
    async (providerId = null, refresh = false) => {
      setIsLoading(true);
      try {
        const params = new URLSearchParams();
        if (providerId) params.set('provider', providerId);
        if (refresh) params.set('refresh', 'true');
        const queryStr = params.toString() ? `?${params.toString()}` : '';
        const res = await fetch(`/api/models${queryStr}`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();
        applyModelsResponse(data, providerId);
      } catch {
        setStatus('offline');
        setStatusMessage('Unable to reach backend API server.');
      } finally {
        setIsLoading(false);
      }
    },
    [applyModelsResponse]
  );

  useEffect(() => {
    let cancelled = false;
    fetch('/api/models')
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((data) => {
        if (!cancelled) applyModelsResponse(data);
      })
      .catch(() => {
        if (!cancelled) {
          setStatus('offline');
          setStatusMessage('Unable to reach backend API server.');
        }
      });
    return () => {
      cancelled = true;
    };
  }, [applyModelsResponse]);

  useEffect(() => {
    if (!isOpen) return;

    const handleClickOutside = (e) => {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setIsOpen(false);
      }
    };
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') setIsOpen(false);
    };

    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [isOpen]);

  const currentProviderObj = useMemo(
    () => providers.find((p) => p.id === activeProvider) || providers[0] || DEFAULT_PROVIDERS[0],
    [providers, activeProvider]
  );

  const filteredProviders = useMemo(() => {
    const q = providerQuery.trim().toLowerCase();
    if (!q) return providers;
    return providers.filter(
      (p) =>
        p.name.toLowerCase().includes(q) ||
        p.id.toLowerCase().includes(q) ||
        (p.description && p.description.toLowerCase().includes(q))
    );
  }, [providers, providerQuery]);

  const filteredModels = useMemo(() => {
    const q = modelQuery.trim().toLowerCase();
    if (!q) return models;
    return models.filter((m) => m.toLowerCase().includes(q));
  }, [models, modelQuery]);

  const handleSelectProvider = async (provider) => {
    setActiveProvider(provider.id);
    setModelQuery('');
    setApiKeyInput('');
    setIsEditingKey(false);
    setKeyFeedback(null);

    const nextModel = provider.default_model || '';
    if (nextModel) setActiveModel(nextModel);

    try {
      const res = await fetch('/api/models/select', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ provider: provider.id, model_name: nextModel }),
      });
      if (res.ok) {
        const data = await res.json();
        if (data.active_model) setActiveModel(data.active_model);
      }
    } catch (e) {
      console.error('Failed to switch provider:', e);
    }

    await fetchProviderModels(provider.id, false);
  };

  const handleSelectModel = async (modelName) => {
    setActiveModel(modelName);
    setIsOpen(false);
    try {
      await fetch('/api/models/select', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ provider: activeProvider, model_name: modelName }),
      });
    } catch (e) {
      console.error('Failed to switch model:', e);
    }
  };

  const handleSaveApiKey = async (e) => {
    e.preventDefault();
    const trimmed = apiKeyInput.trim();
    if (!trimmed) return;

    setIsSavingKey(true);
    setKeyFeedback(null);
    try {
      const res = await fetch('/api/providers/api-key', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ provider: activeProvider, api_key: trimmed }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || 'Failed to save API key.');
      }
      applyModelsResponse(data, activeProvider);
      setApiKeyInput('');
      setShowApiKey(false);
      setIsEditingKey(false);
      if (data.status === 'online') {
        setKeyFeedback({ type: 'success', text: 'API key saved and verified.' });
      } else {
        setKeyFeedback({
          type: 'error',
          text: data.error || data.message || 'Key saved, but connection could not be verified.',
        });
      }
    } catch (err) {
      setKeyFeedback({ type: 'error', text: err.message || 'Error while saving API key.' });
    } finally {
      setIsSavingKey(false);
    }
  };

  const handleClearApiKey = async () => {
    setIsSavingKey(true);
    setKeyFeedback(null);
    try {
      const res = await fetch('/api/providers/api-key', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ provider: activeProvider, api_key: '' }),
      });
      const data = await res.json();
      if (res.ok) {
        applyModelsResponse(data, activeProvider);
        setApiKeyInput('');
        setIsEditingKey(true);
        setKeyFeedback({ type: 'success', text: 'API key removed.' });
      }
    } catch {
      setKeyFeedback({ type: 'error', text: 'Could not remove API key.' });
    } finally {
      setIsSavingKey(false);
    }
  };

  const statusDotClass =
    status === 'online'
      ? 'bg-emerald-400 shadow-sm shadow-emerald-400/50'
      : status === 'unconfigured'
      ? 'bg-amber-400'
      : 'bg-rose-400';

  const renderModelLabel = (modelId) => {
    const slashIdx = modelId.indexOf('/');
    if (slashIdx === -1) {
      return <span className="truncate">{modelId}</span>;
    }
    const vendor = modelId.slice(0, slashIdx + 1);
    const name = modelId.slice(slashIdx + 1);
    return (
      <span className="truncate">
        <span className="text-slate-400">{vendor}</span>
        <span>{name}</span>
      </span>
    );
  };

  const showKeyForm = !currentProviderObj.configured || isEditingKey;

  return (
    <div ref={containerRef} className="relative">
      {/* Trigger Button */}
      <button
        type="button"
        onClick={() => setIsOpen((prev) => !prev)}
        className="rounded-xl px-3 py-1.5 bg-surface-900/90 hover:bg-surface-700 flex items-center gap-2 border border-white/12 hover:border-sky-400/45 transition-all text-xs font-mono cursor-pointer max-w-[320px]"
        title={`${currentProviderObj.name} • ${activeModel}`}
      >
        <div className={`w-2 h-2 rounded-full shrink-0 ${statusDotClass}`} />
        <span className="px-1.5 py-0.5 rounded-md bg-sky-500/15 text-sky-300 text-[11px] font-semibold shrink-0">
          {currentProviderObj.name}
        </span>
        <span className="text-white font-semibold truncate">{activeModel}</span>
        <ChevronDown
          className={`w-3.5 h-3.5 text-slate-400 shrink-0 transition-transform duration-150 ${
            isOpen ? 'rotate-180 text-sky-300' : ''
          }`}
        />
      </button>

      {/* Dropdown Panel */}
      {isOpen && (
        <div className="absolute right-0 mt-2 w-[380px] max-w-[calc(100vw-2rem)] rounded-2xl bg-[#0f1420] border border-white/15 shadow-2xl shadow-black/70 animate-fade-in-up z-50 overflow-hidden">
          {/* 1. Provider Selector */}
          <div className="p-3.5 border-b border-white/10">
            <div className="flex items-center justify-between mb-2">
              <div className="flex items-center gap-1.5 text-[11px] uppercase font-bold text-slate-300 tracking-wider">
                <Layers className="w-3.5 h-3.5 text-sky-400" />
                <span>Provider</span>
              </div>
              <span className="text-[11px] font-mono text-slate-400">
                {filteredProviders.length}/{providers.length}
              </span>
            </div>

            <div className="relative mb-2">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                type="text"
                value={providerQuery}
                onChange={(e) => setProviderQuery(e.target.value)}
                placeholder="Search providers..."
                className="w-full pl-8 pr-7 py-2 rounded-lg bg-surface-800 border border-white/12 focus:border-sky-400/60 focus:outline-none text-xs text-white placeholder:text-slate-400 transition-colors"
              />
              {providerQuery && (
                <button
                  type="button"
                  onClick={() => setProviderQuery('')}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-white cursor-pointer"
                  aria-label="Clear provider search"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>

            <div className="max-h-28 overflow-y-auto space-y-1 pr-0.5">
              {filteredProviders.length === 0 ? (
                <div className="text-center py-3 text-xs text-slate-400">
                  No matching providers found.
                </div>
              ) : (
                filteredProviders.map((p) => {
                  const isSelected = p.id === activeProvider;
                  return (
                    <button
                      key={p.id}
                      type="button"
                      onClick={() => handleSelectProvider(p)}
                      className={`w-full flex items-center justify-between gap-2 px-3 py-2 rounded-xl text-left transition-all cursor-pointer border ${
                        isSelected
                          ? 'bg-sky-500/15 border-sky-400/40 text-white'
                          : 'bg-surface-800/60 border-transparent hover:bg-surface-700 text-slate-300 hover:text-white'
                      }`}
                    >
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-bold truncate">{p.name}</span>
                          <span
                            className={`text-[10px] px-1.5 py-0.5 rounded-full font-mono font-semibold ${
                              p.configured
                                ? 'bg-emerald-500/15 text-emerald-300'
                                : 'bg-amber-500/15 text-amber-200'
                            }`}
                          >
                            {p.configured ? 'Connected' : 'Key Required'}
                          </span>
                        </div>
                        {p.description && (
                          <div className="text-[11px] text-slate-400 truncate mt-0.5">
                            {p.description}
                          </div>
                        )}
                      </div>
                      {isSelected && <Check className="w-4 h-4 text-sky-300 shrink-0" />}
                    </button>
                  );
                })
              )}
            </div>
          </div>

          {/* 2. API Key Configuration */}
          <div className="p-3.5 border-b border-white/10 bg-surface-800/50">
            <div className="flex items-center justify-between mb-2">
              <div className="flex items-center gap-1.5 text-[11px] uppercase font-bold text-slate-300 tracking-wider">
                <KeyRound className="w-3.5 h-3.5 text-amber-400" />
                <span>{currentProviderObj.name} API Key</span>
              </div>
              {currentProviderObj.configured && !isEditingKey && (
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setIsEditingKey(true);
                      setKeyFeedback(null);
                    }}
                    className="text-xs text-sky-300 hover:underline font-medium cursor-pointer"
                  >
                    Change
                  </button>
                  <button
                    type="button"
                    onClick={handleClearApiKey}
                    disabled={isSavingKey}
                    className="p-1 rounded-md text-slate-400 hover:text-rose-300 hover:bg-rose-500/10 transition-colors cursor-pointer"
                    title="Remove API key"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              )}
              {currentProviderObj.configured && isEditingKey && (
                <button
                  type="button"
                  onClick={() => {
                    setIsEditingKey(false);
                    setApiKeyInput('');
                    setKeyFeedback(null);
                  }}
                  className="text-xs text-slate-400 hover:text-white cursor-pointer"
                >
                  Cancel
                </button>
              )}
            </div>

            {showKeyForm ? (
              <form onSubmit={handleSaveApiKey} className="flex items-center gap-2">
                <div className="relative flex-1">
                  <input
                    type={showApiKey ? 'text' : 'password'}
                    value={apiKeyInput}
                    onChange={(e) => setApiKeyInput(e.target.value)}
                    placeholder="Paste sk-orca-... API key"
                    autoComplete="off"
                    className="w-full pl-3 pr-8 py-2 rounded-lg bg-surface-900 border border-white/12 focus:border-amber-400/60 focus:outline-none text-xs font-mono text-white placeholder:text-slate-400 transition-colors"
                  />
                  <button
                    type="button"
                    onClick={() => setShowApiKey((v) => !v)}
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-white cursor-pointer"
                    title={showApiKey ? 'Hide' : 'Show'}
                  >
                    {showApiKey ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                  </button>
                </div>
                <button
                  type="submit"
                  disabled={!apiKeyInput.trim() || isSavingKey}
                  className="px-3.5 py-2 rounded-lg bg-sky-500 hover:bg-sky-400 text-surface-900 text-xs font-bold disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer flex items-center gap-1.5 shrink-0"
                >
                  {isSavingKey && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                  <span>Save</span>
                </button>
              </form>
            ) : (
              <div className="flex items-center justify-between px-3 py-2 rounded-lg bg-surface-900 border border-emerald-400/25">
                <span className="text-xs font-mono text-emerald-300 truncate">
                  {currentProviderObj.masked_key || '••••••••••••'}
                </span>
                <span className="text-[11px] font-semibold text-emerald-400 shrink-0 ml-2">
                  Active
                </span>
              </div>
            )}

            {keyFeedback && (
              <div
                className={`mt-2 text-xs leading-snug px-2.5 py-1.5 rounded-lg border ${
                  keyFeedback.type === 'success'
                    ? 'bg-emerald-500/10 border-emerald-400/30 text-emerald-200'
                    : 'bg-rose-500/10 border-rose-400/30 text-rose-200'
                }`}
              >
                {keyFeedback.text}
              </div>
            )}
          </div>

          {/* 3. Model Selector */}
          <div className="p-3.5">
            <div className="flex items-center justify-between mb-2">
              <div className="flex items-center gap-1.5 text-[11px] uppercase font-bold text-slate-300 tracking-wider">
                <Cpu className="w-3.5 h-3.5 text-purple-400" />
                <span>Model ({currentProviderObj.name})</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="text-[11px] font-mono text-slate-400">
                  {filteredModels.length}/{models.length}
                </span>
                <button
                  type="button"
                  onClick={() => fetchProviderModels(activeProvider, true)}
                  disabled={isLoading}
                  className="p-1 rounded-md text-slate-400 hover:text-sky-300 hover:bg-white/5 transition-colors cursor-pointer disabled:opacity-50"
                  title="Refresh model list"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin text-sky-400' : ''}`} />
                </button>
              </div>
            </div>

            <div className="relative mb-2">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                type="text"
                value={modelQuery}
                onChange={(e) => setModelQuery(e.target.value)}
                placeholder="Search models (e.g. auto, claude, gpt, gemini)..."
                className="w-full pl-8 pr-7 py-2 rounded-lg bg-surface-800 border border-white/12 focus:border-sky-400/60 focus:outline-none text-xs text-white placeholder:text-slate-400 transition-colors"
              />
              {modelQuery && (
                <button
                  type="button"
                  onClick={() => setModelQuery('')}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-white cursor-pointer"
                  aria-label="Clear model search"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>

            <div className="max-h-56 overflow-y-auto space-y-1 pr-0.5">
              {filteredModels.length === 0 ? (
                <div className="text-center py-6 text-xs text-slate-400">
                  No models matched “{modelQuery}”.
                </div>
              ) : (
                filteredModels.map((m) => {
                  const isSelected = activeModel === m;
                  return (
                    <button
                      key={m}
                      type="button"
                      onClick={() => handleSelectModel(m)}
                      className={`w-full flex items-center justify-between gap-2 px-3 py-2 rounded-lg text-xs font-mono transition-all text-left cursor-pointer ${
                        isSelected
                          ? 'bg-sky-500/15 text-sky-200 font-bold border border-sky-400/35'
                          : 'text-slate-200 hover:bg-surface-700 hover:text-white border border-transparent'
                      }`}
                    >
                      {renderModelLabel(m)}
                      {isSelected && <Check className="w-3.5 h-3.5 text-sky-300 shrink-0" />}
                    </button>
                  );
                })
              )}
            </div>
          </div>

          {statusMessage && status !== 'online' && !keyFeedback && (
            <div
              className={`px-3.5 py-2.5 border-t text-xs flex items-start gap-2 ${
                status === 'unconfigured'
                  ? 'bg-amber-500/10 border-amber-400/25 text-amber-200'
                  : 'bg-rose-500/10 border-rose-400/25 text-rose-200'
              }`}
            >
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span className="leading-snug">{statusMessage}</span>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
