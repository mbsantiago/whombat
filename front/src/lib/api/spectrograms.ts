import * as schemas from "@/lib/schemas";
import type * as types from "@/lib/types";

const DEFAULT_ENDPOINTS = {
  get: "/api/v1/spectrograms/",
  datasetBase: "/api/v1/spectrograms/datasets/",
};

export function registerSpectrogramAPI({
  endpoints = DEFAULT_ENDPOINTS,
  baseUrl = "",
}: {
  endpoints?: typeof DEFAULT_ENDPOINTS;
  baseUrl?: string;
}) {
  function getUrl({
    uuid,
    datasetUuid,
    interval,
    ...rest
  }: {
    uuid: string;
    datasetUuid?: string | null;
    interval: types.Interval;
  } & types.SpectrogramParameters) {
    const parsed_params = schemas.SpectrogramParametersSchema.parse(rest);
    const parsed_segment = schemas.IntervalSchema.parse(interval);

    const query = {
      recording_uuid: datasetUuid == null ? uuid : undefined,
      start_time: parsed_segment.min,
      end_time: parsed_segment.max,
      ...parsed_params,
    };

    const params = new URLSearchParams(
      Object.fromEntries(
        Object.entries(query)
          .filter(([, value]) => value != null)
          .map(([key, value]) => [key, (value as any).toString()]),
      ),
    );

    const endpoint =
      datasetUuid == null
        ? endpoints.get
        : `${endpoints.datasetBase}${encodeURIComponent(datasetUuid)}/recordings/${encodeURIComponent(uuid)}/`;
    return `${baseUrl}${endpoint}?${params}`;
  }

  return {
    getUrl,
  };
}
