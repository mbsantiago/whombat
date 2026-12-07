import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { describe, expect, it, vi } from "vite-plus/test";

import AdminUserPasswordDialog from "./AdminUserPasswordDialog";

const user = {
  id: "00000000-0000-4000-8000-000000000001",
  username: "field_researcher",
};

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((resolvePromise, rejectPromise) => {
    resolve = resolvePromise;
    reject = rejectPromise;
  });

  return { promise, resolve, reject };
}

function fillPassword(dialog: HTMLElement, password: string) {
  fireEvent.change(within(dialog).getByLabelText("New password"), {
    target: { value: password },
  });
  fireEvent.change(within(dialog).getByLabelText("Confirm new password"), {
    target: { value: password },
  });
}

describe("AdminUserPasswordDialog", () => {
  it("keeps a reopened form when an earlier password replacement succeeds", async () => {
    const request = deferred<void>();
    const onReplacePassword = vi.fn(() => request.promise);
    render(
      <AdminUserPasswordDialog
        user={user}
        onReplacePassword={onReplacePassword}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Set password" }));
    let dialog = await screen.findByRole("dialog");
    fillPassword(dialog, "FirstPassword123");
    fireEvent.click(
      within(dialog).getByRole("button", { name: "Replace password" }),
    );
    await waitFor(() => expect(onReplacePassword).toHaveBeenCalledTimes(1));

    fireEvent.click(within(dialog).getAllByRole("button")[0]);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());

    fireEvent.click(screen.getByRole("button", { name: "Set password" }));
    dialog = await screen.findByRole("dialog");
    fillPassword(dialog, "SecondPassword123");

    await act(async () => {
      request.resolve();
      await request.promise;
    });

    expect(screen.getByRole("dialog")).toBeTruthy();
    expect(screen.queryByText("Password replaced.")).toBeNull();
    expect(
      (screen.getByLabelText("New password") as HTMLInputElement).value,
    ).toBe("SecondPassword123");
  });

  it("keeps a reopened form when an earlier password replacement fails", async () => {
    const request = deferred<void>();
    const onReplacePassword = vi.fn(() => request.promise);
    render(
      <AdminUserPasswordDialog
        user={user}
        onReplacePassword={onReplacePassword}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Set password" }));
    let dialog = await screen.findByRole("dialog");
    fillPassword(dialog, "FirstPassword123");
    fireEvent.click(
      within(dialog).getByRole("button", { name: "Replace password" }),
    );
    await waitFor(() => expect(onReplacePassword).toHaveBeenCalledTimes(1));

    fireEvent.click(within(dialog).getAllByRole("button")[0]);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());

    fireEvent.click(screen.getByRole("button", { name: "Set password" }));
    dialog = await screen.findByRole("dialog");
    fillPassword(dialog, "SecondPassword123");

    await act(async () => {
      request.reject(new Error("Request failed"));
      await request.promise.catch(() => {});
    });

    expect(screen.getByRole("dialog")).toBeTruthy();
    expect(
      (screen.getByLabelText("New password") as HTMLInputElement).value,
    ).toBe("SecondPassword123");
  });
});
