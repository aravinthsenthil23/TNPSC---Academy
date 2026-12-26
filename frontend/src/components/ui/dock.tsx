import { useCallback, useEffect, useId, useRef, useState, type ReactNode } from "react";
import { NavLink } from "react-router-dom";

import { LiquidGlass } from "@/components/ui/liquid-glass";
import { cn } from "@/lib/utils";

export type DockPosition = "bottom" | "top" | "left" | "right";

export interface DockItemConfig {
  id: string;
  label: string;
  to?: string;
  end?: boolean;
  icon: ReactNode;
  /** Use the dock as an action bar when the host page manages its own state. */
  onSelect?: () => void;
  /** Optional Tailwind gradient classes for macOS-style app tile background. */
  tileGradientClass?: string;
  /** Optional badge text appended in tooltip (e.g. Upcoming). */
  badge?: string;
  /** Renders slightly muted when a feature is not yet available. */
  disabled?: boolean;
  /** Draw a subtle separator before this item. */
  separatorBefore?: boolean;
}

export interface DockProps {
  items: DockItemConfig[];
  position: DockPosition;
  ariaLabel: string;
  activeItemId?: string;
  className?: string;
}

const MAX_MAGNIFICATION = 1.48;
const MAGNIFY_NEIGHBOR_RADIUS = 2.1;

function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
      return;
    }
    const query = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReduced(query.matches);

    const onChange = (event: MediaQueryListEvent) => setReduced(event.matches);
    if (typeof query.addEventListener === "function") {
      query.addEventListener("change", onChange);
      return () => query.removeEventListener("change", onChange);
    }
    query.addListener(onChange);
    return () => query.removeListener(onChange);
  }, []);

  return reduced;
}

function computeScale(hoveredIndex: number | null, itemIndex: number, reducedMotion: boolean): number {
  if (reducedMotion || hoveredIndex === null) return 1;
  const distance = Math.abs(hoveredIndex - itemIndex);
  if (distance >= MAGNIFY_NEIGHBOR_RADIUS) return 1;
  const normalized = distance / MAGNIFY_NEIGHBOR_RADIUS;
  const curve = Math.cos((normalized * Math.PI) / 2);
  return 1 + (MAX_MAGNIFICATION - 1) * curve * curve;
}

function computeTranslate(
  scale: number,
  position: DockPosition
): string {
  const liftPx = Math.round((scale - 1) * 18);
  if (liftPx === 0) return "translate3d(0, 0, 0)";
  switch (position) {
    case "bottom":
      return `translate3d(0, -${liftPx}px, 0)`;
    case "top":
      return `translate3d(0, ${liftPx}px, 0)`;
    case "left":
      return `translate3d(${liftPx}px, 0, 0)`;
    case "right":
      return `translate3d(-${liftPx}px, 0, 0)`;
  }
}

const TRANSFORM_ORIGIN_MAP: Record<DockPosition, string> = {
  bottom: "bottom center",
  top: "top center",
  left: "left center",
  right: "right center",
};

const TOOLTIP_POSITION_CLASS: Record<DockPosition, string> = {
  bottom: "bottom-full left-1/2 mb-5 -translate-x-1/2",
  top: "top-full left-1/2 mt-5 -translate-x-1/2",
  left: "left-full top-1/2 ml-5 -translate-y-1/2",
  right: "right-full top-1/2 mr-5 -translate-y-1/2",
};

const TOOLTIP_ARROW_CLASS: Record<DockPosition, string> = {
  bottom: "top-full left-1/2 -mt-1 -translate-x-1/2 rotate-45",
  top: "bottom-full left-1/2 -mb-1 -translate-x-1/2 rotate-45",
  left: "right-full top-1/2 -mr-1 -translate-y-1/2 rotate-45",
  right: "left-full top-1/2 -ml-1 -translate-y-1/2 rotate-45",
};

const INDICATOR_DOT_CLASS: Record<DockPosition, string> = {
  bottom: "-bottom-1.5 left-1/2 -translate-x-1/2",
  top: "-top-1.5 left-1/2 -translate-x-1/2",
  left: "-left-1.5 top-1/2 -translate-y-1/2",
  right: "-right-1.5 top-1/2 -translate-y-1/2",
};

/**
 * Enterprise macOS / PrimeNG-inspired floating glassmorphic navigation dock.
 * Supports bottom, top, left, and right anchoring with proximity fisheye
 * magnification, squircle app tiles, active indicator dots, and frosted tooltips.
 */
export function Dock({ items, position, ariaLabel, activeItemId, className }: DockProps) {
  const reducedMotion = usePrefersReducedMotion();
  const [hoveredIndex, setHoveredIndex] = useState<number | null>(null);
  const [focusedIndex, setFocusedIndex] = useState<number | null>(null);
  const dockListRef = useRef<HTMLDivElement>(null);

  const horizontal = position === "bottom" || position === "top";
  const activeIndex = hoveredIndex ?? focusedIndex;

  const handlePointerLeave = useCallback(() => {
    setHoveredIndex(null);
  }, []);

  const positionWrapperClass = horizontal
    ? position === "bottom"
      ? "bottom-3.5 left-1/2 -translate-x-1/2"
      : "top-[4.5rem] left-1/2 -translate-x-1/2"
    : position === "left"
      ? "left-3.5 top-1/2 -translate-y-1/2"
      : "right-3.5 top-1/2 -translate-y-1/2";

  return (
    <nav
      aria-label={ariaLabel}
      data-dock-position={position}
      className={cn(
        "pointer-events-none fixed z-40 flex items-center justify-center",
        positionWrapperClass,
        !horizontal &&
          "max-lg:bottom-3 max-lg:left-1/2 max-lg:right-auto max-lg:top-auto max-lg:-translate-x-1/2 max-lg:translate-y-0",
        className
      )}
    >
      <div
        onPointerLeave={handlePointerLeave}
        className={cn(
          "pointer-events-auto",
          horizontal
            ? position === "bottom"
              ? "max-w-[calc(100vw-1.5rem)] overflow-x-auto overflow-y-hidden px-3 pt-[4.5rem] pb-2 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
              : "max-w-[calc(100vw-1.5rem)] overflow-x-auto overflow-y-hidden px-3 pt-1 pb-12 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
            : cn(
                "overflow-visible",
                "max-lg:max-w-[calc(100vw-1.5rem)] max-lg:overflow-x-auto max-lg:overflow-y-hidden max-lg:px-3 max-lg:pt-[4.5rem] max-lg:pb-2 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
              )
        )}
      >
        <div
          ref={dockListRef}
          className={cn(
            "pointer-events-auto relative flex items-center overflow-visible rounded-[22px] p-2 transition-shadow duration-200",
            horizontal ? "min-w-max flex-row gap-5" : "flex-col gap-5 max-lg:flex-row max-lg:gap-5"
          )}
        >
          {/* Apple Liquid Glass refraction layer behind the icons (Snell's-law SVG displacement) */}
          <LiquidGlass
            aria-hidden="true"
            radius={22}
            bevelDepth={14}
            scale={28}
            aberration={4}
            frost={0.6}
            tint={0.42}
            className="pointer-events-none absolute inset-0 border border-white/85 shadow-[0_14px_40px_-10px_rgba(15,23,42,0.18),0_4px_14px_-4px_rgba(59,130,246,0.12),inset_0_1px_0_rgba(255,255,255,0.95),inset_0_-1px_0_rgba(255,255,255,0.5)] dark:border-white/20 dark:shadow-[0_16px_44px_-10px_rgba(0,0,0,0.65),inset_0_1px_0_rgba(255,255,255,0.18)]"
          />
        {items.map((item, index) => {
          const scale = computeScale(activeIndex, index, reducedMotion);
          const transform = `${computeTranslate(scale, position)} scale(${scale.toFixed(3)})`;
          const isHighlighted = activeIndex === index;
          const renderTile = (isActive: boolean) => (
            <>
              {/* Subtle upper-half specular glass sheen */}
              <span
                aria-hidden="true"
                className="pointer-events-none absolute inset-x-0 top-0 h-1/2 rounded-t-[12px] bg-gradient-to-b from-white/30 to-transparent"
              />

              <span className="relative z-10 flex items-center justify-center">
                {item.icon}
              </span>

              {isActive && (
                <span
                  aria-hidden="true"
                  className={cn(
                    "pointer-events-none absolute h-1 w-1 rounded-full bg-slate-900/80 shadow-[0_0_4px_rgba(255,255,255,0.9)] dark:bg-white",
                    INDICATOR_DOT_CLASS[position],
                    !horizontal && "max-lg:-bottom-1.5 max-lg:left-1/2 max-lg:top-auto max-lg:-translate-x-1/2 max-lg:translate-y-0"
                  )}
                />
              )}
            </>
          );

          const tileClassName = (isActive: boolean) =>
            cn(
              "group relative flex items-center justify-center rounded-[12px] outline-none",
              horizontal ? "h-10 w-10 xl:h-[42px] xl:w-[42px]" : "h-9 w-9 2xl:h-10 2xl:w-10 max-lg:h-10 max-lg:w-10",
              "transition-[transform,box-shadow,filter] duration-200 ease-[cubic-bezier(0.22,1,0.36,1)] will-change-transform",
              "focus-visible:ring-2 focus-visible:ring-white focus-visible:ring-offset-2 focus-visible:ring-offset-slate-900/40",
              "bg-gradient-to-br text-white shadow-[0_6px_14px_-4px_rgba(15,23,42,0.38),inset_0_1px_0_rgba(255,255,255,0.45)] ring-1 ring-white/25",
              item.tileGradientClass ?? "from-slate-600 to-slate-800",
              isActive && "ring-2 ring-white/90 shadow-[0_10px_22px_-4px_rgba(15,23,42,0.48),inset_0_1px_0_rgba(255,255,255,0.65)]",
              item.disabled && "opacity-60 grayscale-[35%]"
            );

          return (
            <div
              key={item.id}
              onPointerEnter={() => setHoveredIndex(index)}
              onFocus={() => setFocusedIndex(index)}
              onBlur={() => setFocusedIndex((current) => (current === index ? null : current))}
              className={cn(
                "relative flex shrink-0 items-center justify-center",
                item.separatorBefore && "before:absolute before:-left-3 before:h-8 before:w-px before:bg-slate-400/40",
                isHighlighted ? "z-30" : Math.abs((activeIndex ?? -99) - index) === 1 ? "z-20" : "z-10"
              )}
            >
              {item.onSelect ? (
                <button
                  type="button"
                  disabled={item.disabled}
                  aria-label={item.label}
                  aria-current={activeItemId === item.id ? "page" : undefined}
                  onClick={item.onSelect}
                  style={{
                    transform: reducedMotion ? undefined : transform,
                    transformOrigin: TRANSFORM_ORIGIN_MAP[position],
                  }}
                  className={tileClassName(activeItemId === item.id)}
                >
                  {renderTile(activeItemId === item.id)}
                </button>
              ) : (
                <NavLink
                  to={item.to ?? "/"}
                  end={item.end}
                  aria-label={item.label}
                  style={{
                    transform: reducedMotion ? undefined : transform,
                    transformOrigin: TRANSFORM_ORIGIN_MAP[position],
                  }}
                  className={({ isActive }) => tileClassName(isActive)}
                >
                  {({ isActive }) => renderTile(isActive)}
                </NavLink>
              )}

              {/* Floating frosted tooltip (bright glass in light mode, dark glass in dark mode) */}
              <span
                role="tooltip"
                className={cn(
                  "pointer-events-none absolute z-50 whitespace-nowrap rounded-lg border border-slate-200/90 bg-white/95 px-2.5 py-1 text-[11px] font-medium tracking-tight text-slate-800 shadow-[0_8px_24px_-6px_rgba(15,23,42,0.18)] backdrop-blur-md transition-all duration-150 dark:border-white/15 dark:bg-slate-900/90 dark:text-white dark:shadow-xl",
                  TOOLTIP_POSITION_CLASS[position],
                  !horizontal &&
                    "max-lg:bottom-full max-lg:left-1/2 max-lg:right-auto max-lg:top-auto max-lg:mb-5 max-lg:ml-0 max-lg:-translate-x-1/2 max-lg:translate-y-0",
                  isHighlighted
                    ? "scale-100 opacity-100"
                    : "scale-95 opacity-0"
                )}
              >
                {item.label}
                {item.badge ? (
                  <span className="ml-1.5 rounded bg-indigo-50 px-1 py-0.5 text-[10px] font-medium text-indigo-700 dark:bg-white/15 dark:text-white/90">
                    {item.badge}
                  </span>
                ) : null}
                <span
                  aria-hidden="true"
                  className={cn(
                    "absolute h-2 w-2 border-slate-200/90 bg-white/95 dark:border-white/15 dark:bg-slate-900/90",
                    TOOLTIP_ARROW_CLASS[position],
                    !horizontal &&
                      "max-lg:bottom-auto max-lg:left-1/2 max-lg:right-auto max-lg:top-full max-lg:-mt-1 max-lg:-translate-x-1/2 max-lg:translate-y-0"
                  )}
                />
              </span>
            </div>
          );
          })}
        </div>
      </div>
    </nav>
  );
}

export interface DockPositionOption {
  value: DockPosition;
  label: string;
  ariaLabel: string;
}

export interface DockPositionControlProps {
  value: DockPosition;
  onChange: (position: DockPosition) => void;
  legend: string;
  options: DockPositionOption[];
  className?: string;
}

/**
 * Accessible radio-button selector mirroring PrimeNG DockBasicDemo's
 * Bottom / Top / Left / Right position control.
 */
export function DockPositionControl({
  value,
  onChange,
  legend,
  options,
  className,
}: DockPositionControlProps) {
  const groupName = useId();

  return (
    <fieldset
      role="radiogroup"
      aria-label={legend}
      className={cn(
        "inline-flex flex-wrap items-center gap-3 rounded-full border border-slate-200/80 bg-white/90 px-3.5 py-1.5 shadow-[0_4px_18px_-6px_rgba(15,23,42,0.12)] backdrop-blur-md dark:border-white/10 dark:bg-slate-900/70",
        className
      )}
    >
      <legend className="sr-only">{legend}</legend>
      <span className="hidden text-[10px] font-semibold uppercase tracking-[0.14em] text-muted-foreground sm:inline">
        {legend}
      </span>
      {options.map((option) => {
        const checked = value === option.value;
        const inputId = `${groupName}-${option.value}`;
        return (
          <label
            key={option.value}
            htmlFor={inputId}
            aria-label={option.ariaLabel}
            className="group inline-flex cursor-pointer select-none items-center gap-1.5 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground"
          >
            <input
              id={inputId}
              type="radio"
              name={groupName}
              value={option.value}
              checked={checked}
              onChange={() => onChange(option.value)}
              className="peer sr-only"
            />
            <span
              aria-hidden="true"
              className={cn(
                "flex h-4 w-4 items-center justify-center rounded-full border transition-all duration-150",
                "peer-focus-visible:ring-2 peer-focus-visible:ring-ring peer-focus-visible:ring-offset-2",
                checked
                  ? "border-accent bg-accent shadow-sm"
                  : "border-slate-300 bg-white group-hover:border-slate-400 dark:border-slate-600 dark:bg-slate-800"
              )}
            >
              <span
                className={cn(
                  "h-1.5 w-1.5 rounded-full bg-white transition-transform duration-150",
                  checked ? "scale-100" : "scale-0"
                )}
              />
            </span>
            <span className={cn(checked && "text-foreground")}>{option.label}</span>
          </label>
        );
      })}
    </fieldset>
  );
}
