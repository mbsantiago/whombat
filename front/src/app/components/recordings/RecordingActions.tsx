import Error from "@/app/error";
import useRecording from "@/app/hooks/api/useRecording";
import RecordingActionsBase from "@/lib/components/recordings/RecordingActions";
import Loading from "@/lib/components/ui/Loading";
import type { Recording } from "@/lib/types";

export default function RecordingActions({
  recording,
  datasetUuid,
  onDeleteRecording,
}: {
  recording: Recording;
  datasetUuid?: string | null;
  onDeleteRecording?: (recording: Recording) => void;
}) {
  const {
    data,
    isLoading,
    error,
    delete: deleteRecording,
    download,
  } = useRecording({
    uuid: recording.uuid,
    datasetUuid,
    recording,
    onDeleteRecording,
  });

  if (isLoading) {
    return <Loading />;
  }

  if (data == null) {
    return <Error error={error || undefined} />;
  }

  return (
    <RecordingActionsBase
      onDeleteRecording={deleteRecording.mutate}
      onDownloadRecording={download}
    />
  );
}
