import dagre from "@dagrejs/dagre";

export type Direction = "LR" | "TB";

export interface LayoutInput {
  id: string;
  width: number;
  height: number;
}

/** Düğümleri dagre ile katmanlı (hiyerarşik) yerleştirir; sol-üst köşe koordinatlarını döner. */
export function layoutGraph(
  nodes: LayoutInput[],
  edges: { source: string; target: string }[],
  direction: Direction = "LR",
  spacing: { nodesep?: number; ranksep?: number } = {},
): Map<string, { x: number; y: number }> {
  const g = new dagre.graphlib.Graph();
  g.setGraph({ rankdir: direction, nodesep: spacing.nodesep ?? 24, ranksep: spacing.ranksep ?? 90, marginx: 20, marginy: 20 });
  g.setDefaultEdgeLabel(() => ({}));
  for (const n of nodes) g.setNode(n.id, { width: n.width, height: n.height });
  const ids = new Set(nodes.map((n) => n.id));
  for (const e of edges) {
    if (ids.has(e.source) && ids.has(e.target) && e.source !== e.target) g.setEdge(e.source, e.target);
  }
  dagre.layout(g);
  const out = new Map<string, { x: number; y: number }>();
  for (const n of nodes) {
    const p = g.node(n.id);
    if (p) out.set(n.id, { x: p.x - n.width / 2, y: p.y - n.height / 2 });
  }
  return out;
}
