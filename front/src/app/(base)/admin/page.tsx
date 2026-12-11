"use client";

import { useContext, useState } from "react";

import UserContext from "@/app/contexts/user";
import useAdminUsers, {
  useCreateAdminUser,
  useReplaceAdminUserPassword,
  useSetAdminUserAdministrator,
  useSetAdminUserStatus,
} from "@/app/hooks/api/useAdminUsers";
import AccessDenied from "@/lib/components/ui/AccessDenied";
import Button from "@/lib/components/ui/Button";
import Hero from "@/lib/components/ui/Hero";
import AdminUserCreateDialog from "@/lib/components/users/AdminUserCreateDialog";
import AdminUserList from "@/lib/components/users/AdminUserList";

export default function Page() {
  const user = useContext(UserContext);
  const [search, setSearch] = useState("");
  const [showInactiveUsers, setShowInactiveUsers] = useState(false);
  const isAdmin = user.is_superuser === true;
  const usersQuery = useAdminUsers(search, isAdmin);
  const createUser = useCreateAdminUser();
  const replacePassword = useReplaceAdminUserPassword();
  const setUserStatus = useSetAdminUserStatus();
  const setUserAdministrator = useSetAdminUserAdministrator();

  if (!isAdmin) {
    return (
      <AccessDenied message="You need administrator access to view user accounts." />
    );
  }

  return (
    <>
      <Hero text="User accounts" />
      <section className="flex flex-col p-4 space-y-2 w-full md:p-8">
        <p className="text-stone-600 dark:text-stone-300">
          Manage who can access this Whombat instance.
        </p>

        {usersQuery.isError ? (
          <div
            className="flex flex-col items-start gap-3 rounded-md border border-rose-300 bg-rose-50 p-4 text-rose-900 dark:border-rose-900 dark:bg-rose-950 dark:text-rose-100"
            role="alert"
          >
            <p>We couldn’t load user accounts.</p>
            <Button mode="outline" onClick={() => usersQuery.refetch()}>
              Try again
            </Button>
          </div>
        ) : (
          <AdminUserList
            users={usersQuery.data ?? []}
            search={search}
            onSearchChange={setSearch}
            showInactiveUsers={showInactiveUsers}
            onShowInactiveChange={setShowInactiveUsers}
            createAccountAction={
              <AdminUserCreateDialog
                onCreate={createUser.submit}
                onOpen={createUser.reset}
                isSubmitting={createUser.isPending}
                errorMessage={createUser.errorMessage}
              />
            }
            isLoading={usersQuery.isLoading}
            isFetching={usersQuery.isFetching}
            currentAdminId={user.id}
            onReplacePassword={replacePassword.submit}
            onPasswordDialogOpen={replacePassword.reset}
            isReplacingPassword={replacePassword.isPending}
            passwordReplacementError={replacePassword.errorMessage}
            onSetActive={setUserStatus.submit}
            onSetAdministrator={setUserAdministrator.submit}
            onAccessActionOpen={() => {
              setUserStatus.reset();
              setUserAdministrator.reset();
            }}
            isUpdatingAccess={
              setUserStatus.isPending || setUserAdministrator.isPending
            }
            accessError={
              setUserStatus.errorMessage ?? setUserAdministrator.errorMessage
            }
          />
        )}
      </section>
    </>
  );
}
