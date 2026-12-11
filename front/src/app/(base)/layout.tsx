"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { type ReactNode, useCallback, useContext, useEffect } from "react";
import toast from "react-hot-toast";
import { HotkeysProvider } from "react-hotkeys-hook";

import useActiveUser from "@/app/hooks/api/useActiveUser";
import Loading from "@/app/loading";
import { WhombatIcon } from "@/lib/components/icons";
import { Footer } from "@/lib/components/navigation/Footer";
import { NavBar } from "@/lib/components/navigation/NavBar";
import { SideMenu } from "@/lib/components/navigation/SideMenu";

import UserContext from "../contexts/user";

function WithLogIn({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const params = useSearchParams();
  const router = useRouter();

  const search = params.toString();
  const currentPath = search ? `${pathname}?${search}` : pathname;
  const loginUrl = `/login?back=${encodeURIComponent(currentPath)}`;

  const {
    data: user,
    isLoading,
    isError,
  } = useActiveUser({
    onLogout: () => {
      toast.success("You have been logged out");
      router.push(loginUrl);
    },
  });

  useEffect(() => {
    if (isError) router.replace(loginUrl);
  }, [isError, loginUrl, router]);

  if (isLoading) {
    return (
      <div className="flex justify-center items-center w-screen h-screen">
        <div className="flex flex-col items-center">
          <div>
            <WhombatIcon width={128} />
          </div>
          <div>
            <Loading />
          </div>
        </div>
      </div>
    );
  }

  if (isError) return null;

  if (user == null) {
    throw Error("User is null");
  }

  return <UserContext.Provider value={user}>{children}</UserContext.Provider>;
}

function Contents({ children }: { children: ReactNode }) {
  const router = useRouter();
  const user = useContext(UserContext);

  const handleLogout = useCallback(() => {
    router.push("/login");
  }, [router]);

  return (
    <div className="flex flex-col w-full max-w-full h-full min-h-screen md:flex-row">
      <SideMenu user={user} onLogout={handleLogout} />
      <div className="flex flex-col w-full min-w-0 max-w-full min-h-screen pb-14 md:pb-0">
        <main className="grow w-full max-w-full h-full overflow-x-clip">
          <NavBar user={user} onLogout={handleLogout} />
          {children}
        </main>
        <Footer />
      </div>
    </div>
  );
}

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <HotkeysProvider>
      <WithLogIn>
        <Contents>{children}</Contents>
      </WithLogIn>
    </HotkeysProvider>
  );
}
