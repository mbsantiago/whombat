import { useContext } from "react";
import toast from "react-hot-toast";

import UserContext from "@/app/contexts/user";
import useClipAnnotation from "@/app/hooks/api/useClipAnnotation";
import ClipAnnotationNotesBase from "@/lib/components/clip_annotations/ClipAnnotationNotes";
import type { ClipAnnotation } from "@/lib/types";

/**
 * Clip notes panel. While `clipAnnotation` is not available (e.g. the next
 * task is loading) the panel stays on screen in a loading state.
 */
export default function ClipAnnotationNotes({
  clipAnnotation,
}: {
  clipAnnotation?: ClipAnnotation;
}) {
  if (clipAnnotation == null) {
    return <ClipAnnotationNotesBase notes={[]} isLoading />;
  }
  return <LoadedClipAnnotationNotes clipAnnotation={clipAnnotation} />;
}

function LoadedClipAnnotationNotes({
  clipAnnotation,
}: {
  clipAnnotation: ClipAnnotation;
}) {
  const user = useContext(UserContext);
  const {
    data,
    addClipAnnotationNote,
    removeClipAnnotationNote,
    updateClipAnnotationNote,
  } = useClipAnnotation({
    uuid: clipAnnotation?.uuid,
    clipAnnotation,
    onAddClipAnnotationNote: () => toast.success("Note added."),
    onRemoveClipAnnotationNote: () => toast.success("Note removed."),
    onUpdateClipAnnotationNote: () => toast.success("Note updated."),
  });

  return (
    <ClipAnnotationNotesBase
      currentUser={user}
      notes={data?.notes || []}
      onCreateNote={addClipAnnotationNote.mutate}
      onUpdateNote={(note, data) =>
        updateClipAnnotationNote.mutate({ note, data })
      }
      onDeleteNote={removeClipAnnotationNote.mutate}
    />
  );
}
