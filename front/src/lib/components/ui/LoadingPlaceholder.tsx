import classNames from "classnames";

import Spinner from "@/lib/components/ui/Spinner";

/**
 * A loading state that reserves space, so the layout around it does not
 * jump when the real content replaces it.
 *
 * Pass a `className` with a minimum height (e.g. `min-h-24`) matching the
 * content that is being loaded.
 */
export default function LoadingPlaceholder({
  className,
}: {
  className?: string;
}) {
  return (
    <div
      className={classNames(
        "flex flex-row justify-center items-center w-full",
        className,
      )}
    >
      <Spinner className="w-8 h-8" />
    </div>
  );
}
