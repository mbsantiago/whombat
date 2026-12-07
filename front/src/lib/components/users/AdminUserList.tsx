import type { ReactNode } from "react";

import Search from "@/lib/components/inputs/Search";
import Toggle from "@/lib/components/inputs/Toggle";
import Empty from "@/lib/components/ui/Empty";
import Loading from "@/lib/components/ui/Loading";
import AdminUserActivationActions from "@/lib/components/users/AdminUserActivationActions";
import AdminUserAdministratorActions from "@/lib/components/users/AdminUserAdministratorActions";
import AdminUserPasswordDialog from "@/lib/components/users/AdminUserPasswordDialog";
import type { AdminUser } from "@/lib/types";

export default function AdminUserList({
  users,
  search,
  onSearchChange,
  showInactiveUsers,
  onShowInactiveChange,
  createAccountAction,
  isLoading = false,
  isFetching = false,
  currentAdminId,
  onReplacePassword,
  onPasswordDialogOpen,
  isReplacingPassword = false,
  passwordReplacementError,
  onSetActive,
  onSetAdministrator,
  onAccessActionOpen,
  isUpdatingAccess = false,
  accessError,
}: {
  users: AdminUser[];
  search: string;
  onSearchChange: (value: string) => void;
  showInactiveUsers: boolean;
  onShowInactiveChange: (show: boolean) => void;
  createAccountAction?: ReactNode;
  currentAdminId: string;
  onReplacePassword: (userId: string, password: string) => Promise<void>;
  onSetActive: (userId: string, isActive: boolean) => Promise<void>;
  onSetAdministrator: (
    userId: string,
    isAdministrator: boolean,
  ) => Promise<void>;
  onPasswordDialogOpen?: () => void;
  onAccessActionOpen?: () => void;
  isLoading?: boolean;
  isFetching?: boolean;
  isReplacingPassword?: boolean;
  passwordReplacementError?: string;
  isUpdatingAccess?: boolean;
  accessError?: string;
}) {
  const visibleUsers = showInactiveUsers
    ? users
    : users.filter((user) => user.is_active);

  return (
    <section className="flex flex-col gap-4" aria-label="User accounts">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="w-full sm:max-w-md">
          <Search
            label="Search user accounts"
            placeholder="Search username, name, or email"
            isLoading={isFetching}
            value={search}
            onChange={onSearchChange}
          />
        </div>
        <div className="flex flex-wrap items-center justify-end gap-3">
          <div className="flex items-center gap-2">
            <span className="text-sm text-stone-600 dark:text-stone-300">
              Show inactive users
            </span>
            <Toggle
              label="Show inactive users"
              isSelected={showInactiveUsers}
              onChange={onShowInactiveChange}
            />
          </div>
          {createAccountAction && <div>{createAccountAction}</div>}
        </div>
      </div>

      {isLoading && users.length === 0 ? (
        <div className="min-h-32" role="status" aria-live="polite">
          <Loading text="Loading accounts..." />
        </div>
      ) : visibleUsers.length === 0 ? (
        <Empty>
          <p className="font-medium text-stone-700 dark:text-stone-200">
            {users.length > 0
              ? search
                ? "No active accounts match your search"
                : "No active accounts"
              : search
                ? "No matching accounts"
                : "No accounts yet"}
          </p>
          {users.length > 0 && !showInactiveUsers && (
            <p className="mt-1 text-sm">
              Turn on “Show inactive users” to include inactive accounts.
            </p>
          )}
          {users.length === 0 && search && (
            <p className="mt-1 text-sm">
              Try another username, name, or email address.
            </p>
          )}
        </Empty>
      ) : (
        <div className="w-full overflow-x-auto rounded-md border border-stone-300 dark:border-stone-700">
          <table className="w-full min-w-[56rem] table-fixed border-collapse text-left text-sm">
            <caption className="sr-only">Whombat user accounts</caption>
            <colgroup>
              <col className="w-[15%]" />
              <col className="w-[16%]" />
              <col className="w-[27%]" />
              <col className="w-[17%]" />
              <col className="w-[14%]" />
              <col className="w-[11%]" />
            </colgroup>
            <thead className="bg-stone-100 text-stone-600 dark:bg-stone-800 dark:text-stone-300">
              <tr>
                <ColumnHeading>Username</ColumnHeading>
                <ColumnHeading>Name</ColumnHeading>
                <ColumnHeading>Email</ColumnHeading>
                <ColumnHeading>Role</ColumnHeading>
                <ColumnHeading>Status</ColumnHeading>
                <ColumnHeading>Actions</ColumnHeading>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-200 dark:divide-stone-700">
              {visibleUsers.map((user) => (
                <tr
                  key={user.id}
                  className="bg-white hover:bg-stone-50 dark:bg-stone-900 dark:hover:bg-stone-800"
                >
                  <Cell className="font-medium text-stone-900 dark:text-stone-100">
                    {user.username}
                  </Cell>
                  <Cell>{user.name || "—"}</Cell>
                  <Cell>{user.email || "—"}</Cell>
                  <Cell className="whitespace-nowrap">
                    <AdminUserAdministratorActions
                      user={user}
                      currentAdminId={currentAdminId}
                      onSetAdministrator={onSetAdministrator}
                      onOpen={onAccessActionOpen}
                      isSubmitting={isUpdatingAccess}
                      errorMessage={accessError}
                    />
                  </Cell>
                  <Cell className="whitespace-nowrap">
                    <AdminUserActivationActions
                      user={user}
                      onSetActive={onSetActive}
                      onOpen={onAccessActionOpen}
                      isSubmitting={isUpdatingAccess}
                      errorMessage={accessError}
                    />
                  </Cell>
                  <Cell>
                    <AdminUserPasswordDialog
                      user={user}
                      onReplacePassword={onReplacePassword}
                      onOpen={onPasswordDialogOpen}
                      isSubmitting={isReplacingPassword}
                      errorMessage={passwordReplacementError}
                    />
                  </Cell>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

function ColumnHeading({ children }: { children: string }) {
  return (
    <th
      scope="col"
      className="border-b border-stone-300 px-4 py-3 font-semibold dark:border-stone-700"
    >
      {children}
    </th>
  );
}

function Cell({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <td
      className={`px-4 py-3 text-stone-600 dark:text-stone-300 ${className ?? ""}`}
    >
      {children}
    </td>
  );
}
