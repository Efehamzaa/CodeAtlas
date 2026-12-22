"use client";

import type { Edge } from "@xyflow/react";
import { ChevronsDownUp, ChevronsUpDown } from "lucide-react";
import { useMemo, useState } from "react";
import type { TreeNode as TNode } from "@/lib/types";
import { useReportStore } from "@/store/useReportStore";
import { Canvas } from "./Canvas";
import type { TreeFlowNode } from "./nodes";

const MAX_FILES = 12; // bir klasörde ilk başta gösterilen dosya sayısı (alt klasörlerin hepsi gösterilir)
const W = 190;
const H = 40;
const COL_GAP = 70;
const ROW_GAP = 8;
const ROOT_ID = "__root__";

const idOf = (path: string) => path || ROOT_ID;

function findNode(root: TNode, path: string): TNode | null {
  if (root.path === path) return root;
  for (const c of root.children ?? []) {
    if (c.type === "dir" && (path === c.path || path.startsWith(c.path + "/"))) return findNode(c, path);
  }
  return null;
}

function initialExpanded(root: TNode): Set<string> {
  // Kök her zaman açık; tek alt klasörü olan "geçit" klasörleri de açılır (ör. src/main/java/...)
  const set = new Set<string>([root.path]);
  let node: TNode | undefined = root;
  for (let depth = 0; node && depth < 4; depth++) {
    const dirs: TNode[] = (node.children ?? []).filter((c) => c.type === "dir");
    const files = (node.children ?? []).filter((c) => c.type === "file");
    if (dirs.length === 1 && files.length <= 2) {
      set.add(dirs[0].path);
      node = dirs[0];
    } else break;
  }
  return set;
}

/**
 * Klasör yapısını, tıklandıkça açılan soldan sağa bir ağaç diyagramı olarak gösterir.
 * Yerleşim elle yapılır (her yaprak bir satır, ebeveyn çocuklarının ortasında) ki
 * klasörler ve dosyalar depodaki sırayla görünsün.
 */
export function TreeDiagram({ tree, height = 640 }: { tree: TNode; height?: number }) {
  const openFile = useReportStore((s) => s.openFile);
  const selectedFile = useReportStore((s) => s.selectedFile);
  const [expanded, setExpanded] = useState<Set<string>>(() => initialExpanded(tree));
  const [showAll, setShowAll] = useState<Set<string>>(new Set());
  const [focusPath, setFocusPath] = useState<string>(() => [...initialExpanded(tree)].pop() ?? "");

  const { nodes, edges } = useMemo(() => {
    const nodes: TreeFlowNode[] = [];
    const edges: Edge[] = [];
    let row = 0;

    const place = (n: TNode, depth: number, parent: string | null): number => {
      const id = idOf(n.path);
      const isDir = n.type === "dir";
      const node: TreeFlowNode = {
        id,
        type: "tree",
        position: { x: depth * (W + COL_GAP), y: 0 },
        data: {
          name: n.name,
          path: n.path,
          kind: isDir ? "dir" : "file",
          expanded: expanded.has(n.path),
          files: n.files,
          lines: n.lines,
          layer: n.layer,
          findings: n.findings,
          maxSeverity: n.max_severity,
          childCount: n.children?.length,
          isRoot: n.path === "",
        },
      };
      nodes.push(node);
      if (parent) edges.push({ id: `${parent}->${id}`, source: parent, target: id, type: "smoothstep", style: { stroke: "#2c4568" } });

      const kids = isDir && expanded.has(n.path) ? n.children ?? [] : [];
      if (!kids.length) {
        node.position.y = row++ * (H + ROW_GAP);
        return node.position.y;
      }
      const dirs = kids.filter((c) => c.type === "dir");
      const files = kids.filter((c) => c.type === "file");
      const visibleFiles = showAll.has(n.path) ? files : files.slice(0, MAX_FILES);
      const ys = [...dirs, ...visibleFiles].map((c) => place(c, depth + 1, id));
      if (visibleFiles.length < files.length) {
        const moreId = `${id}__more`;
        const y = row++ * (H + ROW_GAP);
        nodes.push({
          id: moreId,
          type: "tree",
          position: { x: (depth + 1) * (W + COL_GAP), y },
          data: { name: `${files.length - visibleFiles.length} dosya daha göster`, path: n.path, kind: "more", lines: 0, findings: 0 },
        });
        edges.push({ id: `${id}->${moreId}`, source: id, target: moreId, type: "smoothstep", style: { stroke: "#2c4568", strokeDasharray: "4 4" } });
        ys.push(y);
      }
      node.position.y = (Math.min(...ys) + Math.max(...ys)) / 2;
      return node.position.y;
    };
    place(tree, 0, null);
    return { nodes, edges };
  }, [tree, expanded, showAll]);

  // Görünümü yeni açılan klasöre ve ilk çocuklarına odakla; bütün ağaca sığdırmak düğümleri okunmaz hâle getirir
  const fitNodes = useMemo(() => {
    const id = idOf(focusPath);
    const kids = edges.filter((e) => e.source === id).map((e) => e.target);
    return [id, ...kids.slice(0, 14)];
  }, [focusPath, edges]);

  const toggle = (path: string) => {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(path) && path !== "") {
        for (const p of [...next]) if (p === path || p.startsWith(path + "/")) next.delete(p);
      } else next.add(path);
      return next;
    });
    setFocusPath(path);
  };

  const expandLevel = () => {
    setExpanded((prev) => {
      const next = new Set(prev);
      for (const p of prev) {
        findNode(tree, p)?.children?.forEach((c) => c.type === "dir" && next.add(c.path));
      }
      return next;
    });
    setFocusPath("");
  };

  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <p className="mr-auto text-sm text-ink-muted">Bir klasöre tıklayarak açın, bir dosyaya tıklayarak ne işe yaradığını görün.</p>
        <button onClick={expandLevel} className="inline-flex items-center gap-1.5 rounded-lg border border-line px-2.5 py-1 text-sm text-ink-muted hover:text-ink">
          <ChevronsUpDown size={14} /> Bir seviye daha aç
        </button>
        <button
          onClick={() => {
            setExpanded(new Set([""]));
            setShowAll(new Set());
            setFocusPath("");
          }}
          className="inline-flex items-center gap-1.5 rounded-lg border border-line px-2.5 py-1 text-sm text-ink-muted hover:text-ink"
        >
          <ChevronsDownUp size={14} /> Tümünü kapat
        </button>
      </div>
      <Canvas
        label="Klasör ağacı diyagramı"
        nodes={nodes}
        edges={edges}
        height={height}
        highlightNeighbors={false}
        fitKey={`${focusPath}|${expanded.size}|${showAll.size}`}
        fitNodes={fitNodes}
        selectedId={selectedFile}
        onNodeClick={(n) => {
          const d = n.data as TreeFlowNode["data"];
          if (d.kind === "dir") toggle(d.path);
          else if (d.kind === "more") {
            setShowAll((s) => new Set(s).add(d.path));
            setFocusPath(d.path);
          } else openFile(d.path);
        }}
      />
    </div>
  );
}
