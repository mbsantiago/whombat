"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { type ReactNode } from "react";
import { toast } from "react-hot-toast";

import ProjectHeader from "@/app/components/annotation_projects/AnnotationProjectHeader";
import useAnnotationProject from "@/app/hooks/api/useAnnotationProject";
import PageLoading from "@/lib/components/ui/PageLoading";

import AnnotationProjectContext from "../../../contexts/annotationProject";

export default function Layout({ children }: { children: ReactNode }) {
  const params = useSearchParams();
  const router = useRouter();

  const uuid = params.get("annotation_project_uuid");

  if (uuid == null) {
    toast.error("Annotation project uuid not specified.");
    router.push("/annotation_projects/");
  }

  // Fetch the annotation project.
  const project = useAnnotationProject({
    uuid: uuid as string,
  });

  if (project.isLoading) {
    return <PageLoading />;
  }

  if (project.isError || project.data == null) {
    toast.error("Annotation project not found.");
    router.push("/annotation_projects/");
    return;
  }

  return (
    <AnnotationProjectContext.Provider value={project.data}>
      <ProjectHeader annotationProject={project.data} />
      <div className="flex flex-col grow p-4 w-full">{children}</div>
    </AnnotationProjectContext.Provider>
  );
}
