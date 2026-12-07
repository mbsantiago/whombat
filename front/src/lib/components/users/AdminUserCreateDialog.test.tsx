import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { describe, expect, it, vi } from "vite-plus/test";

import AdminUserCreateDialog from "./AdminUserCreateDialog";

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((resolvePromise) => {
    resolve = resolvePromise;
  });

  return { promise, resolve };
}

function fillAccount(dialog: HTMLElement, username: string) {
  const values = {
    Username: username,
    Name: "Test User",
    Email: `${username}@example.org`,
    Password: "Password123",
    "Confirm password": "Password123",
  };

  for (const [label, value] of Object.entries(values)) {
    fireEvent.change(within(dialog).getByLabelText(label), {
      target: { value },
    });
  }
}

describe("AdminUserCreateDialog", () => {
  it("keeps a reopened draft when an earlier account creation completes", async () => {
    const request = deferred<void>();
    const onCreate = vi.fn(() => request.promise);
    render(<AdminUserCreateDialog onCreate={onCreate} />);

    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    let dialog = await screen.findByRole("dialog");
    fillAccount(dialog, "first_account");
    fireEvent.click(
      within(dialog).getByRole("button", { name: "Create account" }),
    );
    await waitFor(() => expect(onCreate).toHaveBeenCalledTimes(1));

    fireEvent.click(within(dialog).getAllByRole("button")[0]);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());

    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    dialog = await screen.findByRole("dialog");
    fillAccount(dialog, "second_account");

    await act(async () => {
      request.resolve();
      await request.promise;
    });

    expect(screen.getByRole("dialog")).toBeTruthy();
    expect((screen.getByLabelText("Username") as HTMLInputElement).value).toBe(
      "second_account",
    );
  });
});
