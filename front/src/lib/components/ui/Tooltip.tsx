import {
  cloneElement,
  isValidElement,
  useEffect,
  useId,
  useRef,
  useState,
} from "react";
import type { ReactNode } from "react";
import { Overlay, useOverlayPosition } from "react-aria";
import type { Placement } from "react-aria";

import { FLOATING_SURFACE } from "@/lib/components/ui/surfaces";

export default function Tooltip({
  children,
  tooltip,
  placement = "right",
  offset = 8,
  disabled = false,
}: {
  children: ReactNode;
  tooltip: ReactNode;
  /** Kept for callers; React Aria flips when the preferred placement cannot fit. */
  autoPlacement?: boolean;
  placement?:
    | "top"
    | "right"
    | "bottom"
    | "left"
    | "top-start"
    | "top-end"
    | "right-start"
    | "right-end"
    | "bottom-start"
    | "bottom-end"
    | "left-start"
    | "left-end";
  offset?: number;
  /** Hide the tooltip, e.g. while a menu of the same button is open. */
  disabled?: boolean;
}) {
  const triggerRef = useRef<HTMLSpanElement>(null);
  const overlayRef = useRef<HTMLDivElement>(null);
  const id = useId();
  const [hovered, setHovered] = useState(false);
  const [focused, setFocused] = useState(false);
  const [dismissed, setDismissed] = useState(false);
  const isOpen = !disabled && !dismissed && (hovered || focused);

  // Native listeners follow the DOM, not the React tree: a dialog opened from
  // the trigger is rendered in a portal, and its events must not count here.
  useEffect(() => {
    const trigger = triggerRef.current;
    if (trigger == null) return;
    let tabbed = false;
    const onDocumentKeyDown = (event: KeyboardEvent) => {
      tabbed = event.key === "Tab";
      if (event.key === "Escape") setDismissed(true);
    };
    const onDocumentPointerDown = () => {
      tabbed = false;
    };
    const onEnter = () => {
      setDismissed(false);
      setHovered(true);
    };
    const onLeave = () => setHovered(false);
    // A click, or Escape, hides the tooltip instead of leaving it over what the
    // click opened, or bringing it back when a dialog returns the focus.
    const onPointerDown = () => setDismissed(true);
    // Only arriving by the Tab key shows it: not a click, not a returned focus.
    const onFocusIn = () => {
      if (!tabbed) return;
      setDismissed(false);
      setFocused(true);
    };
    const onFocusOut = () => setFocused(false);
    document.addEventListener("keydown", onDocumentKeyDown, true);
    document.addEventListener("pointerdown", onDocumentPointerDown, true);
    trigger.addEventListener("mouseenter", onEnter);
    trigger.addEventListener("mouseleave", onLeave);
    trigger.addEventListener("pointerdown", onPointerDown);
    trigger.addEventListener("focusin", onFocusIn);
    trigger.addEventListener("focusout", onFocusOut);
    return () => {
      document.removeEventListener("keydown", onDocumentKeyDown, true);
      document.removeEventListener("pointerdown", onDocumentPointerDown, true);
      trigger.removeEventListener("mouseenter", onEnter);
      trigger.removeEventListener("mouseleave", onLeave);
      trigger.removeEventListener("pointerdown", onPointerDown);
      trigger.removeEventListener("focusin", onFocusIn);
      trigger.removeEventListener("focusout", onFocusOut);
    };
  }, []);
  const { overlayProps } = useOverlayPosition({
    targetRef: triggerRef,
    overlayRef,
    placement: placement.replace("-", " ") as Placement,
    offset,
    isOpen,
  });
  const trigger = isValidElement<{ "aria-describedby"?: string }>(children)
    ? cloneElement(children, {
        "aria-describedby":
          [children.props["aria-describedby"], isOpen ? id : null]
            .filter(Boolean)
            .join(" ") || undefined,
      })
    : children;

  return (
    <>
      <span ref={triggerRef} className="max-w-fit">
        {trigger}
      </span>
      {isOpen && (
        <Overlay>
          <div
            {...overlayProps}
            ref={overlayRef}
            id={id}
            role="tooltip"
            className={`z-50 p-2 text-sm pointer-events-none max-w-xs ${FLOATING_SURFACE}`}
          >
            {tooltip}
          </div>
        </Overlay>
      )}
    </>
  );
}
