import { it, expect } from "vitest";
import { initial, history } from "../src/graph";
it("bounds history and discards redo after a new edit", () => {
  const s = history(initial());
  for (let i = 0; i < 60; i++)
    s.getState().set({ ...initial(), name: String(i) });
  expect(s.getState().past.length).toBe(50);
  s.getState().undo();
  expect(s.getState().graph.name).toBe("58");
  s.getState().set(initial());
  expect(s.getState().future).toEqual([]);
});
