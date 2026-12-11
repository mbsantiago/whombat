import classnames from "classnames";
import { usePathname } from "next/navigation";
import type { ComponentProps } from "react";

import useActiveUser from "@/app/hooks/api/useActiveUser";
import {
  AnnotationProjectIcon,
  DatasetsIcon,
  EvaluationIcon,
  ExplorationIcon,
  HomeIcon,
  LogOutIcon,
  UsersIcon,
  WhombatIcon,
} from "@/lib/components/icons";
import Button from "@/lib/components/ui/Button";
import Link from "@/lib/components/ui/Link";
import Tooltip from "@/lib/components/ui/Tooltip";
import type { User } from "@/lib/types";

function MenuDivider() {
  return (
    <li
      role="separator"
      aria-hidden="true"
      className="mx-1 h-6 w-px bg-stone-400 md:h-px md:w-auto dark:bg-stone-600"
    />
  );
}

function SideMenuLink({
  children,
  tooltip,
  isActive,
  href,
  ...props
}: ComponentProps<typeof Link> & {
  tooltip?: string;
  isActive?: boolean;
  href?: string;
}) {
  return (
    <Tooltip
      tooltip={
        <p className="whitespace-nowrap text-stone-700 dark:text-stone-300">
          {tooltip}
        </p>
      }
    >
      <Link
        href={href ?? ""}
        mode="text"
        variant={isActive ? "primary" : "secondary"}
        aria-label={tooltip}
        className={classnames(
          isActive
            ? "bg-stone-200 dark:bg-stone-900"
            : "hover:bg-stone-200 hover:text-stone-700 dark:hover:bg-stone-900 dark:hover:text-stone-300",
        )}
        {...props}
      >
        {children}
      </Link>
    </Tooltip>
  );
}

function SideMenuButton({
  children,
  tooltip,
  isActive,
  ...props
}: ComponentProps<typeof Button> & {
  tooltip?: string;
  isActive?: boolean;
}) {
  return (
    <Tooltip
      tooltip={
        <p className="whitespace-nowrap text-stone-700 dark:text-stone-300">
          {tooltip}
        </p>
      }
    >
      <Button
        mode="text"
        variant={isActive ? "primary" : "secondary"}
        className={classnames(
          isActive
            ? "bg-stone-200 dark:bg-stone-900"
            : "hover:bg-stone-200 hover:text-stone-700 dark:hover:bg-stone-900 dark:hover:text-stone-300",
        )}
        {...props}
      >
        {children}
      </Button>
    </Tooltip>
  );
}

function MainNavigation({ pathname }: { pathname?: string }) {
  return (
    <ul className="flex flex-row items-center gap-1 px-2 text-stone-400 md:flex-col md:items-stretch md:gap-0 md:space-y-3 md:px-0 md:py-4">
      <li className="md:px-3">
        <SideMenuLink
          isActive={pathname?.startsWith("/datasets")}
          tooltip={"Datasets"}
          href="/datasets"
        >
          <DatasetsIcon className="w-6 h-6" />
        </SideMenuLink>
      </li>
      <li className="md:px-3">
        <SideMenuLink
          isActive={pathname?.startsWith("/annotation_projects")}
          tooltip={"Annotation Projects"}
          href="/annotation_projects"
        >
          <AnnotationProjectIcon className="w-6 h-6" />
        </SideMenuLink>
      </li>
      <li className="md:px-3">
        <SideMenuLink
          isActive={pathname?.startsWith("/evaluation")}
          tooltip={"Evaluation"}
          href="/evaluation"
        >
          <EvaluationIcon className="w-6 h-6" />
        </SideMenuLink>
      </li>
      <li className="md:px-3">
        <SideMenuLink
          isActive={pathname?.startsWith("/exploration")}
          tooltip={"Exploration"}
          href="/exploration"
        >
          <ExplorationIcon className="w-6 h-6" />
        </SideMenuLink>
      </li>
    </ul>
  );
}

function SecondaryNavigation({
  user,
  pathname,
  onLogout,
  isAdmin,
}: {
  user: User;
  pathname?: string;
  onLogout?: () => void;
  isAdmin: boolean;
}) {
  const {
    logout: { mutate: logout },
  } = useActiveUser({ user, onLogout });

  return (
    <ul className="flex flex-row items-center gap-1 px-2 text-stone-400 md:flex-col md:items-stretch md:gap-0 md:space-y-3 md:px-0 md:py-4">
      <MenuDivider />
      <li className="md:px-3">
        <SideMenuLink isActive={pathname === "/"} tooltip={"Home"} href="/">
          <HomeIcon className="w-6 h-6" />
        </SideMenuLink>
      </li>
      {isAdmin && (
        <li className="md:px-3">
          <SideMenuLink
            isActive={pathname?.startsWith("/admin")}
            tooltip="Admin"
            href="/admin"
          >
            <UsersIcon className="w-6 h-6" />
          </SideMenuLink>
        </li>
      )}
      <MenuDivider />
      <li className="md:px-3">
        <SideMenuButton tooltip={"Log Out"}>
          <LogOutIcon onClick={() => logout()} className="w-6 h-6" />
        </SideMenuButton>
      </li>
    </ul>
  );
}

export function SideMenu({
  onLogout,
  user,
}: {
  onLogout?: () => void;
  user: User;
}) {
  const pathname = usePathname();
  return (
    <aside
      id="side-menu"
      className="fixed inset-x-0 bottom-0 z-40 flex h-14 w-full shrink-0 flex-col shadow-[0_-1px_4px_rgba(0,0,0,0.15)] md:sticky md:inset-x-auto md:bottom-auto md:left-0 md:top-0 md:h-screen md:w-16 md:shadow-md"
      aria-label="Sidebar"
    >
      <div className="flex grow flex-row items-center justify-between overflow-x-auto overflow-y-hidden bg-stone-50 dark:bg-stone-800 md:flex-col md:items-stretch md:overflow-y-auto md:overflow-x-hidden">
        <div className="flex flex-row items-center md:flex-col">
          <div className="hidden px-2 py-4 md:block">
            <WhombatIcon width={46} />
          </div>
          <MainNavigation pathname={pathname} />
        </div>
        <SecondaryNavigation
          pathname={pathname}
          user={user}
          onLogout={onLogout}
          isAdmin={user.is_superuser === true}
        />
      </div>
    </aside>
  );
}
