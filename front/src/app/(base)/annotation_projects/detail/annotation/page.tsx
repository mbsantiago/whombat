"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useContext, useState } from "react";

import AnnotateTasks from "@/app/components/annotation/AnnotationTasks";
import useAnnotationTask from "@/app/hooks/api/useAnnotationTask";
import PageLoading from "@/lib/components/ui/PageLoading";
import type { AnnotationTask } from "@/lib/types";

import AnnotationProjectContext from "../../../../contexts/annotationProject";

export default function Page() {
  const project = useContext(AnnotationProjectContext);
  const router = useRouter();
  const pathname = usePathname();

  const searchParams = useSearchParams();
  const taskUUID = searchParams.get("annotation_task_uuid");

  const { data: task, isLoading } = useAnnotationTask({
    uuid: taskUUID ?? "",
    enabled: taskUUID != null,
  });

  // Only block the whole interface on the very first load. When switching
  // tasks the interface stays mounted so that only parts of it show loading
  // states.
  const [hasLoadedOnce, setHasLoadedOnce] = useState(false);
  if (!isLoading && !hasLoadedOnce) setHasLoadedOnce(true);

  const handleChangeTask = useCallback(
    (task: AnnotationTask) => {
      const params = new URLSearchParams(searchParams);
      params.set("annotation_task_uuid", task.uuid);
      router.replace(`${pathname}?${params}`);
    },
    [router, pathname, searchParams],
  );

  if (isLoading && taskUUID != null && !hasLoadedOnce) {
    return <PageLoading />;
  }

  return (
    <AnnotateTasks
      annotationProject={project}
      annotationTask={task}
      onChangeTask={handleChangeTask}
    />
  );
}
