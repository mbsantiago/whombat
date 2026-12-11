"use client";

import { notFound, useSearchParams } from "next/navigation";

import RecordingDetail from "@/app/components/recordings/RecordingDetail";
import Error from "@/app/error";
import useRecording from "@/app/hooks/api/useRecording";
import PageLoading from "@/lib/components/ui/PageLoading";

export default function Page() {
  const searchParams = useSearchParams();
  const recordingUUID = searchParams.get("recording_uuid") ?? "recording_uuid";
  const datasetUuid = searchParams.get("dataset_uuid");
  const recording = useRecording({
    uuid: recordingUUID,
    datasetUuid,
  });

  if (recordingUUID == null) {
    notFound();
  }

  if (recording.isLoading) {
    return <PageLoading />;
  }

  if (recording.isError || recording.data == null) {
    return <Error error={recording.error || undefined} />;
  }

  return (
    <RecordingDetail recording={recording.data} datasetUuid={datasetUuid} />
  );
}
