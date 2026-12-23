import { createStore } from "zustand";
export const kinds = [
  "Start",
  "Input",
  "Agent",
  "Prompt",
  "Tool",
  "Condition",
  "Parallel",
  "Transform",
  "Approval",
  "Output",
  "End",
] as const;
export type Kind = (typeof kinds)[number];
export type Step = {
  id: string;
  kind: Kind;
  label: string;
  value: string;
  x: number;
  y: number;
};
export type Link = { source: string; target: string; route: string };
export type Graph = { name: string; nodes: Step[]; edges: Link[] };
export type SavedGraph = {
  id: string;
  revision: number;
  latest: number;
  graph: Graph;
};
export type Report = { graph: Graph; errors: string[] };
export function initial(): Graph {
  return {
    name: "Untitled workflow",
    nodes: [
      { id: "start", kind: "Start", label: "Start", x: 0, y: 80, value: "" },
      { id: "end", kind: "End", label: "End", x: 500, y: 80, value: "" },
    ],
    edges: [],
  };
}
type History = {
  past: Graph[];
  graph: Graph;
  future: Graph[];
  set: (graph: Graph, previous?: Graph) => void;
  undo: () => void;
  redo: () => void;
};
export function history(graph: Graph) {
  return createStore<History>((set) => ({
    graph,
    past: [],
    future: [],
    set: (next, previous) =>
      set((s) => ({
        graph: next,
        past: [...s.past.slice(-49), previous ?? s.graph],
        future: [],
      })),
    undo: () =>
      set((s) =>
        s.past.length
          ? {
              past: s.past.slice(0, -1),
              graph: s.past[s.past.length - 1],
              future: [s.graph, ...s.future],
            }
          : s,
      ),
    redo: () =>
      set((s) =>
        s.future.length
          ? {
              future: s.future.slice(1),
              graph: s.future[0],
              past: [...s.past, s.graph],
            }
          : s,
      ),
  }));
}
