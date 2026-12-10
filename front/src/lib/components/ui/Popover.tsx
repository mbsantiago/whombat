import { Popover as HeadlessPopover } from "@headlessui/react";
import type { ComponentProps, ReactElement, ReactNode } from "react";

type Anchor = Extract<
  NonNullable<ComponentProps<typeof HeadlessPopover.Panel>["anchor"]>,
  string
>;

export default function Popover({
  button,
  children,
  placement = "bottom",
  offset = 4,
  panelClassName = "w-72",
  inline = false,
}: {
  /** The trigger, or a function of whether the panel is open. */
  button: ReactNode | ((state: { open: boolean }) => ReactNode);
  children: ({ close }: { close: () => void }) => ReactElement<any>;
  placement?:
    | "top"
    | "bottom"
    | "left"
    | "right"
    | "top-start"
    | "top-end"
    | "bottom-start"
    | "bottom-end"
    | "left-start"
    | "left-end"
    | "right-start"
    | "right-end";
  offset?: number;
  /**
   * Show the panel in place, below the button, instead of in a floating layer.
   * Use it for a pop-up inside another pop-up: a floating panel takes the focus
   * out of the outer one, which then closes.
   */
  inline?: boolean;
  /** Classes for the panel, to change its width. */
  panelClassName?: string;
}) {
  return (
    <HeadlessPopover
      as="div"
      className={`inline-block text-left ${inline ? "relative" : ""}`}
    >
      {({ open }) => (
        <>
          <HeadlessPopover.Button as="div">
            {typeof button === "function" ? button({ open }) : button}
          </HeadlessPopover.Button>
          <HeadlessPopover.Panel
            anchor={
              inline
                ? undefined
                : { to: placement.replace("-", " ") as Anchor, gap: offset }
            }
            style={inline ? { marginTop: offset } : undefined}
            className={`z-10 ${inline ? "absolute top-full left-0" : ""} ${panelClassName} transition duration-200 ease-out data-closed:scale-95 data-closed:opacity-0`}
            focus
            unmount
            transition
          >
            {({ close }) => children({ close })}
          </HeadlessPopover.Panel>
        </>
      )}
    </HeadlessPopover>
  );
}
