import { useMutation as useReactQueryMutation } from "@tanstack/react-query";
import type { AxiosError } from "axios";
import { useCallback } from "react";
import toast from "react-hot-toast";

import api from "@/app/api";
import useObject from "@/lib/hooks/utils/useObject";
import type {
  Feature,
  Note,
  NoteCreate,
  NoteUpdate,
  Recording,
  RecordingUpdate,
  RecordingWithPath,
  Tag,
} from "@/lib/types";

export default function useRecording({
  uuid,
  datasetUuid,
  recording,
  enabled = true,
  onUpdateRecording,
  onDeleteRecording,
  onAddRecordingTag,
  onDeleteRecordingTag,
  onUpdateRecordingNote,
  onAddRecordingNote,
  onDeleteRecordingNote,
  onAddRecordingFeature,
  onDeleteRecordingFeature,
  onUpdateRecordingFeature,
  onError,
}: {
  uuid: string;
  datasetUuid?: string | null;
  recording?: Recording;
  enabled?: boolean;
  onUpdateRecording?: (recording: Recording) => void;
  onDeleteRecording?: (recording: Recording) => void;
  onAddRecordingTag?: (recording: Recording, tag: Tag) => void;
  onDeleteRecordingTag?: (recording: Recording, tag: Tag) => void;
  onUpdateRecordingNote?: (recording: Recording, note: NoteUpdate) => void;
  onAddRecordingNote?: (recording: Recording, note: NoteCreate) => void;
  onDeleteRecordingNote?: (recording: Recording, note: Note) => void;
  onAddRecordingFeature?: (recording: Recording, feature: Feature) => void;
  onDeleteRecordingFeature?: (recording: Recording, feature: Feature) => void;
  onUpdateRecordingFeature?: (recording: Recording, feature: Feature) => void;
  onError?: (error: AxiosError) => void;
}) {
  if (recording !== undefined && recording.uuid !== uuid) {
    throw new Error("Recording uuid does not match");
  }

  const recordingName =
    datasetUuid === undefined
      ? "recording"
      : `recording-detail:${datasetUuid ?? ""}`;
  const { query, client, setData, useMutation, useDestruction } =
    useObject<RecordingWithPath>({
      id: uuid,
      initialData: recording,
      name: recordingName,
      enabled,
      queryFn: (id) => api.recordings.get(id, datasetUuid ?? undefined),
      onError,
    });

  const invalidateOtherRecordingCaches = useCallback(() => {
    void client.invalidateQueries({
      predicate: ({ queryKey }) => {
        const [name, id] = queryKey;
        const isRecordingQuery =
          name === "recording" ||
          (typeof name === "string" && name.startsWith("recording-detail:"));
        return id === uuid && isRecordingQuery && name !== recordingName;
      },
    });
  }, [client, recordingName, uuid]);

  const updateRecordingCache = useCallback(
    (updated: Recording) => {
      setData((current) => ({ ...current, ...updated, path: current.path }));
      invalidateOtherRecordingCaches();
    },
    [invalidateOtherRecordingCaches, setData],
  );

  const update = useMutation<RecordingUpdate>({
    mutationFn: api.recordings.update,
    withUpdate: false,
    onSuccess: (data) => {
      updateRecordingCache(data);
      toast.success("Recording updated");
      onUpdateRecording?.(data);
    },
  });

  const addTag = useMutation({
    mutationFn: api.recordings.addTag,
    withUpdate: false,
    onSuccess: (data, tag) => {
      updateRecordingCache(data);
      toast.success("Tag added");
      onAddRecordingTag?.(data, tag);
    },
  });

  const removeTag = useMutation({
    mutationFn: api.recordings.removeTag,
    withUpdate: false,
    onSuccess: (data, tag) => {
      updateRecordingCache(data);
      toast.success("Tag removed");
      onDeleteRecordingTag?.(data, tag);
    },
  });

  const addNote = useMutation({
    mutationFn: api.recordings.addNote,
    withUpdate: false,
    onSuccess: (data, note) => {
      updateRecordingCache(data);
      toast.success("Note added");
      onAddRecordingNote?.(data, note);
    },
  });

  const updateNote = useReactQueryMutation({
    mutationFn: ({ note, data }: { note: Note; data: NoteUpdate }) =>
      api.notes.update(note, data),
    onSuccess: async (note) => {
      toast.success("Note updated");
      const { data } = await query.refetch();
      invalidateOtherRecordingCaches();
      if (data != null) {
        onUpdateRecordingNote?.(data, note);
      }
    },
  });

  const removeNote = useMutation({
    mutationFn: api.recordings.removeNote,
    withUpdate: false,
    onSuccess: (data, note) => {
      updateRecordingCache(data);
      toast.success("Note removed");
      onDeleteRecordingNote?.(data, note);
    },
  });

  const addFeature = useMutation({
    mutationFn: api.recordings.addFeature,
    withUpdate: false,
    onSuccess: (data, feature) => {
      updateRecordingCache(data);
      toast.success("Feature added");
      onAddRecordingFeature?.(data, feature);
    },
  });

  const updateFeature = useMutation({
    mutationFn: api.recordings.updateFeature,
    withUpdate: false,
    onSuccess: (data, feature) => {
      updateRecordingCache(data);
      toast.success("Feature updated");
      onUpdateRecordingFeature?.(data, feature);
    },
  });

  const removeFeature = useMutation({
    mutationFn: api.recordings.removeFeature,
    withUpdate: false,
    onSuccess: (data, feature) => {
      updateRecordingCache(data);
      toast.success("Feature removed");
      onDeleteRecordingFeature?.(data, feature);
    },
  });

  const download = useCallback(async () => {
    toast.promise(api.recordings.download(uuid, datasetUuid), {
      loading: "Preparing download, please wait...",
      success: "Download complete",
      error: "Failed to download recording",
    });
  }, [datasetUuid, uuid]);

  const delete_ = useDestruction({
    mutationFn: api.recordings.delete,
    onSuccess: (data) => {
      toast.success("Recording deleted");
      onDeleteRecording?.(data);
    },
  });

  return {
    ...query,
    update,
    addTag,
    removeTag,
    addNote,
    removeNote,
    addFeature,
    updateFeature,
    removeFeature,
    updateNote,
    download,
    delete: delete_,
  };
}
