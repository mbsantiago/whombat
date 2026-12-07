import { zodResolver } from "@hookform/resolvers/zod";
import { type FormEvent, useRef, useState } from "react";
import { useForm } from "react-hook-form";

import { Group, Input } from "@/lib/components/inputs";
import Button from "@/lib/components/ui/Button";
import { DialogOverlay } from "@/lib/components/ui/Dialog";
import { AdminUserPasswordFormSchema } from "@/lib/schemas";
import type { AdminUser, AdminUserPasswordForm } from "@/lib/types";

function isCurrentOpening(openingId: { current: number }, expectedId: number) {
  return openingId.current === expectedId;
}

export default function AdminUserPasswordDialog({
  user,
  onReplacePassword,
  onOpen,
  isSubmitting = false,
  errorMessage,
  open = false,
}: {
  user: Pick<AdminUser, "id" | "username">;
  onReplacePassword: (userId: string, password: string) => Promise<void>;
  onOpen?: () => void;
  isSubmitting?: boolean;
  errorMessage?: string;
  open?: boolean;
}) {
  const [isOpen, setIsOpen] = useState(open);
  const [didReplacePassword, setDidReplacePassword] = useState(false);
  const openingId = useRef(0);
  const {
    register,
    handleSubmit,
    reset,
    resetField,
    formState: { errors, isSubmitting: isFormSubmitting },
  } = useForm<AdminUserPasswordForm>({
    resolver: zodResolver(AdminUserPasswordFormSchema),
    mode: "onSubmit",
  });

  function showDialog() {
    openingId.current += 1;
    reset();
    setDidReplacePassword(false);
    onOpen?.();
    setIsOpen(true);
  }

  function closeDialog() {
    openingId.current += 1;
    setIsOpen(false);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    const currentOpening = openingId.current;

    await handleSubmit(async ({ password }) => {
      try {
        await onReplacePassword(user.id, password);
        if (!isCurrentOpening(openingId, currentOpening)) return;

        reset();
        setDidReplacePassword(true);
      } catch {
        if (!isCurrentOpening(openingId, currentOpening)) return;

        resetField("password");
        resetField("password_confirm");
      }
    })(event);
  }

  return (
    <>
      <Button
        type="button"
        variant="secondary"
        mode="text"
        onClick={showDialog}
      >
        Set password
      </Button>
      <DialogOverlay
        title={`Set password for ${user.username}`}
        isOpen={isOpen}
        onClose={closeDialog}
      >
        {({ close }) =>
          didReplacePassword ? (
            <div className="flex flex-col gap-4">
              <p role="status">
                Password replaced. Share it privately and ask the user to change
                it.
              </p>
              <div className="flex justify-end">
                <Button type="button" onClick={close}>
                  Done
                </Button>
              </div>
            </div>
          ) : (
            <form
              className="flex flex-col gap-1 w-full max-w-lg"
              onSubmit={submit}
            >
              <p className="mb-3 text-sm text-stone-600 dark:text-stone-300">
                This takes effect immediately. Share the replacement privately
                and ask the user to change it.
              </p>
              <Group
                label="New password"
                name="password"
                help="Use at least 8 characters, including a number and a letter."
                error={errors.password?.message}
              >
                <Input
                  id="password"
                  type="password"
                  {...register("password")}
                />
              </Group>
              <Group
                label="Confirm new password"
                name="password_confirm"
                error={errors.password_confirm?.message}
              >
                <Input
                  id="password_confirm"
                  type="password"
                  {...register("password_confirm")}
                />
              </Group>
              {errorMessage && (
                <p
                  className="mb-3 text-sm text-rose-700 dark:text-rose-300"
                  role="alert"
                >
                  {errorMessage}
                </p>
              )}
              <div className="flex justify-end">
                <Button
                  type="submit"
                  variant="danger"
                  disabled={isSubmitting || isFormSubmitting}
                >
                  Replace password
                </Button>
              </div>
            </form>
          )
        }
      </DialogOverlay>
    </>
  );
}
