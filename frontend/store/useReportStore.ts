import { create } from "zustand";

export type TabId = "overview" | "security" | "architecture" | "dependencies" | "guide";

interface ReportUIState {
  tab: TabId;
  selectedFile: string | null;
  findingFocus: string | null;
  setTab: (tab: TabId) => void;
  openFile: (path: string | null) => void;
  focusFinding: (id: string | null) => void;
  reset: () => void;
}

export const useReportStore = create<ReportUIState>((set) => ({
  tab: "overview",
  selectedFile: null,
  findingFocus: null,
  setTab: (tab) => {
    set({ tab });
    if (typeof window !== "undefined") {
      const url = new URL(window.location.href);
      url.searchParams.set("tab", tab);
      window.history.replaceState(null, "", url);
      window.scrollTo({ top: 0 });
    }
  },
  openFile: (path) => set({ selectedFile: path }),
  focusFinding: (id) => set({ findingFocus: id, tab: "security" }),
  reset: () => set({ tab: "overview", selectedFile: null, findingFocus: null }),
}));
