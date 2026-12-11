import WhombatLoader from "@/lib/components/ui/WhombatLoader";

/**
 * A loading state for a whole page.
 *
 * It takes the space that is left in its container and centers the animated
 * logo in it. The container must be a flex column (or otherwise give this
 * element room to grow).
 */
export default function PageLoading() {
  return (
    <div className="flex flex-col flex-1 justify-center items-center w-full min-h-[50vh]">
      <WhombatLoader />
    </div>
  );
}
