import type { DatasetCreateResult } from "@/lib/types";

/** Describe how many files a new dataset registered, in one sentence. */
export function describeDatasetCreated(result: DatasetCreateResult): string {
  const registration = result.registration;
  if (registration == null) return "Dataset created";

  const parts = [
    `${registration.registered + registration.already_bound} files`,
  ];
  if (registration.duplicates) {
    parts.push(`${registration.duplicates} duplicates`);
  }
  if (registration.failures) {
    parts.push(`${registration.failures} failed`);
  }

  const warning = registration.folder_tag_warning;
  return `Dataset created: ${parts.join(", ")}${warning ? `. ${warning}` : ""}`;
}
