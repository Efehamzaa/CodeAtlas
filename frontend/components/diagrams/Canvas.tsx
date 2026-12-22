"use client";

import {
  Background,
  BackgroundVariant,
  Controls,
  type Edge,
  type Node,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
} from "@xyflow/react";
import { useEffect, useMemo, useState } from "react";
import { nodeTypes } from "./nodes";

interface CanvasProps {
  nodes: Node[];
  edges: Edge[];
  height?: number;
  onNodeClick?: (node: Node) => void;
  /** Üzerine gelinen düğümün komşularını vurgula */
  highlightNeighbors?: boolean;
  /** Bu değer değiştiğinde görünüm yeniden sığdırılır */
  fitKey?: string;
  /** Verilirse görünüm yalnızca bu düğümlere sığdırılır (ör. yeni açılan klasör) */
  fitNodes?: string[];
  selectedId?: string | null;
  label: string;
}

function CanvasInner({ nodes, edges, height = 620, onNodeClick, highlightNeighbors = true, fitKey, fitNodes, selectedId, label }: CanvasProps) {
  const [hovered, setHovered] = useState<string | null>(null);
  const { fitView } = useReactFlow();
  const focus = hovered ?? selectedId ?? null;

  useEffect(() => {
    const t = setTimeout(
      () =>
        fitView({
          padding: 0.15,
          duration: 350,
          maxZoom: 1.2,
          minZoom: fitNodes?.length ? 0.55 : undefined,
          nodes: fitNodes?.length ? fitNodes.map((id) => ({ id })) : undefined,
        }),
      40,
    );
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fitKey, fitView]);

  const neighbors = useMemo(() => {
    if (!focus || !highlightNeighbors) return null;
    const set = new Set([focus]);
    for (const e of edges) {
      if (e.source === focus) set.add(e.target);
      if (e.target === focus) set.add(e.source);
    }
    return set;
  }, [focus, edges, highlightNeighbors]);

  const viewNodes = useMemo(
    () =>
      nodes.map((n) => ({
        ...n,
        selected: n.id === selectedId,
        className: neighbors && !neighbors.has(n.id) ? "dimmed" : undefined,
      })),
    [nodes, neighbors, selectedId],
  );
  const viewEdges = useMemo(
    () =>
      edges.map((e) => {
        const on = neighbors && (e.source === focus || e.target === focus);
        return {
          ...e,
          className: neighbors && !on ? "dimmed" : undefined,
          style: on ? { ...e.style, stroke: "var(--color-shoal)", strokeWidth: 2 } : e.style,
          zIndex: on ? 10 : 0,
        };
      }),
    [edges, neighbors, focus],
  );

  return (
    <div className="relative overflow-hidden rounded-xl border border-line bg-deep" style={{ height }} role="figure" aria-label={label}>
      <ReactFlow
        nodes={viewNodes}
        edges={viewEdges}
        nodeTypes={nodeTypes}
        fitView
        fitViewOptions={{ padding: 0.15, maxZoom: 1.2, nodes: fitNodes?.length ? fitNodes.map((id) => ({ id })) : undefined }}
        minZoom={0.08}
        maxZoom={2}
        nodesDraggable={false}
        nodesConnectable={false}
        elementsSelectable
        onNodeClick={(_, n) => onNodeClick?.(n)}
        onNodeMouseEnter={(_, n) => setHovered(n.id)}
        onNodeMouseLeave={() => setHovered(null)}
        proOptions={{ hideAttribution: true }}
      >
        <Background variant={BackgroundVariant.Dots} gap={22} size={1} color="#223654" />
        <Controls showInteractive={false} position="bottom-right" />
      </ReactFlow>
    </div>
  );
}

export function Canvas(props: CanvasProps) {
  return (
    <ReactFlowProvider>
      <CanvasInner {...props} />
    </ReactFlowProvider>
  );
}
