"use client";

import { type Edge, MarkerType } from "@xyflow/react";
import { Search } from "lucide-react";
import { useMemo, useState } from "react";
import { LAYER } from "@/lib/meta";
import type { Architecture, LayerId } from "@/lib/types";
import { useReportStore } from "@/store/useReportStore";
import { Canvas } from "./Canvas";
import { layoutGraph } from "./layout";
import type { FileFlowNode, FolderFlowNode, LayerFlowNode } from "./nodes";

const EDGE = "#3a5a84";
const arrow = { type: MarkerType.ArrowClosed, color: EDGE, width: 16, height: 16 };

// ---------------------------------------------------------------- katman diyagramı

export function LayerDiagram({ arch, showTests }: { arch: Architecture; showTests: boolean }) {
  const openFile = useReportStore((s) => s.openFile);
  const { nodes, edges } = useMemo(() => {
    const layers = arch.layers.filter((l) => showTests || l.id !== "test");
    const ids = new Set(layers.map((l) => l.id));
    const rawEdges = arch.layer_edges.filter((e) => ids.has(e.source) && ids.has(e.target));
    const max = Math.max(...rawEdges.map((e) => e.weight), 1);
    const nodes: LayerFlowNode[] = layers.map((l) => ({
      id: l.id,
      type: "layer",
      position: { x: 0, y: 0 },
      data: { layer: l.id, label: l.label, description: l.description, count: l.count, topFiles: l.top_files, onFile: openFile, dir: "TB" },
    }));
    // Klasik mimari diyagramı gibi sabit satırlar: giriş → arayüz/API → iş mantığı → veri ve destek katmanları
    const rows: LayerId[][] = [["entry"], ["ui", "api"], ["service", "util"], ["data", "config"], ["test", "other"]];
    const present = new Set(nodes.map((n) => n.id as LayerId));
    const W = 280;
    const GAP_X = 70;
    const ROW_H = 220;
    let y = 0;
    for (const row of rows) {
      const items = row.filter((l) => present.has(l));
      if (!items.length) continue;
      const total = items.length * W + (items.length - 1) * GAP_X;
      items.forEach((l, i) => {
        const node = nodes.find((n) => n.id === l)!;
        node.position = { x: -total / 2 + i * (W + GAP_X), y };
      });
      y += ROW_H;
    }
    const edges: Edge[] = rawEdges.map((e) => ({
      id: `${e.source}->${e.target}`,
      source: e.source,
      target: e.target,
      label: `${e.weight}`,
      type: "smoothstep",
      labelStyle: { fill: "var(--color-ink-muted)", fontSize: 11 },
      labelBgStyle: { fill: "var(--color-deep)" },
      style: { stroke: EDGE, strokeWidth: 1 + (e.weight / max) * 4 },
      markerEnd: arrow,
    }));
    return { nodes, edges };
  }, [arch, showTests, openFile]);

  return <Canvas label="Katman diyagramı" nodes={nodes} edges={edges} height={620} fitKey={String(showTests)} />;
}

// ---------------------------------------------------------------- klasör grafiği

export function FolderGraph({ arch }: { arch: Architecture }) {
  const { nodes, edges } = useMemo(() => {
    const max = Math.max(...arch.folder_graph.edges.map((e) => e.weight), 1);
    const nodes: FolderFlowNode[] = arch.folder_graph.nodes.map((n) => ({
      id: n.id,
      type: "folder",
      position: { x: 0, y: 0 },
      data: { label: n.label, path: n.path, files: n.files, lines: n.lines, layer: n.layer, findings: n.findings, dir: "LR" },
    }));
    const pos = layoutGraph(nodes.map((n) => ({ id: n.id, width: 200, height: 72 })), arch.folder_graph.edges, "LR", { nodesep: 18, ranksep: 110 });
    nodes.forEach((n) => (n.position = pos.get(n.id) ?? { x: 0, y: 0 }));
    const edges: Edge[] = arch.folder_graph.edges.map((e) => ({
      id: `${e.source}->${e.target}`,
      source: e.source,
      target: e.target,
      style: { stroke: EDGE, strokeWidth: 1 + (e.weight / max) * 3 },
      markerEnd: arrow,
    }));
    return { nodes, edges };
  }, [arch]);

  return <Canvas label="Klasör bağımlılık diyagramı" nodes={nodes} edges={edges} height={620} />;
}

// ---------------------------------------------------------------- dosya bağımlılık grafiği

export function FileGraph({ arch }: { arch: Architecture }) {
  const openFile = useReportStore((s) => s.openFile);
  const selectedFile = useReportStore((s) => s.selectedFile);
  const presentLayers = useMemo(() => [...new Set(arch.file_graph.nodes.map((n) => n.layer))], [arch]);
  const [hidden, setHidden] = useState<Set<LayerId>>(() => new Set(presentLayers.includes("test") ? (["test"] as LayerId[]) : []));
  const [query, setQuery] = useState("");

  const { nodes, edges } = useMemo(() => {
    const visible = arch.file_graph.nodes.filter((n) => !hidden.has(n.layer));
    const ids = new Set(visible.map((n) => n.id));
    const rawEdges = arch.file_graph.edges.filter((e) => ids.has(e.source) && ids.has(e.target));
    const nodes: FileFlowNode[] = visible.map((n) => ({
      id: n.id,
      type: "file",
      position: { x: 0, y: 0 },
      data: {
        label: n.label,
        folder: n.folder,
        layer: n.layer,
        lines: n.lines,
        inDegree: n.in_degree,
        isEntry: n.is_entry,
        findings: n.findings,
        maxSeverity: n.max_severity,
        dir: "LR",
      },
    }));
    const pos = layoutGraph(nodes.map((n) => ({ id: n.id, width: 210, height: 52 })), rawEdges, "LR", { nodesep: 10, ranksep: 120 });
    nodes.forEach((n) => (n.position = pos.get(n.id) ?? { x: 0, y: 0 }));
    const edges: Edge[] = rawEdges.map((e) => ({
      id: `${e.source}->${e.target}`,
      source: e.source,
      target: e.target,
      style: { stroke: EDGE, strokeWidth: 1 },
      markerEnd: { ...arrow, width: 12, height: 12 },
    }));
    return { nodes, edges };
  }, [arch, hidden]);

  const match = query.trim()
    ? arch.file_graph.nodes.find((n) => n.id.toLowerCase().includes(query.trim().toLowerCase()) && !hidden.has(n.layer))
    : null;
  const focusIds = useMemo(() => {
    if (!match) return undefined;
    const ids = new Set([match.id]);
    for (const e of edges) {
      if (e.source === match.id) ids.add(e.target);
      if (e.target === match.id) ids.add(e.source);
    }
    return [...ids];
  }, [match, edges]);

  return (
    <div>
      <div className="mb-3 flex flex-col gap-3 lg:flex-row lg:items-center">
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Katmanları göster veya gizle">
          {presentLayers.map((l) => {
            const on = !hidden.has(l);
            return (
              <button
                key={l}
                aria-pressed={on}
                onClick={() =>
                  setHidden((h) => {
                    const n = new Set(h);
                    if (n.has(l)) n.delete(l);
                    else n.add(l);
                    return n;
                  })
                }
                className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs transition-colors ${
                  on ? "border-line-strong text-ink" : "border-line text-ink-faint line-through"
                }`}
              >
                <span className="h-2 w-2 rounded-[3px]" style={{ background: LAYER[l].color, opacity: on ? 1 : 0.4 }} />
                {LAYER[l].label}
              </button>
            );
          })}
        </div>
        <div className="relative lg:ml-auto">
          <Search size={15} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-ink-faint" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Dosya bul ve vurgula"
            aria-label="Diyagramda dosya ara"
            className="w-60 rounded-lg border border-line bg-deep py-1.5 pl-8 pr-3 text-sm outline-none placeholder:text-ink-faint focus:border-shoal"
          />
        </div>
      </div>
      <Canvas
        label="Dosya bağımlılık diyagramı"
        nodes={nodes}
        edges={edges}
        height={680}
        fitKey={`${[...hidden].join(",")}|${match?.id ?? ""}`}
        fitNodes={focusIds}
        selectedId={match?.id ?? selectedFile}
        onNodeClick={(n) => openFile(n.id)}
      />
      <p className="mt-2 text-xs text-ink-faint">
        Büyük projelerde diyagram uzaktan küçük görünür: bir dosya adı arayın, görünüm o dosyaya ve bağlantılarına yakınlaşır.
      </p>
      {arch.file_graph.truncated && (
        <p className="mt-2 text-xs text-ink-faint">
          Okunabilirlik için en çok bağlantısı olan {arch.file_graph.nodes.length} dosya gösteriliyor (toplam {arch.file_graph.total_nodes}).
        </p>
      )}
    </div>
  );
}
