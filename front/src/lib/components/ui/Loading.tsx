import classNames from "classnames";

import Spinner from "@/lib/components/ui/Spinner";

/**
 * A compact inline loading state, centered in the space it is given.
 *
 * The spinner has a fixed size. Use `PageLoading` for whole pages.
 */
export default function Loading({
  text = "",
  className = "w-8 h-8",
}: {
  text?: string;
  /** Size of the spinner. */
  className?: string;
} = {}) {
  return (
    <div
      className={classNames(
        "flex flex-row gap-2 justify-center items-center w-full",
      )}
    >
      <Spinner className={className} /> {text}
    </div>
  );
}
