import classNames from "classnames";
import type { InputHTMLAttributes, ReactNode } from "react";

import {
  BACKGROUND_STYLE,
  BORDER_STYLE,
  COMMON_STYLE,
  DISABLED_STYLE,
  FOCUS_STYLE,
  TEXT_STYLE,
} from "./styles";

export default function Submit({
  children,
  className,
  type = "submit",
  ...props
}: {
  children: ReactNode;
  /** Use `button` for a trigger inside a form that must not submit it. */
  type?: "submit" | "button";
} & Omit<InputHTMLAttributes<HTMLButtonElement>, "type">) {
  return (
    <>
      <button
        type={type}
        className={classNames(
          COMMON_STYLE,
          BORDER_STYLE,
          BACKGROUND_STYLE,
          TEXT_STYLE,
          FOCUS_STYLE,
          DISABLED_STYLE,
          className,
          "relative",
        )}
        {...props}
      >
        {children}
      </button>
    </>
  );
}
