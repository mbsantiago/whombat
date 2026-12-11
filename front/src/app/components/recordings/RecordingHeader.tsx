import Error from "@/app/error";
import useRecording from "@/app/hooks/api/useRecording";
import RecordingHeaderBase from "@/lib/components/recordings/RecordingHeader";
import Loading from "@/lib/components/ui/Loading";
import type { Recording } from "@/lib/types";

export default function RecordingHeader({
  recording,
  recordingPath,
  datasetUuid,
  onUpdateRecording,
}: {
  recording: Recording;
  recordingPath?: string;
  datasetUuid?: string | null;
  onUpdateRecording?: (data: Recording) => void;
}) {
  const { data, isLoading, error, update } = useRecording({
    uuid: recording.uuid,
    datasetUuid,
    recording,
    onUpdateRecording,
  });

  if (isLoading) {
    return <Loading />;
  }

  if (data == null) {
    return <Error error={error || undefined} />;
  }

  return (
    <RecordingHeaderBase
      recording={data}
      recordingPath={recordingPath}
      onRecordingUpdate={update.mutate}
    />
  );
}
