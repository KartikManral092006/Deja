import { motion } from "motion/react";
import type { ComponentType, ReactNode } from "react";

type IconType = ComponentType<{ className?: string; "aria-hidden"?: boolean | "true" }>;

const BUTTON_BASE =
  "group inline-flex items-center justify-center gap-2 rounded-full font-medium whitespace-nowrap transition-all duration-300 ease-[var(--ease-out)] focus-visible:outline-2 disabled:pointer-events-none disabled:opacity-50";

const BUTTON_LOOK = {
  primary:
    "bg-gold text-on-gold shadow-[0_0_0_1px_var(--gold),0_8px_24px_-8px_var(--gold-glow)] hover:brightness-110 hover:shadow-[0_0_0_1px_var(--gold),0_12px_32px_-8px_var(--gold-glow)]",
  secondary: "border border-rule-strong bg-sheet text-ink hover:border-ink-3 hover:bg-sheet-2",
  ghost: "text-ink-2 hover:bg-sheet-2 hover:text-ink",
} as const;

const BUTTON_SIZE = { sm: "h-9 px-4 text-sm", md: "h-11 px-5 text-[0.9375rem]", lg: "h-12 px-6 text-base" } as const;

export function Button({
  children,
  onClick,
  href,
  variant = "primary",
  size = "md",
  icon: Icon,
  external = false,
  className = "",
}: {
  children: ReactNode;
  onClick?: () => void;
  href?: string;
  variant?: keyof typeof BUTTON_LOOK;
  size?: keyof typeof BUTTON_SIZE;
  icon?: IconType;
  external?: boolean;
  className?: string;
}) {
  const classes = `${BUTTON_BASE} ${BUTTON_LOOK[variant]} ${BUTTON_SIZE[size]} ${className}`;
  const content = (
    <>
      {children}
      {Icon ? <Icon aria-hidden="true" className="h-4 w-4 transition-transform duration-300 group-hover:translate-x-0.5" /> : null}
    </>
  );
  if (href) {
    return (
      <motion.a
        whileTap={{ scale: 0.97 }}
        href={href}
        onClick={onClick}
        className={classes}
        {...(external ? { target: "_blank", rel: "noreferrer" } : {})}
      >
        {content}
      </motion.a>
    );
  }
  return (
    <motion.button whileTap={{ scale: 0.97 }} type="button" onClick={onClick} className={classes}>
      {content}
    </motion.button>
  );
}

export function Card({
  title,
  description,
  action,
  children,
  className = "",
  padded = true,
}: {
  title?: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
  padded?: boolean;
}) {
  return (
    <section className={`panel min-w-0 ${className}`}>
      {title ? (
        <header className="flex flex-wrap items-start justify-between gap-3 border-b border-rule px-5 py-4 sm:px-6">
          <div className="min-w-0">
            <h3 className="subheading text-[0.9375rem] text-ink">{title}</h3>
            {description ? <p className="mt-0.5 text-sm text-ink-3">{description}</p> : null}
          </div>
          {action}
        </header>
      ) : null}
      <div className={padded ? "p-5 sm:p-6" : ""}>{children}</div>
    </section>
  );
}

export function Stat({
  label,
  value,
  unit,
  note,
  icon: Icon,
  emphasis = false,
}: {
  label: string;
  value: ReactNode;
  unit?: string;
  note?: ReactNode;
  icon?: IconType;
  emphasis?: boolean;
}) {
  return (
    <div className={`panel relative overflow-hidden p-5 ${emphasis ? "border-gold/40" : ""}`}>
      {emphasis ? <div aria-hidden="true" className="glow pointer-events-none absolute -inset-10 opacity-70" /> : null}
      <div className="relative flex items-center justify-between gap-3">
        <p className="label">{label}</p>
        {Icon ? (
          <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-rule bg-sheet-2 text-ink-2">
            <Icon aria-hidden="true" className="h-4 w-4" />
          </span>
        ) : null}
      </div>
      <p className="relative mt-3 flex items-baseline gap-1.5">
        <span className={`figure text-[2.25rem] ${emphasis ? "gold-text" : "text-ink"}`}>{value}</span>
        {unit ? <span className="text-sm text-ink-3">{unit}</span> : null}
      </p>
      {note ? <p className="relative mt-2 text-sm text-ink-2">{note}</p> : null}
    </div>
  );
}

export function SectionHeader({
  kicker,
  title,
  description,
  align = "left",
}: {
  kicker?: string;
  title: ReactNode;
  description?: ReactNode;
  align?: "left" | "center";
}) {
  return (
    <div className={align === "center" ? "mx-auto max-w-3xl text-center" : "max-w-3xl"}>
      {kicker ? (
        <p className={`inline-flex items-center gap-2 text-sm font-medium text-gold ${align === "center" ? "justify-center" : ""}`}>
          <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-gold" />
          {kicker}
        </p>
      ) : null}
      <h2 className="heading mt-3 text-[2rem] text-ink sm:text-[2.75rem]">{title}</h2>
      {description ? (
        <div className={`mt-4 text-[1.0625rem] leading-relaxed text-ink-2 ${align === "center" ? "mx-auto" : ""} prose-measure`}>
          {description}
        </div>
      ) : null}
    </div>
  );
}

export function GithubMark({ className = "h-4 w-4" }: { className?: string }) {
  return (
    <svg viewBox="0 0 16 16" className={className} aria-hidden="true" fill="currentColor">
      <path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z" />
    </svg>
  );
}

export function LogoMark({ className = "h-7 w-7" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true">
      <defs>
        <linearGradient id="deja-gold" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="var(--gold-bright)" />
          <stop offset="1" stopColor="var(--gold)" />
        </linearGradient>
      </defs>
      <rect x="1" y="1" width="30" height="30" rx="9" fill="var(--surface-2)" stroke="var(--border-strong)" />
      <circle cx="16" cy="16" r="10" fill="none" stroke="url(#deja-gold)" strokeWidth="1.6" strokeDasharray="1.6 2.2" />
      <circle cx="16" cy="16" r="6.5" fill="none" stroke="url(#deja-gold)" strokeWidth="1.6" />
      <circle cx="16" cy="16" r="2.6" fill="url(#deja-gold)" />
    </svg>
  );
}
