import type { ReactNode } from "react";

import Search from "@/lib/components/inputs/Search";
import Empty from "@/lib/components/ui/Empty";
import Loading from "@/lib/components/ui/Loading";
import AdminUserPasswordDialog from "@/lib/components/users/AdminUserPasswordDialog";
import type { AdminUser } from "@/lib/types";

export default function AdminUserList({
  users,
  search,
  onSearchChange,
  isLoading = false,
  isFetching = false,
  onReplacePassword,
  onPasswordDialogOpen,
  isReplacingPassword = false,
  passwordReplacementError,
}: {
  users: AdminUser[];
  search: string;
  onSearchChange: (value: string) => void;
  onReplacePassword: (userId: string, password: string) => Promise<void>;
  onPasswordDialogOpen?: () => void;
  isLoading?: boolean;
  isFetching?: boolean;
  isReplacingPassword?: boolean;
  passwordReplacementError?: string;
}) {
  return (
    <section className="flex flex-col gap-4" aria-label="User accounts">
      <Search
        label="Search user accounts"
        placeholder="Search username, name, or email"
        isLoading={isFetching}
        value={search}
        onChange={onSearchChange}
      />

      {isLoading && users.length === 0 ? (
        <div className="min-h-32" role="status" aria-live="polite">
          <Loading text="Loading accounts..." />
        </div>
      ) : users.length === 0 ? (
        <Empty>
          <p className="font-medium text-stone-700 dark:text-stone-200">
            {search ? "No matching accounts" : "No accounts yet"}
          </p>
          {search && (
            <p className="mt-1 text-sm">
              Try another username, name, or email address.
            </p>
          )}
        </Empty>
      ) : (
        <div className="w-full overflow-x-auto rounded-md border border-stone-300 dark:border-stone-700">
          <table className="w-full min-w-[42rem] border-collapse text-left text-sm">
            <caption className="sr-only">Whombat user accounts</caption>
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
              {users.map((user) => (
                <tr
                  key={user.id}
                  className="bg-white hover:bg-stone-50 dark:bg-stone-900 dark:hover:bg-stone-800"
                >
                  <Cell className="font-medium text-stone-900 dark:text-stone-100">
                    {user.username}
                  </Cell>
                  <Cell>{user.name || "—"}</Cell>
                  <Cell>{user.email || "—"}</Cell>
                  <Cell>
                    <StatusLabel isPositive={user.is_superuser}>
                      {user.is_superuser ? "Administrator" : "User"}
                    </StatusLabel>
                  </Cell>
                  <Cell>
                    <StatusLabel isPositive={user.is_active}>
                      {user.is_active ? "Active" : "Inactive"}
                    </StatusLabel>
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

function StatusLabel({
  children,
  isPositive,
}: {
  children: string;
  isPositive: boolean;
}) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${
        isPositive
          ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200"
          : "bg-stone-100 text-stone-600 dark:bg-stone-800 dark:text-stone-300"
      }`}
    >
      {children}
    </span>
  );
}
