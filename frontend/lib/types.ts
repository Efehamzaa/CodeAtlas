export type Severity = "critical" | "high" | "medium" | "low" | "info";
export type LayerId = "entry" | "ui" | "api" | "service" | "data" | "config" | "util" | "test" | "other";
export type FindingCategory = "secrets" | "code" | "dependencies" | "config";

export interface Advisory {
  id: string;
  cve: string | null;
  summary: string;
  severity: Severity;
  fixed: string | null;
}

export interface Finding {
  id: string;
  rule_id: string;
  title: string;
  category: FindingCategory;
  severity: Severity;
  confidence: "high" | "medium" | "low";
  file_path: string;
  line: number | null;
  snippet: string | null;
  description: string;
  beginner_explanation: string;
  recommendation: string;
  cwe: string | null;
  references: string[];
  in_test: boolean;
  score_impact: number;
  package: {
    name: string;
    ecosystem: string;
    version: string;
    fixed_version: string | null;
    cvss: number | null;
    advisories: Advisory[];
    is_dev: boolean;
  } | null;
}

export interface Risk {
  score: number;
  level: "low" | "medium" | "high" | "critical";
  label: string;
  headline: string;
  summary: string;
  raw_points: number;
  counts: Record<Severity, number>;
  breakdown: { category: FindingCategory; label: string; count: number; points: number; share: number }[];
  top_drivers: { id: string; title: string; file_path: string; line: number | null; severity: Severity; points: number }[];
  floor_reason: string | null;
  methodology: string[];
}

export interface TreeNode {
  name: string;
  path: string;
  type: "dir" | "file";
  children?: TreeNode[];
  files?: number;
  lines: number;
  language?: string | null;
  layer?: LayerId | null;
  findings: number;
  max_severity?: Severity | null;
}

export interface GraphNode {
  id: string;
  label: string;
  folder: string;
  layer: LayerId;
  language: string;
  lines: number;
  in_degree: number;
  out_degree: number;
  is_entry: boolean;
  findings: number;
  max_severity: Severity | null;
  summary: string | null;
}

export interface FolderNode {
  id: string;
  label: string;
  path: string;
  files: number;
  lines: number;
  layer: LayerId;
  findings: number;
}

export interface Symbol {
  name: string;
  kind: "class" | "function" | "component" | "method" | "type" | "constant";
  line: number;
  detail: string | null;
}

export interface FileDetail {
  path: string;
  language: string;
  lines: number;
  docstring: string | null;
  imports: string[];
  symbols: Symbol[];
  routes: { method: string; path: string; handler: string; line: number }[];
  entry_signals: string[];
  layer: LayerId;
  imports_local: string[];
  imported_by: string[];
  imports_external?: string[];
  parse_error: boolean;
}

export interface Route {
  method: string;
  path: string;
  handler: string;
  file: string;
  line: number;
}

export interface Architecture {
  tree: TreeNode;
  file_graph: { nodes: GraphNode[]; edges: { source: string; target: string }[]; truncated: boolean; total_nodes: number };
  folder_graph: { depth: number; nodes: FolderNode[]; edges: { source: string; target: string; weight: number }[] };
  layers: { id: LayerId; label: string; description: string; count: number; lines: number; top_files: string[] }[];
  layer_edges: { source: LayerId; target: LayerId; weight: number }[];
  entry_points: { path: string; reason: string }[];
  routes: Route[];
  hubs: { path: string; used_by: number; layer: LayerId; summary: string | null }[];
  cycles: string[][];
  external_usage: { name: string; count: number }[];
  files: Record<string, FileDetail>;
}

export interface Technology {
  name: string;
  category: string;
  category_label: string;
  description: string;
  evidence: string;
  version: string | null;
}

export interface Dependency {
  name: string;
  ecosystem: "PyPI" | "npm";
  version: string | null;
  spec: string | null;
  source_file: string;
  is_dev: boolean;
  exact: boolean;
  auxiliary: boolean;
  vulnerabilities: number;
  max_severity: Severity | null;
}

export interface Guide {
  project_type: string;
  summary: string;
  readme_excerpt: string | null;
  readme_path: string | null;
  reading_order: { path: string; reason: string; kind: string }[];
  run_steps: { title: string; command: string; cwd: string | null; note: string | null }[];
  concepts: { term: string; description: string }[];
}

export interface AIExplanation {
  available: boolean;
  reason?: string;
  model?: string;
  overview?: string;
  how_it_works?: string;
  security_advice?: string;
  first_tasks?: string[];
}

export interface Report {
  id: string;
  created_at: string;
  duration_seconds: number;
  repository: { url: string; host: string; owner: string; name: string; full_name: string; commit: string | null };
  stats: {
    total_files: number;
    code_files: number;
    code_lines: number;
    total_lines: number;
    test_files: number;
    skipped_large_files: number;
    truncated: boolean;
    languages: { name: string; files: number; lines: number; percent: number; color: string }[];
  };
  technologies: Technology[];
  dependencies: Dependency[];
  security: {
    risk: Risk;
    findings: Finding[];
    scan: { files_scanned: number; rules: number; dependencies_checked: number; dependency_check: "ok" | "skipped" | "failed" | "partial" };
  };
  architecture: Architecture;
  guide: Guide;
  ai: AIExplanation;
}

export interface JobStatus {
  id: string;
  status: "queued" | "running" | "completed" | "failed";
  step: string | null;
  progress: number;
  steps?: { id: string; label: string }[];
  error: string | null;
  repository?: { url: string; owner: string; name: string };
  report?: Report;
}

export interface RecentAnalysis {
  id: string;
  repo_url: string;
  name: string;
  owner: string;
  risk_score: number;
  risk_level: Risk["level"];
  finding_count: number;
  created_at: string | null;
}
