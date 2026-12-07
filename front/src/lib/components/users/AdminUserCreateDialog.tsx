import { zodResolver } from "@hookform/resolvers/zod";
import { type FormEvent, useRef, useState } from "react";
import { useForm } from "react-hook-form";

import { Group, Input } from "@/lib/components/inputs";
import Button from "@/lib/components/ui/Button";
import { DialogOverlay } from "@/lib/components/ui/Dialog";
import { AdminUserCreateSchema } from "@/lib/schemas";
import type { AdminUserCreate } from "@/lib/types";

function isCurrentOpening(openingId: { current: number }, expectedId: number) {
  return openingId.current === expectedId;
}

export default function AdminUserCreateDialog({
  onCreate,
  onOpen,
  isSubmitting = false,
  errorMessage,
  open = false,
}: {
  onCreate: (user: AdminUserCreate) => Promise<void>;
  onOpen?: () => void;
  isSubmitting?: boolean;
  errorMessage?: string;
  open?: boolean;
}) {
  const [isOpen, setIsOpen] = useState(open);
  const openingId = useRef(0);
  const {
    register,
    handleSubmit,
    reset,
    resetField,
    formState: { errors, isSubmitting: isFormSubmitting },
  } = useForm<AdminUserCreate>({
    resolver: zodResolver(AdminUserCreateSchema),
    mode: "onSubmit",
  });

  function showDialog() {
    openingId.current += 1;
    reset();
    onOpen?.();
    setIsOpen(true);
  }

  function closeDialog() {
    openingId.current += 1;
    setIsOpen(false);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    const currentOpening = openingId.current;

    await handleSubmit(async (user) => {
      try {
        await onCreate(user);
        if (!isCurrentOpening(openingId, currentOpening)) return;

        reset();
        setIsOpen(false);
      } catch {
        if (!isCurrentOpening(openingId, currentOpening)) return;

        resetField("password");
        resetField("password_confirm");
      }
    })(event);
  }

  return (
    <>
      <Button type="button" onClick={showDialog}>
        Create account
      </Button>
      <DialogOverlay
        title="Create account"
        isOpen={isOpen}
        onClose={closeDialog}
      >
        {() => (
          <form
            className="flex flex-col gap-1 w-full max-w-lg"
            onSubmit={submit}
          >
            <Group
              label="Username"
              name="username"
              error={errors.username?.message}
            >
              <Input id="username" {...register("username")} />
            </Group>
            <Group label="Name" name="name" error={errors.name?.message}>
              <Input id="name" {...register("name")} />
            </Group>
            <Group label="Email" name="email" error={errors.email?.message}>
              <Input id="email" type="email" {...register("email")} />
            </Group>
            <Group
              label="Password"
              name="password"
              help="Use at least 8 characters, including a number and a letter."
              error={errors.password?.message}
            >
              <Input id="password" type="password" {...register("password")} />
            </Group>
            <Group
              label="Confirm password"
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
              <Button type="submit" disabled={isSubmitting || isFormSubmitting}>
                Create account
              </Button>
            </div>
          </form>
        )}
      </DialogOverlay>
    </>
  );
}
