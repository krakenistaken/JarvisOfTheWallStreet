import { useState, useEffect } from 'react';
import SearchScreen from './components/SearchScreen';
import AnalysisWorkspace from './components/AnalysisWorkspace';
import NewsIntelligenceHub from './components/NewsIntelligenceHub';
import LogisticsIntelHub from './components/logistics/LogisticsIntelHub';
import TopNav from './components/TopNav';
import ErrorBoundary from './components/ErrorBoundary';

function getURLState() {
  const params = new URLSearchParams(window.location.search);
  return {
    ticker: params.get('ticker')?.toUpperCase().trim() || null,
    view: params.get('view') || 'graph',
  };
}

export default function App() {
  const [{ ticker, view }, setRouteState] = useState(getURLState);
  const [version, setVersion] = useState(0);

  // Listen for URL changes (popstate)
  useEffect(() => {
    const handlePopState = () => {
      setRouteState(getURLState());
      setVersion((v) => v + 1);
    };
    window.addEventListener('popstate', handlePopState);
    return () => window.removeEventListener('popstate', handlePopState);
  }, []);

  const handleSearch = (newTicker, targetMode = 'graph') => {
    const upper = newTicker.toUpperCase().trim();
    const url = new URL(window.location);
    url.searchParams.set('ticker', upper);
    url.searchParams.set('view', targetMode);
    window.history.pushState({}, '', url);
    setRouteState({ ticker: upper, view: targetMode });
    setVersion((v) => v + 1);
  };

  const handleViewChange = (newView) => {
    const url = new URL(window.location);
    url.searchParams.set('view', newView);
    window.history.pushState({}, '', url);
    setRouteState((prev) => ({ ...prev, view: newView }));
    setVersion((v) => v + 1);
  };

  const handleNewSearch = () => {
    const url = new URL(window.location);
    url.searchParams.delete('ticker');
    url.searchParams.set('view', 'graph');
    window.history.pushState({}, '', url);
    setRouteState({ ticker: null, view: 'graph' });
    setVersion((v) => v + 1);
  };

  return (
    <ErrorBoundary>
      {view === 'logistics' ? (
        <div className="w-screen h-screen flex flex-col bg-surface-900 overflow-hidden">
          <TopNav
            ticker={ticker}
            activeView="logistics"
            onViewChange={handleViewChange}
            onNewSearch={handleNewSearch}
          />
          <div className="flex-1 min-h-0 overflow-hidden">
            <LogisticsIntelHub onBackHome={handleNewSearch} />
          </div>
        </div>
      ) : !ticker ? (
        <SearchScreen
          activeView={view}
          onViewChange={handleViewChange}
          onSearch={handleSearch}
        />
      ) : view === 'news' ? (
        <div className="w-screen h-screen flex flex-col bg-surface-900 overflow-hidden">
          <TopNav
            ticker={ticker}
            activeView="news"
            onViewChange={handleViewChange}
            onNewSearch={handleNewSearch}
          />
          <div className="flex-1 min-h-0 overflow-hidden">
            <NewsIntelligenceHub
              initialTicker={ticker}
              onSwitchToGraph={(sym) => handleSearch(sym, 'graph')}
            />
          </div>
        </div>
      ) : (
        <AnalysisWorkspace
          key={`${ticker}-${version}`}
          ticker={ticker}
          onViewChange={handleViewChange}
          onNewSearch={handleNewSearch}
        />
      )}
    </ErrorBoundary>
  );
}
