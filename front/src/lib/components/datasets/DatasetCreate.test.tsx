import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vite-plus/test";

import type { DatasetDirectoryBrowse } from "@/lib/types";

import DatasetCreate from "./DatasetCreate";

describe("dataset creation", () => {
  it("keeps local storage as the default and submits the existing directory configuration", async () => {
    const onCreateDataset = vi.fn();
    render(<DatasetCreate onCreateDataset={onCreateDataset} />);

    expect(screen.getByLabelText("Audio Directory")).toBeTruthy();
    expect(screen.queryByLabelText("Bucket")).toBeNull();
    fireEvent.change(screen.getByLabelText("Name"), {
      target: { value: "Local set" },
    });
    fireEvent.change(screen.getByLabelText("Audio Directory"), {
      target: { value: "/audio" },
    });
    fireEvent.submit(
      screen.getByRole("button", { name: "Create Dataset" }).closest("form")!,
    );

    await waitFor(() =>
      expect(onCreateDataset).toHaveBeenCalledWith({
        name: "Local set",
        storage: {
          config: {
            storage_type: "local",
            schema_version: 1,
            base_dir: "/audio",
          },
          secrets: null,
        },
      }),
    );
  });

  it("shows local storage validation errors before creation", async () => {
    const onCreateDataset = vi.fn();
    render(<DatasetCreate onCreateDataset={onCreateDataset} />);
    fireEvent.change(screen.getByLabelText("Name"), {
      target: { value: "Local set" },
    });
    fireEvent.submit(
      screen.getByRole("button", { name: "Create Dataset" }).closest("form")!,
    );

    expect(await screen.findByText("Audio directory is required")).toBeTruthy();
    expect(onCreateDataset).not.toHaveBeenCalled();
  });

  it("validates S3 storage before checking its connection", async () => {
    const onTestStorageConnection = vi.fn();
    render(<DatasetCreate onTestStorageConnection={onTestStorageConnection} />);
    fireEvent.click(screen.getByRole("radio", { name: /S3/ }));
    fireEvent.click(screen.getByRole("button", { name: "Test connection" }));

    expect(await screen.findByText("Bucket is required")).toBeTruthy();
    expect((await screen.findByRole("status")).textContent).toBe(
      "Fix the storage errors above before testing the connection.",
    );
    expect(onTestStorageConnection).not.toHaveBeenCalled();
  });

  it("shows only the controls for the selected storage type", async () => {
    render(<DatasetCreate />);
    const connection = { name: "Test connection" };
    const subfolders = { name: /Include sub-folders/ };
    const folderTag = { name: /Add folder tag/ };

    expect(screen.queryByRole("button", connection)).toBeNull();
    expect(screen.getByRole("checkbox", subfolders)).toBeTruthy();
    fireEvent.click(screen.getByRole("checkbox", folderTag));

    fireEvent.click(screen.getByRole("radio", { name: /S3/ }));

    expect(screen.getByRole("button", connection)).toBeTruthy();
    expect(screen.queryByRole("checkbox", subfolders)).toBeNull();
    expect(screen.queryByRole("checkbox", folderTag)).toBeNull();

    fireEvent.click(screen.getByRole("radio", { name: /Local/ }));

    expect(screen.queryByRole("button", connection)).toBeNull();
    expect(
      screen.getByRole<HTMLInputElement>("checkbox", subfolders).checked,
    ).toBe(true);
    expect(
      screen.getByRole<HTMLInputElement>("checkbox", folderTag).checked,
    ).toBe(true);
  });

  it("retains form values when creation fails so the user can retry", async () => {
    const onCreateDataset = vi
      .fn()
      .mockRejectedValue(new Error("request failed"));
    render(<DatasetCreate onCreateDataset={onCreateDataset} />);
    fireEvent.change(screen.getByLabelText("Name"), {
      target: { value: "Retry set" },
    });
    fireEvent.change(screen.getByLabelText("Audio Directory"), {
      target: { value: "/audio" },
    });
    fireEvent.submit(
      screen.getByRole("button", { name: "Create Dataset" }).closest("form")!,
    );

    await waitFor(() => expect(onCreateDataset).toHaveBeenCalled());
    expect((screen.getByLabelText("Name") as HTMLInputElement).value).toBe(
      "Retry set",
    );
  });

  it("clears S3 credentials after successful dataset creation", async () => {
    const onCreateDataset = vi.fn().mockResolvedValue(undefined);
    render(<DatasetCreate onCreateDataset={onCreateDataset} />);
    fireEvent.click(screen.getByRole("radio", { name: /S3/ }));
    fireEvent.change(screen.getByLabelText("Name"), {
      target: { value: "S3 set" },
    });
    fireEvent.change(screen.getByLabelText("Bucket"), {
      target: { value: "bird-audio" },
    });
    fireEvent.change(screen.getByLabelText("Access Key ID"), {
      target: { value: "temporary-key" },
    });
    fireEvent.change(screen.getByLabelText("Secret Access Key"), {
      target: { value: "temporary-secret" },
    });
    fireEvent.submit(
      screen.getByRole("button", { name: "Create Dataset" }).closest("form")!,
    );

    await waitFor(() => expect(onCreateDataset).toHaveBeenCalled());
    fireEvent.click(screen.getByRole("radio", { name: /S3/ }));

    expect(
      (screen.getByLabelText("Access Key ID") as HTMLInputElement).value,
    ).toBe("");
    expect(
      (screen.getByLabelText("Secret Access Key") as HTMLInputElement).value,
    ).toBe("");
  });

  it("shows S3 storage validation errors before creation", async () => {
    const onCreateDataset = vi.fn();
    render(<DatasetCreate onCreateDataset={onCreateDataset} />);
    fireEvent.click(screen.getByRole("radio", { name: /S3/ }));
    fireEvent.change(screen.getByLabelText("Name"), {
      target: { value: "S3 set" },
    });
    fireEvent.click(screen.getByRole("radio", { name: /Ambient credentials/ }));
    fireEvent.submit(
      screen.getByRole("button", { name: "Create Dataset" }).closest("form")!,
    );

    expect(await screen.findByText("Bucket is required")).toBeTruthy();
    expect(onCreateDataset).not.toHaveBeenCalled();
  });

  it("shows only the selected S3 authentication inputs", () => {
    render(<DatasetCreate />);
    fireEvent.click(screen.getByRole("radio", { name: /S3/ }));

    expect(screen.getByLabelText("Access Key ID")).toBeTruthy();
    expect(screen.getByLabelText("Secret Access Key")).toBeTruthy();
    expect(screen.queryByLabelText("AWS Profile")).toBeNull();

    fireEvent.click(screen.getByRole("radio", { name: /AWS profile/ }));

    expect(screen.queryByLabelText("Access Key ID")).toBeNull();
    expect(screen.queryByLabelText("Secret Access Key")).toBeNull();
    expect(screen.getByLabelText("AWS Profile")).toBeTruthy();

    fireEvent.click(screen.getByRole("radio", { name: /Ambient credentials/ }));

    expect(screen.queryByLabelText("AWS Profile")).toBeNull();
    expect(screen.queryByLabelText("Access Key ID")).toBeNull();
    expect(screen.queryByLabelText("Secret Access Key")).toBeNull();
  });

  it("submits an AWS profile separately from S3 configuration", async () => {
    const onCreateDataset = vi.fn();
    render(<DatasetCreate onCreateDataset={onCreateDataset} />);
    fireEvent.click(screen.getByRole("radio", { name: /S3/ }));
    fireEvent.change(screen.getByLabelText("Name"), {
      target: { value: "Profile set" },
    });
    fireEvent.change(screen.getByLabelText("Bucket"), {
      target: { value: "bird-audio" },
    });
    fireEvent.click(screen.getByRole("radio", { name: /AWS profile/ }));
    fireEvent.change(screen.getByLabelText("AWS Profile"), {
      target: { value: "field-storage" },
    });
    fireEvent.submit(
      screen.getByRole("button", { name: "Create Dataset" }).closest("form")!,
    );

    await waitFor(() =>
      expect(onCreateDataset).toHaveBeenCalledWith({
        name: "Profile set",
        storage: {
          config: {
            storage_type: "s3",
            schema_version: 1,
            bucket: "bird-audio",
          },
          secrets: { profile: "field-storage" },
        },
      }),
    );
  });

  it("tests the current S3 configuration without creating a dataset", async () => {
    const onCreateDataset = vi.fn();
    const onTestStorageConnection = vi.fn().mockResolvedValue(true);
    render(
      <DatasetCreate
        onCreateDataset={onCreateDataset}
        onTestStorageConnection={onTestStorageConnection}
      />,
    );
    fireEvent.click(screen.getByRole("radio", { name: /S3/ }));
    fireEvent.change(screen.getByLabelText("Bucket"), {
      target: { value: "bird-audio" },
    });
    fireEvent.change(screen.getByLabelText("Access Key ID"), {
      target: { value: "test-access-key" },
    });
    fireEvent.change(screen.getByLabelText("Secret Access Key"), {
      target: { value: "test-secret-key" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Test connection" }));

    await waitFor(() =>
      expect(onTestStorageConnection).toHaveBeenCalledWith({
        config: {
          storage_type: "s3",
          schema_version: 1,
          bucket: "bird-audio",
        },
        secrets: {
          access_key_id: "test-access-key",
          secret_access_key: "test-secret-key",
        },
      }),
    );
    expect(onCreateDataset).not.toHaveBeenCalled();
    expect((await screen.findByRole("status")).textContent).toBe(
      "Connection successful.",
    );
  });

  it("shows a safe failure message when connection testing fails", async () => {
    const secret = "sensitive-test-value";
    const onTestStorageConnection = vi
      .fn()
      .mockRejectedValue(new Error(`Failed for ${secret}`));
    render(<DatasetCreate onTestStorageConnection={onTestStorageConnection} />);
    fireEvent.click(screen.getByRole("radio", { name: /S3/ }));
    fireEvent.change(screen.getByLabelText("Bucket"), {
      target: { value: "bird-audio" },
    });
    fireEvent.click(screen.getByRole("radio", { name: /Ambient credentials/ }));
    fireEvent.click(screen.getByRole("button", { name: "Test connection" }));

    const status = await screen.findByRole("status");
    expect(status.textContent).toContain("Connection failed.");
    expect(status.textContent).not.toContain(secret);
  });

  it("uses ambient credentials without showing credential inputs", async () => {
    const onCreateDataset = vi.fn();
    render(<DatasetCreate onCreateDataset={onCreateDataset} />);
    fireEvent.click(
      screen.getByRole("checkbox", { name: /Include sub-folders/ }),
    );
    fireEvent.click(screen.getByRole("radio", { name: /S3/ }));
    fireEvent.change(screen.getByLabelText("Name"), {
      target: { value: "Ambient set" },
    });
    fireEvent.change(screen.getByLabelText("Bucket"), {
      target: { value: "bird-audio" },
    });
    fireEvent.click(screen.getByRole("radio", { name: /Ambient credentials/ }));

    expect(screen.queryByLabelText("AWS Profile")).toBeNull();
    expect(screen.queryByLabelText("Access Key ID")).toBeNull();
    expect(screen.queryByLabelText("Secret Access Key")).toBeNull();
    fireEvent.submit(
      screen.getByRole("button", { name: "Create Dataset" }).closest("form")!,
    );

    await waitFor(() =>
      expect(onCreateDataset).toHaveBeenCalledWith({
        name: "Ambient set",
        storage: {
          config: {
            storage_type: "s3",
            schema_version: 1,
            bucket: "bird-audio",
          },
          secrets: null,
        },
      }),
    );
  });

  it("shows S3 storage fields instead of local fields", () => {
    render(<DatasetCreate />);
    fireEvent.click(screen.getByRole("radio", { name: /S3/ }));

    expect(screen.queryByLabelText("Audio Directory")).toBeNull();
    expect(screen.getByLabelText("Bucket")).toBeTruthy();
    expect(screen.getByLabelText("Endpoint URL")).toBeTruthy();
    expect(screen.getByLabelText("Access Key ID").getAttribute("type")).toBe(
      "password",
    );
    expect(
      screen.getByLabelText("Secret Access Key").getAttribute("type"),
    ).toBe("password");
  });

  it("submits S3 configuration separately from secret credentials", async () => {
    const onCreateDataset = vi.fn();
    render(<DatasetCreate onCreateDataset={onCreateDataset} />);
    fireEvent.click(screen.getByRole("radio", { name: /S3/ }));
    fireEvent.change(screen.getByLabelText("Name"), {
      target: { value: "Remote set" },
    });
    fireEvent.change(screen.getByLabelText("Bucket"), {
      target: { value: "bird-audio" },
    });
    fireEvent.change(screen.getByLabelText("Endpoint URL"), {
      target: { value: "https://s3.example.test" },
    });
    fireEvent.change(screen.getByLabelText("Access Key ID"), {
      target: { value: "private-key" },
    });
    fireEvent.change(screen.getByLabelText("Secret Access Key"), {
      target: { value: "private-secret" },
    });
    fireEvent.submit(
      screen.getByRole("button", { name: "Create Dataset" }).closest("form")!,
    );

    await waitFor(() =>
      expect(onCreateDataset).toHaveBeenCalledWith({
        name: "Remote set",
        storage: {
          config: {
            storage_type: "s3",
            schema_version: 1,
            bucket: "bird-audio",
            endpoint_url: "https://s3.example.test",
          },
          secrets: {
            access_key_id: "private-key",
            secret_access_key: "private-secret",
          },
        },
      }),
    );
  });

  describe("scan options", () => {
    function getInput(container: HTMLElement, name: string) {
      const element = container.querySelector(`input[name="${name}"]`);
      if (!(element instanceof HTMLInputElement)) {
        throw new Error(`input ${name} not found`);
      }
      return element;
    }

    it("clears the folder tag option when sub-folders are turned off", async () => {
      const onCreateDataset = vi.fn();
      const { container } = render(
        <DatasetCreate onCreateDataset={onCreateDataset} />,
      );

      const include = getInput(container, "include_subfolders");
      const folderTag = getInput(container, "tag_recordings_by_folder");

      // Defaults: sub-folders on, folder tags off.
      expect(include.checked).toBe(true);
      expect(folderTag.checked).toBe(false);

      fireEvent.click(folderTag);
      expect(folderTag.checked).toBe(true);

      fireEvent.click(include);

      // The dependent option must not stay visually ticked.
      expect(include.checked).toBe(false);
      expect(folderTag.checked).toBe(false);
      expect(folderTag.disabled).toBe(true);

      fireEvent.change(screen.getByLabelText("Name"), {
        target: { value: "demo" },
      });
      fireEvent.change(screen.getByLabelText("Audio Directory"), {
        target: { value: "/audio" },
      });
      fireEvent.submit(
        screen.getByRole("button", { name: "Create Dataset" }).closest("form")!,
      );

      await waitFor(() => expect(onCreateDataset).toHaveBeenCalled());
      const payload = onCreateDataset.mock.calls[0][0];
      expect(payload.include_subfolders).toBe(false);
      expect(payload).not.toHaveProperty("tag_recordings_by_folder");
    });

    it("sends the folder tag option when it is turned on", async () => {
      const onCreateDataset = vi.fn();
      const { container } = render(
        <DatasetCreate onCreateDataset={onCreateDataset} />,
      );

      fireEvent.click(getInput(container, "tag_recordings_by_folder"));
      fireEvent.change(screen.getByLabelText("Name"), {
        target: { value: "tagged" },
      });
      fireEvent.change(screen.getByLabelText("Audio Directory"), {
        target: { value: "/audio" },
      });
      fireEvent.submit(
        screen.getByRole("button", { name: "Create Dataset" }).closest("form")!,
      );

      await waitFor(() => expect(onCreateDataset).toHaveBeenCalled());
      const payload = onCreateDataset.mock.calls[0][0];
      expect(payload.tag_recordings_by_folder).toBe(true);
      expect(payload).not.toHaveProperty("include_subfolders");
    });
  });

  it("submits the absolute path picked from the audio root", async () => {
    const onCreateDataset = vi.fn();
    const listing: DatasetDirectoryBrowse = {
      path: "",
      absolute: "/srv/audio",
      parent: null,
      directories: [],
    };
    const browseDirectories = vi.fn().mockResolvedValue(listing);
    render(
      <DatasetCreate
        onCreateDataset={onCreateDataset}
        browseDirectories={browseDirectories}
      />,
    );

    fireEvent.change(screen.getByLabelText("Name"), {
      target: { value: "Picked" },
    });
    const useFolder = await screen.findByRole("button", {
      name: "Use this folder",
    });
    await waitFor(() => expect(useFolder.hasAttribute("disabled")).toBe(false));
    fireEvent.click(useFolder);
    fireEvent.submit(
      screen.getByRole("button", { name: "Create Dataset" }).closest("form")!,
    );

    await waitFor(() =>
      expect(onCreateDataset).toHaveBeenCalledWith({
        name: "Picked",
        storage: {
          config: {
            storage_type: "local",
            schema_version: 1,
            base_dir: "/srv/audio",
          },
          secrets: null,
        },
      }),
    );
  });
});
