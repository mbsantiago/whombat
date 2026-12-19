import { useMutation } from "@tanstack/react-query";
import type { AxiosError } from "axios";
import { useCallback } from "react";
import toast from "react-hot-toast";

import api from "@/app/api";
import DatasetCreateBase from "@/lib/components/datasets/DatasetCreate";
import { describeDatasetCreated } from "@/lib/components/datasets/registrationSummary";
import type { Dataset, DatasetCreate } from "@/lib/types";

export default function DatasetCreate({
  onCreateDataset,
  onError,
}: {
  onCreateDataset?: (project: Dataset) => void;
  onError?: (error: AxiosError) => void;
}) {
  const { mutateAsync } = useMutation({
    mutationFn: api.datasets.create,
    onError: onError,
    onSuccess: onCreateDataset,
  });

  const handleCreateProject = useCallback(
    async (data: DatasetCreate) => {
      return toast.promise(mutateAsync(data), {
        loading:
          "Creating dataset. Scanning files and creating metadata, please wait...",
        success: describeDatasetCreated,
        error: "Failed to create dataset",
      });
    },
    [mutateAsync],
  );

  return (
    <DatasetCreateBase
      onCreateDataset={handleCreateProject}
      onTestStorageConnection={api.datasets.testStorageConnection}
      browseDirectories={api.datasets.browse}
      completeDirectories={api.datasets.complete}
    />
  );
}
