"use client";

import { Handle, type Node, type NodeProps, Position } from "@xyflow/react";
import { ChevronRight, File, Folder, FolderOpen } from "lucide-react";
import { LAYER, SEVERITY, fmt } from "@/lib/meta";
import type { LayerId, Severity } from "@/lib/types";
import type { Direction } from "./layout";

function Handles({ dir }: { dir: Direction }) {
  const cls = "!h-1.5 !w-1.5 !min-h-0 !min-w-0 !border-0 !bg-transparent";
  return (
    <>
      <Handle type="target" position={dir === "LR" ? Position.Left : Position.Top} className={cls} isConnectable={false} />
      <Handle type="source" position={dir === "LR" ? Position.Right : Position.Bottom} className={cls} isConnectable={false} />
    </>
  );
}

function RiskMark({ severity, count }: { severity?: Severity | null; count: number }) {
  if (!severity || !count) return null;
  const c = SEVERITY[severity].color;
  return (
    <span
      className="inline-flex items-center gap-1 rounded px-1.5 text-2xs font-semibold tabular-nums"
      style={{ color: c, background: `color-mix(in srgb, ${c} 15%, transparent)` }}
      title={`${count} güvenlik bulgusu, en yüksek: ${SEVERITY[severity].label}`}
    >
      ▲ {count}
    </span>
  );
}

// ---------------------------------------------------------------- dosya düğümü

export type FileNodeData = {
  label: string;
  folder: string;
  layer: LayerId;
  lines: number;
  inDegree: number;
  isEntry: boolean;
  findings: number;
  maxSeverity: Severity | null;
  dir: Direction;
};
export type FileFlowNode = Node<FileNodeData, "file">;

export function FileNode({ data, selected }: NodeProps<FileFlowNode>) {
  const color = LAYER[data.layer].color;
  return (
    <div
      className={`w-[210px] overflow-hidden rounded-lg border bg-surface text-left transition-colors ${selected ? "border-shoal" : "border-line-strong hover:border-ink-faint"}`}
      style={{ boxShadow: data.isEntry ? `0 0 0 2px color-mix(in srgb, ${color} 45%, transparent)` : undefined }}
    >
      <Handles dir={data.dir} />
      <div className="h-1" style={{ background: color }} />
      <div className="px-2.5 py-1.5">
        <div className="flex items-center gap-1.5">
          <span className="min-w-0 flex-1 truncate font-mono text-xs font-medium text-ink">{data.label}</span>
          <RiskMark severity={data.maxSeverity} count={data.findings} />
        </div>
        <div className="mt-0.5 flex items-center justify-between gap-2 text-2xs text-ink-faint">
          <span className="truncate">{data.folder || "kök"}</span>
          <span className="shrink-0 tabular-nums">{data.inDegree > 0 ? `${data.inDegree} kullanan` : `${fmt(data.lines)} satır`}</span>
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- klasör düğümü (klasör grafiği)

export type FolderNodeData = {
  label: string;
  path: string;
  files: number;
  lines: number;
  layer: LayerId;
  findings: number;
  dir: Direction;
};
export type FolderFlowNode = Node<FolderNodeData, "folder">;

export function FolderGraphNode({ data, selected }: NodeProps<FolderFlowNode>) {
  const color = LAYER[data.layer].color;
  return (
    <div className={`w-[200px] rounded-lg border bg-surface px-3 py-2 ${selected ? "border-shoal" : "border-line-strong"}`}>
      <Handles dir={data.dir} />
      <div className="flex items-center gap-2">
        <Folder size={14} style={{ color }} className="shrink-0" />
        <span className="min-w-0 flex-1 truncate text-sm font-medium text-ink">{data.label}</span>
        {data.findings > 0 && <span className="text-2xs font-semibold text-sev-high">▲ {data.findings}</span>}
      </div>
      <div className="mt-1 truncate font-mono text-2xs text-ink-faint" title={data.path}>
        {data.path}
      </div>
      <div className="mt-1 text-2xs text-ink-muted">
        {data.files} dosya, {fmt(data.lines)} satır
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- katman düğümü

export type LayerNodeData = {
  layer: LayerId;
  label: string;
  description: string;
  count: number;
  topFiles: string[];
  onFile: (path: string) => void;
  dir: Direction;
};
export type LayerFlowNode = Node<LayerNodeData, "layer">;

export function LayerNode({ data }: NodeProps<LayerFlowNode>) {
  const color = LAYER[data.layer].color;
  return (
    <div className="w-[280px] rounded-xl border border-line-strong bg-surface" style={{ borderTopColor: color, borderTopWidth: 3 }}>
      <Handles dir={data.dir} />
      <div className="px-3.5 pb-3 pt-2.5">
        <div className="flex items-baseline justify-between gap-2">
          <span className="font-display text-base font-semibold text-ink">{data.label}</span>
          <span className="text-xs tabular-nums text-ink-muted">{data.count} dosya</span>
        </div>
        <p className="mt-1 text-xs leading-snug text-ink-muted">{data.description}</p>
        <ul className="mt-2 space-y-0.5">
          {data.topFiles.slice(0, 3).map((f) => (
            <li key={f}>
              <button
                className="nodrag w-full truncate text-left font-mono text-2xs text-ink-faint hover:text-shoal"
                onClick={(e) => {
                  e.stopPropagation();
                  data.onFile(f);
                }}
                title={f}
              >
                {f.split("/").slice(-2).join("/")}
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- klasör ağacı düğümü

export type TreeNodeData = {
  name: string;
  path: string;
  kind: "dir" | "file" | "more";
  expanded?: boolean;
  files?: number;
  lines: number;
  layer?: LayerId | null;
  findings: number;
  maxSeverity?: Severity | null;
  childCount?: number;
  isRoot?: boolean;
};
export type TreeFlowNode = Node<TreeNodeData, "tree">;

export function TreeNode({ data, selected }: NodeProps<TreeFlowNode>) {
  if (data.kind === "more") {
    return (
      <div className="w-[190px] rounded-lg border border-dashed border-line-strong px-3 py-1.5 text-xs text-ink-muted">
        <Handles dir="LR" />
        {data.name}
      </div>
    );
  }
  const isDir = data.kind === "dir";
  const color = data.layer ? LAYER[data.layer].color : "var(--color-ink-faint)";
  return (
    <div
      className={`flex w-[190px] items-center gap-2 rounded-lg border px-2.5 py-1.5 transition-colors ${
        selected ? "border-shoal" : isDir ? "border-line-strong hover:border-ink-faint" : "border-line hover:border-line-strong"
      } ${isDir ? "bg-surface-2" : "bg-surface"}`}
      title={data.path || "/"}
    >
      <Handles dir="LR" />
      {isDir ? (
        data.expanded ? <FolderOpen size={14} className="shrink-0 text-shoal" /> : <Folder size={14} className="shrink-0 text-ink-muted" />
      ) : (
        <File size={13} className="shrink-0" style={{ color }} />
      )}
      <span className="min-w-0 flex-1">
        <span className={`block truncate text-xs ${isDir ? "font-medium text-ink" : "font-mono text-ink"}`}>{data.isRoot ? "proje kökü" : data.name}</span>
        <span className="block truncate text-2xs text-ink-faint">{isDir ? `${data.files} dosya` : `${fmt(data.lines)} satır`}</span>
      </span>
      <RiskMark severity={data.maxSeverity} count={data.findings} />
      {isDir && !data.isRoot && (
        <ChevronRight size={14} className={`shrink-0 text-ink-faint transition-transform ${data.expanded ? "rotate-180" : ""}`} aria-hidden />
      )}
    </div>
  );
}

export const nodeTypes = { file: FileNode, folder: FolderGraphNode, layer: LayerNode, tree: TreeNode };
