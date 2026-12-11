"use client";

import classNames from "classnames";
import { getImageProps } from "next/image";

import usePrefersReducedMotion from "@/lib/hooks/utils/usePrefersReducedMotion";

const VIEWBOX_WIDTH = 58.102482;
const VIEWBOX_HEIGHT = 38.73563;

/** Vertical position of the wave's resting line, in logo coordinates. */
const WAVE_CENTER = 25.4;
/** Horizontal length of the wave, in logo coordinates. */
const WAVE_LENGTH = 57.8;
/** Distance between two crests, in logo coordinates. */
const WAVE_PERIOD = 10.1;
const WAVE_START = 4.96;
const WAVE_SAMPLES = 120;
const KEYFRAMES = 32;
const LOOP_SECONDS = 1;

/**
 * Amplitude of the wave at horizontal position `x`.
 *
 * The envelope is a smooth curve that tapers to zero at both ends, so the
 * ends of the wave stay in place and no crest changes height abruptly as it
 * travels along.
 */
function envelope(x: number) {
  const taper = Math.sin((Math.PI * x) / WAVE_LENGTH) ** 0.6;
  const modulation = 1 + 0.22 * Math.cos((2 * Math.PI * (x - 38)) / 42);
  return 4.6 * taper * modulation;
}

function wavePath(phase: number) {
  const points: string[] = [];
  for (let i = 0; i <= WAVE_SAMPLES; i++) {
    const x = (i / WAVE_SAMPLES) * WAVE_LENGTH;
    const y =
      WAVE_CENTER +
      envelope(x) *
        Math.cos((2 * Math.PI * (x - WAVE_START)) / WAVE_PERIOD - phase);
    points.push(`${x.toFixed(2)},${y.toFixed(2)}`);
  }
  return `M${points.join(" L")}`;
}

// One full cycle of the wave; the last keyframe equals the first so the
// loop is seamless.
const WAVE_FRAMES = Array.from({ length: KEYFRAMES + 1 }, (_, i) =>
  wavePath((2 * Math.PI * i) / KEYFRAMES),
).join(";");

/**
 * The Whombat logo with its green wave moving in place.
 *
 * Use it for full page loading states. For small inline loading states use
 * `Spinner`. The size is set by the `className` width.
 *
 * The bat is black in the light theme and light in the dark theme. With
 * `theme="auto"` it follows the OS color scheme. The wave stays still when
 * the user prefers reduced motion.
 */
export default function WhombatLoader({
  className = "w-40",
  theme = "auto",
}: {
  className?: string;
  theme?: "auto" | "light" | "dark";
}) {
  const reduceMotion = usePrefersReducedMotion();
  const common = {
    alt: "",
    "aria-hidden": true,
    width: VIEWBOX_WIDTH * 4,
    height: VIEWBOX_HEIGHT * 4,
    loading: "eager" as const,
    style: { width: "100%", height: "auto" },
  };
  const { props: light } = getImageProps({
    ...common,
    src:
      theme === "dark" ? "/whombat_no_wave_dark.svg" : "/whombat_no_wave.svg",
  });
  const { props: dark } = getImageProps({
    ...common,
    src: "/whombat_no_wave_dark.svg",
  });
  return (
    <div role="status" className={classNames("relative", className)}>
      <picture>
        {theme === "auto" && (
          <source
            media="(prefers-color-scheme: dark)"
            srcSet={dark.srcSet ?? dark.src}
          />
        )}
        {/* eslint-disable-next-line next/no-img-element */}
        <img {...light} />
      </picture>
      <svg
        aria-hidden="true"
        className="absolute inset-0 w-full h-full"
        viewBox={`0 0 ${VIEWBOX_WIDTH} ${VIEWBOX_HEIGHT}`}
        xmlns="http://www.w3.org/2000/svg"
      >
        <path
          d={wavePath(0)}
          fill="none"
          stroke="#10b981"
          strokeWidth={1.3}
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          {!reduceMotion && (
            <animate
              attributeName="d"
              dur={`${LOOP_SECONDS}s`}
              repeatCount="indefinite"
              calcMode="linear"
              values={WAVE_FRAMES}
            />
          )}
        </path>
      </svg>
      <span className="sr-only">Loading...</span>
    </div>
  );
}
