import { AxiosError } from "axios";
import { describe, expect, it, vi } from "vite-plus/test";

import type { AnnotationTask } from "@/lib/types";

import { GO_TO_MESSAGES, goToTask } from "./goToTask";

const uuid = "00000000-0000-4000-8000-000000000001";
const task = { uuid } as AnnotationTask;

function httpError(status: number) {
  return new AxiosError("failed", "ERR", undefined, undefined, {
    status,
  } as never);
}

describe("goToTask", () => {
  it("returns the task and trims the input", async () => {
    const lookup = vi.fn().mockResolvedValue(task);
    const result = await goToTask(`  ${uuid}\n`, lookup);
    expect(result).toEqual({ status: "found", task });
    expect(lookup).toHaveBeenCalledWith(uuid);
  });

  it("rejects an invalid UUID without sending a request", async () => {
    const lookup = vi.fn();
    const result = await goToTask("not-a-uuid", lookup);
    expect(result).toEqual({
      status: "invalid",
      message: GO_TO_MESSAGES.invalid,
    });
    expect(lookup).not.toHaveBeenCalled();
  });

  it("reports a 404 as not found in this project", async () => {
    const result = await goToTask(
      uuid,
      vi.fn().mockRejectedValue(httpError(404)),
    );
    expect(result.status).toBe("not_found");
  });

  it("reports a server error as an error, not as not found", async () => {
    const result = await goToTask(
      uuid,
      vi.fn().mockRejectedValue(httpError(500)),
    );
    expect(result.status).toBe("error");
  });

  it("reports a network failure as an error", async () => {
    const result = await goToTask(
      uuid,
      vi.fn().mockRejectedValue(new AxiosError("Network Error")),
    );
    expect(result.status).toBe("error");
  });
});
