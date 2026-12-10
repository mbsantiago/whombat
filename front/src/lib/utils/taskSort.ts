/** The ways the annotation tasks can be ordered. */
export type TaskSortKey =
  | "created_on"
  | "completed_on"
  | "recording_date"
  | "random";

export type TaskSort = {
  key: TaskSortKey;
  /** Whether the order is reversed. It does not apply to `random`. */
  descending: boolean;
  /** Seed of the random order: the same seed always gives the same order. */
  seed: number;
};

export const TASK_SORT_KEYS: TaskSortKey[] = [
  "created_on",
  "completed_on",
  "recording_date",
  "random",
];

export const TASK_SORT_LABELS: Record<TaskSortKey, string> = {
  created_on: "Creation date",
  completed_on: "Completion date",
  recording_date: "Recording date",
  random: "Random",
};

export const TASK_SORT_DESCRIPTIONS: Record<TaskSortKey, string> = {
  created_on: "When the task was added to the project.",
  completed_on:
    "When the task was marked as completed. Unfinished tasks go last.",
  recording_date:
    "The date and time the recording was made. Recordings without a date go last.",
  random: "A shuffled order that stays the same until you reshuffle.",
};

/** The order of the tasks before the user picks one: newest first. */
export const DEFAULT_TASK_SORT: TaskSort = {
  key: "created_on",
  descending: true,
  seed: 0,
};

/** The `sort_by` value the API expects. */
export function toSortBy(sort: TaskSort): string {
  if (sort.key === "random") return "random";
  return `${sort.descending ? "-" : ""}${sort.key}`;
}

/** A new seed, for a different random order. */
export function newSeed(): number {
  return Math.floor(Math.random() * 2 ** 31);
}
