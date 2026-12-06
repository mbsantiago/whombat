import { Menu } from "@headlessui/react";
import { ChevronDownIcon } from "@heroicons/react/24/outline";
import { useState } from "react";

import Button from "@/lib/components/ui/Button";
import { DialogOverlay } from "@/lib/components/ui/Dialog";
import type { AdminUser } from "@/lib/types";

type AdministratorAction = "promote" | "demote";

export default function AdminUserAdministratorActions({
  user,
  currentAdminId,
  onSetAdministrator,
  onOpen,
  isSubmitting = false,
  errorMessage,
}: {
  user: AdminUser;
  currentAdminId: string;
  onSetAdministrator: (
    userId: string,
    isAdministrator: boolean,
  ) => Promise<void>;
  onOpen?: () => void;
  isSubmitting?: boolean;
  errorMessage?: string;
}) {
  const [pendingAction, setPendingAction] =
    useState<AdministratorAction | null>(null);
  const isSelf = user.id === currentAdminId;
  const canChangeAdministrator =
    user.is_active && (!user.is_superuser || isSelf);
  const isOpen = pendingAction !== null;
  const confirmation = pendingAction
    ? getConfirmation(pendingAction, user)
    : undefined;
  const label = user.is_superuser ? "Administrator" : "User";

  function showConfirmation(action: AdministratorAction) {
    onOpen?.();
    setPendingAction(action);
  }

  async function confirmAction() {
    if (!pendingAction) return;

    try {
      await onSetAdministrator(user.id, pendingAction === "promote");
      setPendingAction(null);
    } catch {
      // The mutation hook provides a user-facing error message.
    }
  }

  return (
    <>
      {canChangeAdministrator ? (
        <Menu as="div" className="relative inline-flex">
          <Menu.Button
            type="button"
            className={`inline-flex items-center gap-1.5 rounded-full px-2 py-1 text-xs font-medium outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 ${statusClass(user.is_superuser)}`}
            aria-label={`Administrator status: ${label}`}
            disabled={isSubmitting}
          >
            <StatusDot isPositive={user.is_superuser} />
            {label}
            <ChevronDownIcon className="h-3 w-3" aria-hidden="true" />
          </Menu.Button>
          <Menu.Items
            anchor={{ to: "bottom end", gap: 4 }}
            portal
            className="z-50 min-w-44 rounded-md border border-stone-200 bg-white p-1 shadow-lg focus:outline-hidden dark:border-stone-700 dark:bg-stone-800"
          >
            <Menu.Item>
              {({ active }) => (
                <button
                  type="button"
                  className={menuItemClass(active)}
                  onClick={() =>
                    showConfirmation(user.is_superuser ? "demote" : "promote")
                  }
                >
                  {user.is_superuser ? "Remove admin status" : "Make admin"}
                </button>
              )}
            </Menu.Item>
          </Menu.Items>
        </Menu>
      ) : (
        <StatusPill isPositive={user.is_superuser} label={label} />
      )}

      <DialogOverlay
        title={confirmation?.title}
        isOpen={isOpen}
        onClose={() => setPendingAction(null)}
      >
        {() =>
          confirmation ? (
            <div className="flex w-full max-w-lg flex-col gap-4">
              <p className="text-sm text-stone-600 dark:text-stone-300">
                {confirmation.message}
              </p>
              {errorMessage && <ErrorMessage>{errorMessage}</ErrorMessage>}
              <div className="flex justify-end gap-2">
                <Button
                  type="button"
                  variant="secondary"
                  mode="outline"
                  disabled={isSubmitting}
                  onClick={() => setPendingAction(null)}
                >
                  Cancel
                </Button>
                <Button
                  type="button"
                  variant={confirmation.variant}
                  disabled={isSubmitting}
                  onClick={() => void confirmAction()}
                >
                  {confirmation.buttonLabel}
                </Button>
              </div>
            </div>
          ) : null
        }
      </DialogOverlay>
    </>
  );
}

function getConfirmation(
  action: AdministratorAction,
  user: AdminUser,
): {
  title: string;
  message: string;
  buttonLabel: string;
  variant: "primary" | "danger";
} {
  if (action === "promote") {
    return {
      title: `Make ${user.username} an admin?`,
      message:
        "They will be able to manage accounts and use administrator tools.",
      buttonLabel: "Confirm promotion",
      variant: "primary",
    };
  }

  return {
    title: "Remove admin access from your account?",
    message:
      "You will lose access to administrator tools. Whombat will block this if no other active administrator remains.",
    buttonLabel: "Confirm self-demotion",
    variant: "danger",
  };
}

function statusClass(isPositive: boolean) {
  return isPositive
    ? "bg-emerald-100 text-emerald-800 hover:bg-emerald-200 dark:bg-emerald-950 dark:text-emerald-200 dark:hover:bg-emerald-900"
    : "bg-stone-100 text-stone-600 hover:bg-stone-200 dark:bg-stone-800 dark:text-stone-300 dark:hover:bg-stone-700";
}

function StatusPill({
  isPositive,
  label,
}: {
  isPositive: boolean;
  label: string;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2 py-1 text-xs font-medium ${statusClass(isPositive)}`}
    >
      <StatusDot isPositive={isPositive} />
      {label}
    </span>
  );
}

function StatusDot({ isPositive }: { isPositive: boolean }) {
  return (
    <span
      aria-hidden="true"
      className={`h-1.5 w-1.5 rounded-full ${
        isPositive ? "bg-emerald-600 dark:bg-emerald-400" : "bg-stone-500"
      }`}
    />
  );
}

function menuItemClass(isActive: boolean) {
  return `block w-full rounded px-3 py-2 text-left text-sm ${
    isActive
      ? "bg-stone-100 text-stone-900 dark:bg-stone-700 dark:text-stone-100"
      : "text-stone-700 dark:text-stone-200"
  }`;
}

function ErrorMessage({ children }: { children: string }) {
  return (
    <p className="text-sm text-rose-700 dark:text-rose-300" role="alert">
      {children}
    </p>
  );
}
