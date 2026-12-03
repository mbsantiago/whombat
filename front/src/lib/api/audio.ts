import { DEFAULT_AUDIO_SETTINGS } from "@/lib/constants";
import * as schemas from "@/lib/schemas";
import type * as types from "@/lib/types";

const DEFAULT_ENDPOINTS = {
  download: "/api/v1/audio/download/",
  stream: "/api/v1/audio/stream/",
  datasetBase: "/api/v1/audio/datasets/",
};

export function registerAudioAPI({
  endpoints = DEFAULT_ENDPOINTS,
  baseUrl = "",
}: {
  endpoints?: typeof DEFAULT_ENDPOINTS;
  baseUrl?: string;
}) {
  function getStreamUrl({
    recording,
    datasetUuid,
    speed = 1,
    startTime,
    endTime,
  }: {
    recording: Pick<types.Recording, "uuid">;
    datasetUuid?: string | null;
    speed?: number;
    startTime?: number;
    endTime?: number;
  }) {
    // Get url
    const params: Record<string, string> = {};
    if (datasetUuid == null) {
      params.recording_uuid = recording.uuid;
    }

    if (speed != null) {
      params["speed"] = speed.toString();
    }
    if (startTime != null) {
      params["start_time"] = startTime.toString();
    }
    if (endTime != null) {
      params["end_time"] = endTime.toString();
    }

    const urlparams = new URLSearchParams(params);
    const endpoint =
      datasetUuid == null
        ? endpoints.stream
        : `${endpoints.datasetBase}${encodeURIComponent(datasetUuid)}/recordings/${encodeURIComponent(recording.uuid)}/stream/`;
    return `${baseUrl}${endpoint}?${urlparams}`;
  }

  function getDownloadUrl({
    recording,
    datasetUuid,
    segment,
    parameters = DEFAULT_AUDIO_SETTINGS,
  }: {
    recording: Pick<types.Recording, "uuid">;
    datasetUuid?: string | null;
    segment?: types.Interval;
    parameters?: types.AudioSettings;
  }) {
    // Validate parameters
    const parsed_params = schemas.AudioSettingsSchema.parse(parameters);

    if (segment != null) {
      segment = schemas.IntervalSchema.parse(segment);
    }

    // Construct query
    const query = {
      recording_uuid: datasetUuid == null ? recording.uuid : undefined,
      start_time: segment?.min,
      end_time: segment?.max,
      ...parsed_params,
    };

    const params = new URLSearchParams(
      Object.fromEntries(
        Object.entries(query)
          .filter(([, value]) => value != null)
          .map(([key, value]) => [key, value?.toString() || ""]),
      ),
    );

    const endpoint =
      datasetUuid == null
        ? endpoints.download
        : `${endpoints.datasetBase}${encodeURIComponent(datasetUuid)}/recordings/${encodeURIComponent(recording.uuid)}/download/`;
    return `${baseUrl}${endpoint}?${params}`;
  }

  return {
    getDownloadUrl,
    getStreamUrl,
  } as const;
}
