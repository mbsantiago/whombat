import classNames from "classnames";

import type { S3AuthMethod } from "./s3StorageForm";
export type { S3AuthMethod } from "./s3StorageForm";

const AUTH_METHODS: {
  value: S3AuthMethod;
  name: string;
  description: string;
}[] = [
  {
    value: "accessKeys",
    name: "Access keys",
    description: "Enter an access key ID and secret access key.",
  },
  {
    value: "profile",
    name: "AWS profile",
    description: "Use a named profile configured on the server.",
  },
  {
    value: "ambient",
    name: "Ambient credentials",
    description: "Use the server's default AWS credential chain.",
  },
];

/** Card selector for the supported S3 authentication methods. */
export default function S3AuthMethodSelector({
  value,
  onChange,
}: {
  value: S3AuthMethod;
  onChange: (value: S3AuthMethod) => void;
}) {
  return (
    <fieldset>
      <legend className="mb-2 text-sm font-medium text-stone-700 dark:text-stone-200">
        Authentication
      </legend>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        {AUTH_METHODS.map(({ value: option, name, description }) => {
          const selected = value === option;
          const id = `s3-auth-method-${option}`;

          return (
            <label
              key={option}
              htmlFor={id}
              className={classNames(
                "flex min-h-24 cursor-pointer flex-col gap-2 rounded-md border-2 p-4 transition-colors",
                "focus-within:outline-none focus-within:ring-2 focus-within:ring-emerald-600 focus-within:ring-offset-2",
                selected
                  ? "border-emerald-700 bg-emerald-50 dark:border-emerald-400 dark:bg-emerald-950/40"
                  : "border-stone-300 bg-white hover:border-stone-500 dark:border-stone-600 dark:bg-stone-800 dark:hover:border-stone-400",
              )}
            >
              <input
                id={id}
                type="radio"
                name="s3-auth-method"
                value={option}
                checked={selected}
                onChange={() => onChange(option)}
                className="sr-only"
              />
              <span className="font-semibold text-stone-900 dark:text-stone-100">
                {name}
              </span>
              <span className="text-sm leading-5 text-stone-600 dark:text-stone-300">
                {description}
              </span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}
