import { useCallback, useMemo } from "react";
import { useHotkeys } from "react-hotkeys-hook";

import api from "@/app/api";
import useAudioSettings from "@/app/hooks/settings/useAudioSettings";
import useSpectrogramSettings from "@/app/hooks/settings/useSpectrogramSettings";
import useViewSettings from "@/app/hooks/settings/useViewSettings";
import AnnotationProgress from "@/lib/components/annotation/AnnotationProgress";
import AnnotationTaskBase from "@/lib/components/annotation/AnnotationTask";
import AnnotationTaskStatus from "@/lib/components/annotation_tasks/AnnotationTaskStatus";
import AnnotationTaskFilter from "@/lib/components/filters/AnnotationTaskFilter";
import LoadingPlaceholder from "@/lib/components/ui/LoadingPlaceholder";
import useAnnotateTasks from "@/lib/hooks/annotation/useAnnotateTasks";
import useAnnotationTagPallete from "@/lib/hooks/annotation/useAnnotationTagPalette";
import type { AnnotationProject, AnnotationTask } from "@/lib/types";
import type { GoToKind } from "@/lib/utils/goToTask";

import ClipAnnotationNotes from "../clip_annotations/ClipAnnotationNotes";
import ClipAnnotationTags from "../clip_annotations/ClipAnnotationTags";
import TagSearchBar from "../tags/TagSearchBar";
import ClipAnnotationSpectrogram from "./AnnotationClip";
import AnnotationContext from "./AnnotationContext";
import AnnotationTagPalette from "./AnnotationTagPalette";

export default function AnnotateTasks({
  annotationProject,
  annotationTask,
  onChangeTask,
}: {
  annotationProject: AnnotationProject;
  annotationTask?: AnnotationTask;
  onChangeTask?: (task: AnnotationTask) => void;
}) {
  const audioSettings = useAudioSettings();

  const spectrogramSettings = useSpectrogramSettings();

  const viewSettings = useViewSettings();

  const tagPalette = useAnnotationTagPallete();

  const filter = useMemo(
    () => ({ annotation_project: annotationProject }),
    [annotationProject],
  );

  const tasks = useAnnotateTasks({
    annotationTask,
    filter,
    onChangeTask,
  });

  const { setFilter, clearFilter } = tasks;
  const taskFilter = tasks.filter;
  // Keep the component stable so the filter fields keep their local state
  // while the task list refreshes.
  const FilterMenu = useCallback(
    () => (
      <AnnotationTaskFilter
        filter={taskFilter}
        onChangeField={setFilter}
        onClearField={clearFilter}
        TagSearchBar={TagSearchBar}
      />
    ),
    [taskFilter, setFilter, clearFilter],
  );

  const lookupTask = useCallback(
    async (kind: GoToKind, uuid: string) => {
      const project = annotationProject.uuid;
      switch (kind) {
        case "task":
          return api.annotationTasks.get(uuid, project);
        case "clip_annotation": {
          // An annotation belongs to a single project, so look up its task
          // and then check that the task is in this project.
          const task = await api.clipAnnotations.getAnnotationTask(uuid);
          return api.annotationTasks.get(task.uuid, project);
        }
        case "sound_event_annotation": {
          const task = await api.soundEventAnnotations.getAnnotationTask(uuid);
          return api.annotationTasks.get(task.uuid, project);
        }
      }
    },
    [annotationProject.uuid],
  );

  // While the next task loads, the previous clip annotation is kept as
  // placeholder data. Only use it once it belongs to the current task.
  const isLoadingAnnotations =
    tasks.annotations.isPlaceholderData || tasks.annotations.isLoading;
  // After a failed load the context panel shows the error. Hide the tags and
  // notes panels instead of leaving them spinning; they come back when a
  // retry succeeds.
  const annotationsFailed =
    tasks.annotations.isError && !tasks.annotations.isPlaceholderData;
  const clipAnnotation = isLoadingAnnotations
    ? undefined
    : tasks.annotations.data;

  useHotkeys("n", tasks.nextTask, {
    description: "Go to next task",
  });

  useHotkeys("p", tasks.prevTask, {
    description: "Go to previous task",
  });

  useHotkeys("g", () => tasks.markCompleted.mutate(), {
    description: "Mark current task as completed",
  });

  useHotkeys("r", () => tasks.markRejected.mutate(), {
    description: "Mark current task as rejected (for review)",
  });

  useHotkeys("v", () => tasks.markVerified.mutate(), {
    description: "Mark current task as verified",
  });

  useHotkeys("c", () => tagPalette.clearTags(), {
    description: "Clear all tags from the tag palette",
  });

  return (
    <AnnotationTaskBase
      selectedTask={tasks.task}
      TaskStatus={
        <AnnotationTaskStatus
          task={tasks.task || undefined}
          onDone={tasks.markCompleted.mutate}
          onReview={tasks.markRejected.mutate}
          onVerify={tasks.markVerified.mutate}
          onRemoveBadge={tasks.removeBadge.mutate}
        />
      }
      Progress={
        <AnnotationProgress
          currentTask={tasks.task ?? undefined}
          tasks={tasks.tasks}
          instructions={annotationProject.annotation_instructions || ""}
          onNext={tasks.nextTask}
          onPrevious={tasks.prevTask}
          current={tasks.current}
          filter={tasks.filter}
          fixedFilterFields={["annotation_project"]}
          onGoToTask={tasks.goToTask}
          onLookupTask={lookupTask}
          sort={tasks.sort}
          onChangeSort={tasks.setSort}
          isLoading={tasks.isLoading}
          FilterMenu={FilterMenu}
        />
      }
      Context={
        tasks.task != null ? (
          <AnnotationContext task={tasks.task} onTagClick={tagPalette.addTag} />
        ) : undefined
      }
      TagPalette={
        <AnnotationTagPalette
          tags={tagPalette.tags}
          clipAnnotation={clipAnnotation}
          onAddTag={tagPalette.addTag}
          onRemoveTag={tagPalette.removeTag}
        />
      }
      ClipTags={
        tasks.task != null && !annotationsFailed ? (
          <ClipAnnotationTags clipAnnotation={clipAnnotation} />
        ) : undefined
      }
      ClipNotes={
        tasks.task != null && !annotationsFailed ? (
          <ClipAnnotationNotes clipAnnotation={clipAnnotation} />
        ) : undefined
      }
      Spectrogram={
        clipAnnotation != null ? (
          <ClipAnnotationSpectrogram
            clipAnnotation={clipAnnotation}
            audioSettings={audioSettings}
            viewSettings={viewSettings}
            spectrogramSettings={spectrogramSettings}
            tagPalette={tagPalette}
          />
        ) : isLoadingAnnotations ? (
          <LoadingPlaceholder className="min-h-[40rem]" />
        ) : undefined
      }
    />
  );
}
