import { useContext } from "react";

import UserContext from "@/app/contexts/user";
import Error from "@/app/error";
import useRecording from "@/app/hooks/api/useRecording";
import RecordingNotesBase from "@/lib/components/recordings/RecordingNotes";
import Loading from "@/lib/components/ui/Loading";
import type { Recording } from "@/lib/types";

export default function RecordingNotes({
  recording,
  datasetUuid,
}: {
  recording: Recording;
  datasetUuid?: string | null;
}) {
  const currentUser = useContext(UserContext);

  const { data, isLoading, isError, error, addNote, updateNote, removeNote } =
    useRecording({ uuid: recording.uuid, datasetUuid, recording });

  if (isLoading) {
    return <Loading />;
  }

  if (data == null || isError) {
    return <Error error={error || undefined} />;
  }

  return (
    <RecordingNotesBase
      notes={data.notes ?? []}
      currentUser={currentUser}
      onCreateNote={addNote.mutate}
      onUpdateNote={(note, data) => updateNote.mutate({ note, data })}
      onDeleteNote={removeNote.mutate}
    />
  );
}
