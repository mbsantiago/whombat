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
        <div className="flex flex-wrap items-center justify-between gap-3 sm:justify-end">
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
        <div className="w-full md:overflow-x-auto md:rounded-md md:border md:border-stone-300 md:dark:border-stone-700">
          <table
            role="table"
            className="block w-full border-collapse text-left text-sm md:table md:min-w-[56rem] md:table-fixed"
          >
            <caption className="sr-only">Whombat user accounts</caption>
            <colgroup className="hidden md:table-column-group">
              <col className="w-[15%]" />
              <col className="w-[16%]" />
              <col className="w-[27%]" />
              <col className="w-[17%]" />
              <col className="w-[14%]" />
              <col className="w-[11%]" />
            </colgroup>
            <thead
              role="rowgroup"
              className="sr-only md:not-sr-only md:table-header-group bg-stone-100 text-stone-600 dark:bg-stone-800 dark:text-stone-300"
            >
              <tr role="row" className="md:table-row">
                <ColumnHeading>Username</ColumnHeading>
                <ColumnHeading>Name</ColumnHeading>
                <ColumnHeading>Email</ColumnHeading>
                <ColumnHeading>Role</ColumnHeading>
                <ColumnHeading>Status</ColumnHeading>
                <ColumnHeading>Actions</ColumnHeading>
              </tr>
            </thead>
            <tbody
              role="rowgroup"
              className="block space-y-3 md:table-row-group md:space-y-0 md:divide-y md:divide-stone-200 md:dark:divide-stone-700"
            >
              {visibleUsers.map((user) => (
                <tr
                  role="row"
                  key={user.id}
                  className="block rounded-md border border-stone-300 bg-white p-2 hover:bg-stone-50 md:table-row md:rounded-none md:border-0 md:p-0 dark:border-stone-700 dark:bg-stone-900 dark:hover:bg-stone-800"
                >
                  <Cell
                    label="Username"
                    className="font-medium text-stone-900 dark:text-stone-100"
                  >
                    {user.username}
                  </Cell>
                  <Cell label="Name">{user.name || "—"}</Cell>
                  <Cell label="Email">{user.email || "—"}</Cell>
                  <Cell label="Role" className="whitespace-nowrap">
                    <AdminUserAdministratorActions
                      user={user}
                      currentAdminId={currentAdminId}
                      onSetAdministrator={onSetAdministrator}
                      onOpen={onAccessActionOpen}
                      isSubmitting={isUpdatingAccess}
                      errorMessage={accessError}
                    />
                  </Cell>
                  <Cell label="Status" className="whitespace-nowrap">
                    <AdminUserActivationActions
                      user={user}
                      onSetActive={onSetActive}
                      onOpen={onAccessActionOpen}
                      isSubmitting={isUpdatingAccess}
                      errorMessage={accessError}
                    />
                  </Cell>
                  <Cell label="Actions">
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
      role="columnheader"
      scope="col"
      className="border-b border-stone-300 px-4 py-3 font-semibold dark:border-stone-700"
    >
      {children}
    </th>
  );
}

/**
 * On narrow screens each row is a card and the cell becomes a labelled line.
 * From `md` up it is a regular table cell, so the label is hidden.
 */
function Cell({
  children,
  className,
  label,
}: {
  children: ReactNode;
  className?: string;
  label: string;
}) {
  return (
    <td
      role="cell"
      className={`flex items-center justify-between gap-4 px-2 py-2 text-stone-600 md:table-cell md:px-4 md:py-3 dark:text-stone-300 ${className ?? ""}`}
    >
      <span
        aria-hidden="true"
        className="shrink-0 text-xs font-semibold uppercase tracking-wide text-stone-500 md:hidden dark:text-stone-400"
      >
        {label}
      </span>
      <span className="min-w-0 break-words text-right md:text-left">
        {children}
      </span>
    </td>
  );
}
