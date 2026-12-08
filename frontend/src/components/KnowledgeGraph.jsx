/**
 * KnowledgeGraph – Main graph visualization using React Flow.
 * Listens to SSE stream and progressively builds the knowledge tree.
 * Wrapped with ReactFlowProvider for automatic viewport centering.
 */

import { useState, useCallback, useEffect } from 'react';
import {
  ReactFlow,
  Background,
  Controls,
  MiniMap,
  useNodesState,
  useEdgesState,
  MarkerType,
  ReactFlowProvider,
  useReactFlow,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';

import { nodeTypes } from './CustomNodes';
import { DetailModal, PersonIntelModal } from './Modals';
import ProgressStepper from './ProgressStepper';
import { Building2 } from 'lucide-react';

/* ─── Layout Constants ───────────────────── */
const ROOT_X = 0;
const ROOT_Y = 0;

/* ─── Branch Config (Dedicated Quadrant Centers) ── */
const BRANCH_CONFIG = {
  // Left Wing: Governance (Top-Left) & Market Competition (Bottom-Left)
  management:   { x: -640, y: -330, rootHandle: 'left',   targetHandle: 'right-target', childSourceHandle: 'left-source',  childTargetHandle: 'right' },
  competitors:  { x: -640, y:  340, rootHandle: 'left',   targetHandle: 'right-target', childSourceHandle: 'left-source',  childTargetHandle: 'right' },

  // Right Wing: Financial Drivers (Top-Right) & Margin Dynamics (Bottom-Right)
  revenue:      { x:  640, y: -330, rootHandle: 'right',  targetHandle: 'left-target',  childSourceHandle: 'right-source', childTargetHandle: 'left' },
  costs:        { x:  640, y:  340, rootHandle: 'right',  targetHandle: 'left-target',  childSourceHandle: 'right-source', childTargetHandle: 'left' },

  // Bottom Wing: Corporate Structure & Strategic Holdings
  subsidiaries: { x:    0, y:  590, rootHandle: 'bottom', targetHandle: 'top-target',   childSourceHandle: 'bottom-source', childTargetHandle: 'top' },
};

/* ─── Node Dimension Registry for Collision Avoidance ─── */
const NODE_DIMENSIONS = {
  root:         { w: 450, h: 490 },
  branchHeader: { w: 270, h: 64 },
  person:       { w: 310, h: 145 },
  competitor:   { w: 310, h: 155 },
  subsidiary:   { w: 310, h: 150 },
  revenue:      { w: 310, h: 145 },
  cost:         { w: 310, h: 145 },
};

/**
 * Iterative AABB relaxation pass to guarantee zero overlapping nodes.
 * Pushes leaf nodes apart along axis of minimum penetration while keeping root & headers stable.
 */
function resolveGraphCollisions(allNodes, iterations = 10, margin = 20) {
  if (!allNodes || allNodes.length < 2) return allNodes;

  const nodes = allNodes.map((n) => ({
    ...n,
    position: { ...n.position },
  }));

  for (let it = 0; it < iterations; it++) {
    let hasCollision = false;

    for (let i = 0; i < nodes.length; i++) {
      for (let j = i + 1; j < nodes.length; j++) {
        const a = nodes[i];
        const b = nodes[j];

        const dimA = NODE_DIMENSIONS[a.type] || { w: 270, h: 120 };
        const dimB = NODE_DIMENSIONS[b.type] || { w: 270, h: 120 };

        const dx = b.position.x - a.position.x;
        const dy = b.position.y - a.position.y;

        const minDistX = (dimA.w + dimB.w) / 2 + margin;
        const minDistY = (dimA.h + dimB.h) / 2 + margin;

        const overlapX = minDistX - Math.abs(dx);
        const overlapY = minDistY - Math.abs(dy);

        if (overlapX > 0 && overlapY > 0) {
          hasCollision = true;

          const isPinnedA = a.id === 'root' || a.id.startsWith('branch-');
          const isPinnedB = b.id === 'root' || b.id.startsWith('branch-');

          if (overlapX < overlapY) {
            const shift = overlapX / (isPinnedA || isPinnedB ? 1 : 2);
            const sign = dx >= 0 ? 1 : -1;
            if (!isPinnedA) a.position.x -= sign * shift;
            if (!isPinnedB) b.position.x += sign * shift;
          } else {
            const shift = overlapY / (isPinnedA || isPinnedB ? 1 : 2);
            const sign = dy >= 0 ? 1 : -1;
            if (!isPinnedA) a.position.y -= sign * shift;
            if (!isPinnedB) b.position.y += sign * shift;
          }
        }
      }
    }

    if (!hasCollision) break;
  }

  return nodes;
}

/* ─── Edge style config per branch ─────── */
const EDGE_COLORS = {
  management: '#a855f7',
  competitors: '#f43f5e',
  subsidiaries: '#10b981',
  revenue: '#f59e0b',
  costs: '#f43f5e',
  root: '#00d4ff',
};

function makeEdge(id, source, target, branch, sourceHandle = null, targetHandle = null) {
  const color = EDGE_COLORS[branch] || '#555570';
  return {
    id,
    source,
    target,
    sourceHandle: sourceHandle || undefined,
    targetHandle: targetHandle || undefined,
    type: 'smoothstep',
    style: { stroke: color, strokeWidth: 2, opacity: 0.75 },
    markerEnd: { type: MarkerType.ArrowClosed, color, width: 14, height: 14 },
    animated: false,
  };
}


function KnowledgeGraphInner({ ticker, companyName, onCompanyNameChange }) {
  const [nodes, setNodes, onNodesChange] = useNodesState([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);
  const [statuses, setStatuses] = useState({});
  const [detailModal, setDetailModal] = useState(null);
  const [personModal, setPersonModal] = useState(null);
  const [compName, setCompName] = useState(companyName || ticker);

  const { fitView } = useReactFlow();

  const showDetail = useCallback((data) => {
    setDetailModal(data);
  }, []);

  const triggerFit = useCallback(() => {
    setTimeout(() => {
      fitView({ padding: 0.25, duration: 600 });
    }, 120);
  }, [fitView]);

  /* ─── 1. Handlers defined BEFORE useEffect to prevent TDZ ───── */

  const handleRootData = useCallback((data) => {
    const cName = data.company_name || ticker;
    setCompName(cName);
    onCompanyNameChange?.(cName);
    const rootNode = {
      id: 'root',
      type: 'root',
      position: { x: ROOT_X, y: ROOT_Y },
      data: { ...data },
      draggable: true,
    };
    setNodes((prev) => {
      const exists = prev.some((n) => n.id === 'root');
      return exists ? prev.map((n) => (n.id === 'root' ? rootNode : n)) : [...prev, rootNode];
    });
    triggerFit();
  }, [ticker, triggerFit, setNodes, onCompanyNameChange]);


  /**
   * Calculates deterministic, spacious layout coordinates for leaf nodes.
   * Uses directional anchoring and multi-column staggering so cards never stretch
   * into neighboring branch quadrants.
   */
  const getLeafNodePosition = useCallback((branch, index, total, hx, hy) => {
    if (branch === 'subsidiaries') {
      const cols = total <= 2 ? total : total <= 8 ? 3 : 4;
      const col = index % cols;
      const row = Math.floor(index / cols);
      const posX = Math.round(hx + (col - (cols - 1) / 2) * 350);
      const posY = Math.round(hy + 150 + row * 180);
      return { x: posX, y: posY };
    }

    const isLeft = branch === 'management' || branch === 'competitors';
    const isTop = branch === 'management' || branch === 'revenue';

    if (total <= 4) {
      const posX = isLeft ? hx - 390 : hx + 390;
      const posY = isTop
        ? Math.round(hy + 30 - (total - 1 - index) * 175)
        : Math.round(hy - 30 + index * 175);
      return { x: posX, y: posY };
    }

    const colIdx = index % 2;
    const rowIdx = Math.floor(index / 2);
    const rowsTotal = Math.ceil(total / 2);

    const posX = isLeft
      ? colIdx === 0
        ? hx - 360
        : hx - 730
      : colIdx === 0
      ? hx + 360
      : hx + 730;

    const posY = isTop
      ? Math.round(-130 - (rowsTotal - 1 - rowIdx) * 175)
      : Math.round(150 + rowIdx * 175);

    return { x: posX, y: posY };
  }, []);


  const handleManagementData = useCallback((data) => {
    const cfg = BRANCH_CONFIG.management;
    const officers = data.officers || [];
    const headerNode = {
      id: 'branch-management',
      type: 'branchHeader',
      position: { x: cfg.x, y: cfg.y },
      data: { branch: 'management', count: officers.length },
      draggable: true,
    };

    const newNodes = [headerNode];
    const newEdges = [
      makeEdge('edge-root-management', 'root', 'branch-management', 'management', cfg.rootHandle, cfg.targetHandle),
    ];

    officers.forEach((officer, i) => {
      const nodeId = `person-${i}`;
      const isCeo = officer.is_ceo ||
                     (officer.title || '').toLowerCase().includes('ceo') ||
                     (officer.title || '').toLowerCase().includes('chief executive');
      const pos = getLeafNodePosition('management', i, officers.length, cfg.x, cfg.y);
      newNodes.push({
        id: nodeId,
        type: 'person',
        position: pos,
        data: {
          ...officer,
          is_ceo: isCeo,
          onClick: () => {
            setPersonModal({
              name: officer.name,
              title: officer.title,
              role_type: officer.role_type,
              source_url: officer.source_url,
              source_name: officer.source_name,
              insider_summary: officer.insider_summary,
              insider_sentiment: officer.insider_sentiment,
              bio: officer.bio,
              total_pay_fmt: officer.total_pay_fmt,
            });
          },
        },
        draggable: true,
      });
      newEdges.push(
        makeEdge(`edge-management-${i}`, 'branch-management', nodeId, 'management', cfg.childSourceHandle, cfg.childTargetHandle)
      );
    });

    setNodes((prev) => {
      const filtered = prev.filter((n) => n.id !== 'branch-management' && !n.id.startsWith('person-'));
      return resolveGraphCollisions([...filtered, ...newNodes]);
    });
    setEdges((prev) => {
      const filtered = prev.filter((e) => e.id !== 'edge-root-management' && !e.id.startsWith('edge-management-'));
      return [...filtered, ...newEdges];
    });
    triggerFit();
  }, [getLeafNodePosition, triggerFit, setNodes, setEdges]);


  const handleCompetitorsData = useCallback((data) => {
    const cfg = BRANCH_CONFIG.competitors;
    const competitors = data.competitors || [];
    const headerNode = {
      id: 'branch-competitors',
      type: 'branchHeader',
      position: { x: cfg.x, y: cfg.y },
      data: { branch: 'competitors', count: competitors.length },
      draggable: true,
    };

    const newNodes = [headerNode];
    const newEdges = [
      makeEdge('edge-root-competitors', 'root', 'branch-competitors', 'competitors', cfg.rootHandle, cfg.targetHandle),
    ];

    competitors.forEach((comp, i) => {
      const nodeId = `competitor-${i}`;
      const pos = getLeafNodePosition('competitors', i, competitors.length, cfg.x, cfg.y);
      newNodes.push({
        id: nodeId,
        type: 'competitor',
        position: pos,
        data: {
          ...comp,
          onShowDetail: (d) => showDetail(d),
        },
        draggable: true,
      });
      newEdges.push(
        makeEdge(`edge-competitors-${i}`, 'branch-competitors', nodeId, 'competitors', cfg.childSourceHandle, cfg.childTargetHandle)
      );
    });

    setNodes((prev) => {
      const filtered = prev.filter((n) => n.id !== 'branch-competitors' && !n.id.startsWith('competitor-'));
      return resolveGraphCollisions([...filtered, ...newNodes]);
    });
    setEdges((prev) => {
      const filtered = prev.filter((e) => e.id !== 'edge-root-competitors' && !e.id.startsWith('edge-competitors-'));
      return [...filtered, ...newEdges];
    });
    triggerFit();
  }, [getLeafNodePosition, showDetail, triggerFit, setNodes, setEdges]);


  const handleSubsidiariesData = useCallback((data) => {
    const cfg = BRANCH_CONFIG.subsidiaries;
    const subsidiaries = data.subsidiaries || [];
    const headerNode = {
      id: 'branch-subsidiaries',
      type: 'branchHeader',
      position: { x: cfg.x, y: cfg.y },
      data: { branch: 'subsidiaries', count: subsidiaries.length },
      draggable: true,
    };

    const newNodes = [headerNode];
    const newEdges = [
      makeEdge('edge-root-subsidiaries', 'root', 'branch-subsidiaries', 'subsidiaries', cfg.rootHandle, cfg.targetHandle),
    ];

    subsidiaries.forEach((sub, i) => {
      const nodeId = `subsidiary-${i}`;
      const pos = getLeafNodePosition('subsidiaries', i, subsidiaries.length, cfg.x, cfg.y);
      newNodes.push({
        id: nodeId,
        type: 'subsidiary',
        position: pos,
        data: {
          ...sub,
          onShowDetail: (d) => showDetail(d),
        },
        draggable: true,
      });
      newEdges.push(
        makeEdge(`edge-subsidiaries-${i}`, 'branch-subsidiaries', nodeId, 'subsidiaries', cfg.childSourceHandle, cfg.childTargetHandle)
      );
    });

    setNodes((prev) => {
      const filtered = prev.filter((n) => n.id !== 'branch-subsidiaries' && !n.id.startsWith('subsidiary-'));
      return resolveGraphCollisions([...filtered, ...newNodes]);
    });
    setEdges((prev) => {
      const filtered = prev.filter((e) => e.id !== 'edge-root-subsidiaries' && !e.id.startsWith('edge-subsidiaries-'));
      return [...filtered, ...newEdges];
    });
    triggerFit();
  }, [getLeafNodePosition, showDetail, triggerFit, setNodes, setEdges]);


  const handleRevenueData = useCallback((data) => {
    const cfg = BRANCH_CONFIG.revenue;
    const sources = data.revenue_sources || [];
    const headerNode = {
      id: 'branch-revenue',
      type: 'branchHeader',
      position: { x: cfg.x, y: cfg.y },
      data: { branch: 'revenue', count: sources.length },
      draggable: true,
    };

    const newNodes = [headerNode];
    const newEdges = [
      makeEdge('edge-root-revenue', 'root', 'branch-revenue', 'revenue', cfg.rootHandle, cfg.targetHandle),
    ];

    sources.forEach((src, i) => {
      const nodeId = `revenue-${i}`;
      const pos = getLeafNodePosition('revenue', i, sources.length, cfg.x, cfg.y);
      newNodes.push({
        id: nodeId,
        type: 'revenue',
        position: pos,
        data: {
          ...src,
          onShowDetail: (d) => showDetail(d),
        },
        draggable: true,
      });
      newEdges.push(
        makeEdge(`edge-revenue-${i}`, 'branch-revenue', nodeId, 'revenue', cfg.childSourceHandle, cfg.childTargetHandle)
      );
    });

    setNodes((prev) => {
      const filtered = prev.filter((n) => n.id !== 'branch-revenue' && !n.id.startsWith('revenue-'));
      return resolveGraphCollisions([...filtered, ...newNodes]);
    });
    setEdges((prev) => {
      const filtered = prev.filter((e) => e.id !== 'edge-root-revenue' && !e.id.startsWith('edge-revenue-'));
      return [...filtered, ...newEdges];
    });
    triggerFit();
  }, [getLeafNodePosition, showDetail, triggerFit, setNodes, setEdges]);


  const handleCostsData = useCallback((data) => {
    const cfg = BRANCH_CONFIG.costs;
    const sources = data.cost_sources || [];
    const headerNode = {
      id: 'branch-costs',
      type: 'branchHeader',
      position: { x: cfg.x, y: cfg.y },
      data: { branch: 'costs', count: sources.length },
      draggable: true,
    };

    const newNodes = [headerNode];
    const newEdges = [
      makeEdge('edge-root-costs', 'root', 'branch-costs', 'costs', cfg.rootHandle, cfg.targetHandle),
    ];

    sources.forEach((src, i) => {
      const nodeId = `cost-${i}`;
      const pos = getLeafNodePosition('costs', i, sources.length, cfg.x, cfg.y);
      newNodes.push({
        id: nodeId,
        type: 'cost',
        position: pos,
        data: {
          ...src,
          onShowDetail: (d) => showDetail(d),
        },
        draggable: true,
      });
      newEdges.push(
        makeEdge(`edge-costs-${i}`, 'branch-costs', nodeId, 'costs', cfg.childSourceHandle, cfg.childTargetHandle)
      );
    });

    setNodes((prev) => {
      const filtered = prev.filter((n) => n.id !== 'branch-costs' && !n.id.startsWith('cost-'));
      return resolveGraphCollisions([...filtered, ...newNodes]);
    });
    setEdges((prev) => {
      const filtered = prev.filter((e) => e.id !== 'edge-root-costs' && !e.id.startsWith('edge-costs-'));
      return [...filtered, ...newEdges];
    });
    triggerFit();
  }, [getLeafNodePosition, showDetail, triggerFit, setNodes, setEdges]);


  /* ─── 2. Handle incoming branch events ───── */
  const handleBranchEvent = useCallback((payload) => {
    const { step, branch, status, data } = payload;

    setStatuses((prev) => ({ ...prev, [branch]: status }));

    if (status === 'loading') return;
    if (branch === 'complete') {
      triggerFit();
      return;
    }

    if (branch === 'root' && status === 'done') {
      handleRootData(data);
    } else if (branch === 'management' && status === 'done') {
      handleManagementData(data);
    } else if (branch === 'competitors' && status === 'done') {
      handleCompetitorsData(data);
    } else if (branch === 'subsidiaries' && status === 'done') {
      handleSubsidiariesData(data);
    } else if (branch === 'revenue' && status === 'done') {
      handleRevenueData(data);
    } else if (branch === 'costs' && status === 'done') {
      handleCostsData(data);
    }
  }, [
    triggerFit,
    handleRootData,
    handleManagementData,
    handleCompetitorsData,
    handleSubsidiariesData,
    handleRevenueData,
    handleCostsData,
  ]);


  /* ─── 3. SSE Connection (Defined AFTER all handlers) ───── */
  useEffect(() => {
    if (!ticker) return;

    // Reset state for new analysis
    setNodes([]);
    setEdges([]);
    setStatuses({});

    const es = new EventSource(`/api/analyze/${ticker}/stream?t=${Date.now()}`);

    es.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data);
        handleBranchEvent(payload);
      } catch (e) {
        console.error('SSE parse error:', e);
      }
    };

    es.onerror = (err) => {
      console.warn('SSE stream closed or error:', err);
      es.close();
    };

    return () => {
      es.close();
    };
  }, [ticker, handleBranchEvent]);


  return (
    <div className="w-full h-full relative bg-surface-900 overflow-hidden">
      {/* Progress Stepper (cleanly visible, zero overlap with TopNav) */}
      <div className="absolute top-3 left-1/2 -translate-x-1/2 z-20">
        <ProgressStepper statuses={statuses} />
      </div>

      {/* Initial Loading Overlay */}
      {nodes.length === 0 && (
        <div className="absolute inset-0 flex flex-col items-center justify-center z-10 pointer-events-none">
          <div className="glass-strong rounded-2xl p-6 flex flex-col items-center gap-4 animate-fade-in-up border border-sky-400/25 shadow-2xl">
            <div className="relative w-12 h-12 flex items-center justify-center">
              <div className="w-12 h-12 rounded-full border-2 border-sky-400/20 border-t-sky-400 animate-spin" />
              <Building2 className="w-5 h-5 text-sky-300 absolute" />
            </div>
            <div className="text-center">
              <div className="text-base font-bold text-white tracking-tight font-mono">
                Analyzing {ticker}
              </div>
              <div className="text-xs text-slate-400 mt-1">
                Fetching official filings, financials, and leadership data...
              </div>
            </div>
          </div>
        </div>
      )}

      {/* React Flow Canvas */}
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        nodeTypes={nodeTypes}
        fitView
        fitViewOptions={{ padding: 0.22, maxZoom: 1.15 }}
        minZoom={0.12}
        maxZoom={2}
        defaultEdgeOptions={{
          type: 'smoothstep',
          style: { strokeWidth: 2 },
        }}
        proOptions={{ hideAttribution: true }}
      >
        <Background color="#1a2235" gap={28} size={1.2} />
        <Controls position="bottom-right" />
        <MiniMap
          position="bottom-left"
          nodeColor={(node) => {
            if (node.type === 'root') return '#00d4ff';
            if (node.type === 'person') return '#a855f7';
            if (node.type === 'competitor') return '#f43f5e';
            if (node.type === 'subsidiary') return '#10b981';
            if (node.type === 'revenue') return '#f59e0b';
            if (node.type === 'cost') return '#f43f5e';
            return '#555570';
          }}
          maskColor="rgba(10, 10, 15, 0.85)"
          style={{ borderRadius: 8 }}
        />
      </ReactFlow>

      {/* Modals */}
      {detailModal && (
        <DetailModal
          data={detailModal}
          companyName={compName || ticker}
          ticker={ticker}
          onClose={() => setDetailModal(null)}
        />
      )}
      {personModal && (
        <PersonIntelModal
          person={personModal}
          companyName={compName || ticker}
          ticker={ticker}
          onClose={() => setPersonModal(null)}
        />
      )}
    </div>
  );
}

export default function KnowledgeGraph(props) {
  return (
    <ReactFlowProvider>
      <KnowledgeGraphInner {...props} />
    </ReactFlowProvider>
  );
}
