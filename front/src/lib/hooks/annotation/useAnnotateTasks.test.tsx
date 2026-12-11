import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vite-plus/test";

const { tasksApi } = vi.hoisted(() => ({
  tasksApi: { getMany: vi.fn(), getAnnotations: vi.fn() },
}));

vi.mock("@/app/api", () => ({
  default: { annotationTasks: tasksApi },
}));

import useAnnotateTasks from "./useAnnotateTasks";

function task(n: number) {
  return {
    uuid: `00000000-0000-4000-8000-00000000000${n}`,
    status_badges: [],
    created_on: new Date("2026-01-01T00:00:00Z"),
  };
}

const [a, b, c] = [task(1), task(2), task(3)];

function wrapper({ children }: { children: ReactNode }) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}

/** A server that returns the tasks in a different order for each sort. */
function serveOrders() {
  tasksApi.getMany.mockImplementation(async (query: { sort_by?: string }) => {
    const items = query.sort_by === "random" ? [c, a, b] : [a, b, c];
    return { items, total: items.length, limit: -1, offset: 0 };
  });
}

afterEach(() => {
  vi.clearAllMocks();
});

describe("useAnnotateTasks sorting", () => {
  it("asks for newest first until another order is picked", async () => {
    serveOrders();
    renderHook(() => useAnnotateTasks({}), { wrapper });
    await waitFor(() => expect(tasksApi.getMany).toHaveBeenCalled());
    expect(tasksApi.getMany.mock.calls[0][0]).toMatchObject({
      sort_by: "-created_on",
    });
  });

  it("sends the chosen order and seed to the server", async () => {
    serveOrders();
    const { result } = renderHook(() => useAnnotateTasks({}), { wrapper });
    await waitFor(() => expect(result.current.tasks).toHaveLength(3));

    act(() =>
      result.current.setSort({ key: "random", descending: false, seed: 42 }),
    );

    await waitFor(() =>
      expect(tasksApi.getMany).toHaveBeenLastCalledWith(
        expect.objectContaining({ sort_by: "random", seed: 42 }),
      ),
    );
  });

  it("lists the tasks in the order of the sort", async () => {
    serveOrders();
    const { result } = renderHook(() => useAnnotateTasks({}), { wrapper });
    await waitFor(() => expect(result.current.tasks).toHaveLength(3));
    expect(result.current.tasks.map((t) => t.uuid)).toEqual([
      a.uuid,
      b.uuid,
      c.uuid,
    ]);

    act(() =>
      result.current.setSort({ key: "random", descending: false, seed: 1 }),
    );

    await waitFor(() =>
      expect(result.current.tasks.map((t) => t.uuid)).toEqual([
        c.uuid,
        a.uuid,
        b.uuid,
      ]),
    );
  });

  it("moves to the next task in the order of the sort", async () => {
    serveOrders();
    const { result } = renderHook(
      () => useAnnotateTasks({ annotationTask: a as any }),
      { wrapper },
    );
    await waitFor(() => expect(result.current.tasks).toHaveLength(3));
    act(() =>
      result.current.setSort({ key: "random", descending: false, seed: 1 }),
    );
    // In the random order a is second, between c and b.
    await waitFor(() => expect(result.current.current).toBe(1));

    act(() => result.current.nextTask());

    expect(result.current.task?.uuid).toBe(b.uuid);
  });

  it("moves to the previous task in the order of the sort", async () => {
    serveOrders();
    const { result } = renderHook(
      () => useAnnotateTasks({ annotationTask: a as any }),
      { wrapper },
    );
    await waitFor(() => expect(result.current.tasks).toHaveLength(3));
    act(() =>
      result.current.setSort({ key: "random", descending: false, seed: 1 }),
    );
    await waitFor(() => expect(result.current.current).toBe(1));

    act(() => result.current.prevTask());

    expect(result.current.task?.uuid).toBe(c.uuid);
  });
});

describe("useAnnotateTasks URL synchronization", () => {
  function renderWithTask(initial: typeof a, onChangeTask = vi.fn()) {
    serveOrders();
    return renderHook(
      ({ task }) =>
        useAnnotateTasks({ annotationTask: task as any, onChangeTask }),
      { wrapper, initialProps: { task: initial } },
    );
  }

  it("selects the task the URL moves to", async () => {
    const { result, rerender } = renderWithTask(a);
    await waitFor(() => expect(result.current.tasks).toHaveLength(3));
    expect(result.current.task?.uuid).toBe(a.uuid);

    // For example the browser history moves to a task that was not loaded.
    rerender({ task: b });

    await waitFor(() => expect(result.current.task?.uuid).toBe(b.uuid));
  });

  it("keeps the selection when the URL catches up with a navigation", async () => {
    const onChangeTask = vi.fn();
    const { result, rerender } = renderWithTask(a, onChangeTask);
    await waitFor(() => expect(result.current.tasks).toHaveLength(3));

    act(() => result.current.nextTask());
    act(() => result.current.nextTask());
    expect(result.current.task?.uuid).toBe(c.uuid);

    // The URL follows with each step, one behind the selection.
    rerender({ task: b });
    expect(result.current.task?.uuid).toBe(c.uuid);
    rerender({ task: c });
    expect(result.current.task?.uuid).toBe(c.uuid);
    expect(onChangeTask).toHaveBeenCalledTimes(2);
  });
});
