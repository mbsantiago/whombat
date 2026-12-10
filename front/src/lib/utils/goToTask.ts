import { isAxiosError } from "axios";
import { z } from "zod";

import type { AnnotationTask } from "@/lib/types";

/** What kind of UUID the user is entering in the "Go to" menu. */
export type GoToKind = "task" | "clip_annotation" | "sound_event_annotation";

export const GO_TO_LABELS: Record<GoToKind, string> = {
  task: "Task",
  clip_annotation: "Clip annotation",
  sound_event_annotation: "Sound event annotation",
};

/** Short names for the closed select, where the full names do not fit. */
export const GO_TO_SHORT_LABELS: Record<GoToKind, string> = {
  task: "Task",
  clip_annotation: "Clip",
  sound_event_annotation: "Event",
};

export type GoToResult =
  | { status: "found"; task: AnnotationTask }
  | { status: "invalid" | "not_found" | "error"; message: string };

export const GO_TO_MESSAGES = {
  invalid: "That is not a valid UUID.",
  not_found: "Not found in this project.",
  error: "Something went wrong. Check your connection and try again.",
} as const;

const uuidSchema = z.string().uuid();

/**
 * Look up the task for a UUID entered by the user.
 *
 * The input is trimmed and checked before any request is sent. Only a 404 is
 * reported as "not found"; every other failure is reported as an error.
 */
export async function goToTask(
  input: string,
  lookup: (uuid: string) => Promise<AnnotationTask>,
): Promise<GoToResult> {
  const parsed = uuidSchema.safeParse(input.trim());
  if (!parsed.success) {
    return { status: "invalid", message: GO_TO_MESSAGES.invalid };
  }
  try {
    return { status: "found", task: await lookup(parsed.data) };
  } catch (error) {
    if (isAxiosError(error) && error.response?.status === 404) {
      return { status: "not_found", message: GO_TO_MESSAGES.not_found };
    }
    return { status: "error", message: GO_TO_MESSAGES.error };
  }
}
