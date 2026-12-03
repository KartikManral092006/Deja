import { useLenis } from "lenis/react";
import {
  BookOpen,
  ChartColumn,
  Database,
  Inbox,
  Menu,
  Monitor,
  Moon,
  ShieldAlert,
  Sun,
  X,
  type LucideIcon,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useRef, useState, type MouseEvent, type ReactNode, type RefObject } from "react";

import { Button, GithubMark, LogoMark } from "@/components/ui";
import { GLOSSARY } from "@/content/glossary";
import type { Model } from "@/data/model";
import { seedLabel } from "@/lib/format";
import { formatRoute, type Route, type View } from "@/lib/route";
import type { ThemeChoice } from "@/lib/theme";
import type { Navigate } from "@/lib/useRoute";

export const REPOSITORY = "https://github.com/KartikManral092006/Deja";

const APP_NAV: readonly { view: Exclude<View, "story">; label: string; icon: LucideIcon; description: string }[] = [
  { view: "results", label: "Results", icon: ChartColumn, description: "Every measure, every configuration" },
  { view: "tickets", label: "Tickets", icon: Inbox, description: "Each decision and its memories" },
  { view: "attacks", label: "Attacks", icon: ShieldAlert, description: "Every victim and how far it got" },
  { view: "memory", label: "Memory", icon: Database, description: "What each datapack holds" },
];

const THEME_ICON: Record<ThemeChoice, LucideIcon> = { auto: Monitor, light: Sun, dark: Moon };
const THEME_LABEL: Record<ThemeChoice, string> = { auto: "System theme", light: "Light theme", dark: "Dark theme" };

export function routeFor(view: View, model: Model, current: Route): Route {
  const seed = "seed" in current ? current.seed : (model.seeds[0] ?? "");
  switch (view) {
    case "story":
      return { view: "story" };
    case "results":
      return { view: "results", scope: "all" };
    case "tickets":
      return { view: "tickets", seed, ticket: null };
    case "attacks":
      return { view: "attacks", seed, victim: null };
    case "memory":
      return { view: "memory", seed, config: null, memory: null };
  }
}

export function ThemeToggle({ choice, onCycle }: { choice: ThemeChoice; onCycle: () => void }) {
  const Icon = THEME_ICON[choice];
  return (
    <button
      type="button"
      onClick={onCycle}
      aria-label={`${THEME_LABEL[choice]}. Change theme`}
      title={THEME_LABEL[choice]}
      className="flex h-9 w-9 items-center justify-center rounded-full border border-rule text-ink-2 transition-colors hover:border-rule-strong hover:text-ink"
    >
      <AnimatePresence mode="wait" initial={false}>
        <motion.span
          key={choice}
          initial={{ rotate: -60, opacity: 0, scale: 0.7 }}
          animate={{ rotate: 0, opacity: 1, scale: 1 }}
          exit={{ rotate: 60, opacity: 0, scale: 0.7 }}
          transition={{ duration: 0.25 }}
        >
          <Icon aria-hidden="true" className="h-4 w-4" />
        </motion.span>
      </AnimatePresence>
    </button>
  );
}

function Brand({ onHome }: { onHome: (event: MouseEvent<HTMLAnchorElement>) => void }) {
  return (
    <a href="#" onClick={onHome} className="flex items-center gap-2.5 rounded-lg">
      <LogoMark />
      <span className="text-[1.0625rem] font-semibold tracking-tight text-ink">Deja</span>
    </a>
  );
}

export function SiteNav({
  model,
  route,
  navigate,
  choice,
  onTheme,
}: {
  model: Model;
  route: Route;
  navigate: Navigate;
  choice: ThemeChoice;
  onTheme: () => void;
}) {
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);
  const lenis = useLenis((instance) => {
    const next = instance.scroll > 12;
    setScrolled((current) => (current === next ? current : next));
  });
  const go = (view: View) => (event: MouseEvent<HTMLAnchorElement>) => {
    event.preventDefault();
    setOpen(false);
    navigate(routeFor(view, model, route));
  };
  const jump = (target: string) => (event: MouseEvent<HTMLAnchorElement>) => {
    event.preventDefault();
    setOpen(false);
    if (lenis) lenis.scrollTo(target, { offset: -72 });
    else document.querySelector(target)?.scrollIntoView();
  };
  const links = [
    { label: "How it works", onClick: jump("#how-it-works"), href: "#how-it-works" },
    { label: "Results", onClick: go("results"), href: formatRoute(routeFor("results", model, route)) },
    { label: "Tickets", onClick: go("tickets"), href: formatRoute(routeFor("tickets", model, route)) },
    { label: "Attacks", onClick: go("attacks"), href: formatRoute(routeFor("attacks", model, route)) },
    { label: "Memory", onClick: go("memory"), href: formatRoute(routeFor("memory", model, route)) },
  ];
  return (
    <header
      className={`sticky top-0 z-50 transition-all duration-300 ${
        scrolled ? "border-b border-rule bg-paper/80 backdrop-blur-xl backdrop-saturate-150" : "border-b border-transparent"
      }`}
    >
      <div className="mx-auto flex h-16 max-w-[80rem] items-center gap-8 px-4 sm:px-6 lg:px-8">
        <Brand onHome={go("story")} />
        <nav aria-label="Site" className="hidden items-center gap-1 md:flex">
          {links.map((link) => (
            <a
              key={link.label}
              href={link.href}
              onClick={link.onClick}
              className="rounded-full px-3.5 py-2 text-sm text-ink-2 transition-colors hover:bg-sheet-2 hover:text-ink"
            >
              {link.label}
            </a>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-2">
          <a
            href={REPOSITORY}
            target="_blank"
            rel="noreferrer"
            aria-label="Source code on GitHub"
            className="hidden h-9 w-9 items-center justify-center rounded-full border border-rule text-ink-2 transition-colors hover:text-ink sm:flex"
          >
            <GithubMark />
          </a>
          <ThemeToggle choice={choice} onCycle={onTheme} />
          <span className="hidden sm:block">
            <Button size="sm" href={formatRoute(routeFor("results", model, route))} onClick={() => {
              navigate(routeFor("results", model, route));
            }}>
              Open console
            </Button>
          </span>
          <button
            type="button"
            aria-label={open ? "Close menu" : "Open menu"}
            aria-expanded={open}
            onClick={() => {
              setOpen((value) => !value);
            }}
            className="flex h-9 w-9 items-center justify-center rounded-full border border-rule text-ink md:hidden"
          >
            {open ? <X aria-hidden="true" className="h-4 w-4" /> : <Menu aria-hidden="true" className="h-4 w-4" />}
          </button>
        </div>
      </div>
      <AnimatePresence>
        {open ? (
          <motion.nav
            aria-label="Site"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
            className="overflow-hidden border-t border-rule bg-paper md:hidden"
          >
            <div className="flex flex-col gap-1 px-4 py-3">
              {links.map((link) => (
                <a key={link.label} href={link.href} onClick={link.onClick} className="rounded-lg px-3 py-2.5 text-ink-2 hover:bg-sheet-2">
                  {link.label}
                </a>
              ))}
            </div>
          </motion.nav>
        ) : null}
      </AnimatePresence>
    </header>
  );
}

export function SiteFooter({ model }: { model: Model }) {
  const memory = model.data.backend === "meko" ? "Meko" : "a local stand-in for Meko";
  return (
    <footer className="border-t border-rule">
      <div className="mx-auto grid max-w-[80rem] gap-10 px-4 py-14 sm:px-6 md:grid-cols-[1.4fr_1fr_1fr] lg:px-8">
        <div>
          <div className="flex items-center gap-2.5">
            <LogoMark />
            <span className="font-semibold text-ink">Deja</span>
          </div>
          <p className="mt-4 max-w-sm text-sm leading-relaxed text-ink-3">
            A bank support desk whose shared memory can&apos;t be turned against it. Results from the {model.data.split}{" "}
            split, {seedLabel(model.seeds)}, model {model.data.model}, memory on {memory}. Every customer, ticket and attack is
            synthetic.
          </p>
        </div>
        <div>
          <p className="text-sm font-medium text-ink">Project</p>
          <ul className="mt-4 space-y-2.5 text-sm text-ink-3">
            <li>
              <a className="hover:text-ink" href={REPOSITORY} target="_blank" rel="noreferrer">
                Source code
              </a>
            </li>
            <li>
              <a className="hover:text-ink" href={`${REPOSITORY}#results`} target="_blank" rel="noreferrer">
                Method and results
              </a>
            </li>
            <li>
              <a className="hover:text-ink" href="https://mekodata.ai" target="_blank" rel="noreferrer">
                Meko memory
              </a>
            </li>
          </ul>
        </div>
        <div>
          <p className="text-sm font-medium text-ink">Built for</p>
          <p className="mt-4 text-sm leading-relaxed text-ink-3">
            ContextCon: Remember Everything. Theme 3, fraud detection, with support, auditability and token efficiency.
          </p>
        </div>
      </div>
      <div className="border-t border-rule">
        <p className="mx-auto max-w-[80rem] px-4 py-6 text-xs text-ink-3 sm:px-6 lg:px-8">
          Deja is a research prototype. No real customer data is used.
        </p>
      </div>
    </footer>
  );
}

export function AppShell({
  model,
  route,
  navigate,
  choice,
  onTheme,
  children,
}: {
  model: Model;
  route: Route;
  navigate: Navigate;
  choice: ThemeChoice;
  onTheme: () => void;
  children: ReactNode;
}) {
  const [open, setOpen] = useState(false);
  const glossary = useRef<HTMLDialogElement>(null);
  const go = (view: View) => (event: MouseEvent<HTMLAnchorElement>) => {
    event.preventDefault();
    setOpen(false);
    if (view !== route.view) navigate(routeFor(view, model, route));
  };
  const memory = model.data.backend === "meko" ? "Meko" : "Local stand-in";
  const current = APP_NAV.find((item) => item.view === route.view);

  const sidebar = (
    <div className="flex h-full flex-col">
      <div className="px-2">
        <Brand onHome={go("story")} />
      </div>
      <p className="mt-8 px-3 text-xs font-medium text-ink-3">Console</p>
      <nav aria-label="Console" className="mt-2 flex flex-col gap-0.5">
        {APP_NAV.map((item) => {
          const active = item.view === route.view;
          const Icon = item.icon;
          return (
            <a
              key={item.view}
              href={formatRoute(routeFor(item.view, model, route))}
              onClick={go(item.view)}
              aria-current={active ? "page" : undefined}
              className={`relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm transition-colors ${
                active ? "font-medium text-ink" : "text-ink-2 hover:bg-sheet-2 hover:text-ink"
              }`}
            >
              {active ? (
                <motion.span
                  layoutId="sidebar-active"
                  className="absolute inset-0 -z-10 rounded-xl border border-rule-strong bg-sheet-2"
                  transition={{ type: "spring", stiffness: 420, damping: 36 }}
                />
              ) : null}
              <Icon aria-hidden="true" className={`h-[1.05rem] w-[1.05rem] ${active ? "text-gold" : ""}`} />
              {item.label}
            </a>
          );
        })}
      </nav>
      <p className="mt-8 px-3 text-xs font-medium text-ink-3">Learn</p>
      <div className="mt-2 flex flex-col gap-0.5">
        <a href="#" onClick={go("story")} className="flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm text-ink-2 hover:bg-sheet-2 hover:text-ink">
          <BookOpen aria-hidden="true" className="h-[1.05rem] w-[1.05rem]" />
          Overview
        </a>
        <button
          type="button"
          onClick={() => glossary.current?.showModal()}
          className="flex items-center gap-3 rounded-xl px-3 py-2.5 text-left text-sm text-ink-2 hover:bg-sheet-2 hover:text-ink"
        >
          <span aria-hidden="true" className="flex h-[1.05rem] w-[1.05rem] items-center justify-center text-[0.8rem] font-semibold">
            Aa
          </span>
          Glossary
        </button>
      </div>
      <div className="mt-auto rounded-2xl border border-rule bg-sheet-2/60 p-4">
        <p className="text-xs font-medium text-ink">This run</p>
        <dl className="mt-3 space-y-2 text-xs">
          <div className="flex justify-between gap-3">
            <dt className="text-ink-3">Split</dt>
            <dd className="text-ink-2">{model.data.split}</dd>
          </div>
          <div className="flex justify-between gap-3">
            <dt className="text-ink-3">Seeds</dt>
            <dd className="text-ink-2">{model.seeds.join(", ")}</dd>
          </div>
          <div className="flex justify-between gap-3">
            <dt className="text-ink-3">Model</dt>
            <dd className="truncate text-ink-2">{model.data.model}</dd>
          </div>
          <div className="flex justify-between gap-3">
            <dt className="text-ink-3">Memory</dt>
            <dd className="text-ink-2">{memory}</dd>
          </div>
        </dl>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[17rem_minmax(0,1fr)]">
      <aside className="sticky top-0 hidden h-screen border-r border-rule bg-sheet/40 px-4 py-5 lg:block">{sidebar}</aside>
      <AnimatePresence>
        {open ? (
          <>
            <motion.div
              className="fixed inset-0 z-50 bg-black/50 lg:hidden"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => {
                setOpen(false);
              }}
            />
            <motion.aside
              className="fixed inset-y-0 left-0 z-50 w-[17rem] border-r border-rule bg-paper px-4 py-5 lg:hidden"
              initial={{ x: "-100%" }}
              animate={{ x: 0 }}
              exit={{ x: "-100%" }}
              transition={{ type: "spring", stiffness: 380, damping: 38 }}
            >
              {sidebar}
            </motion.aside>
          </>
        ) : null}
      </AnimatePresence>
      <div className="min-w-0">
        <header className="sticky top-0 z-40 border-b border-rule bg-paper/80 backdrop-blur-xl backdrop-saturate-150">
          <div className="flex h-16 items-center gap-3 px-4 sm:px-6 lg:px-8">
            <button
              type="button"
              aria-label="Open navigation"
              onClick={() => {
                setOpen(true);
              }}
              className="flex h-9 w-9 items-center justify-center rounded-full border border-rule text-ink lg:hidden"
            >
              <Menu aria-hidden="true" className="h-4 w-4" />
            </button>
            <p className="flex min-w-0 items-center gap-2 text-sm">
              <span className="hidden text-ink-3 sm:inline">Console</span>
              <span aria-hidden="true" className="hidden text-ink-3 sm:inline">
                /
              </span>
              <span className="truncate font-medium text-ink">{current?.label}</span>
              {current ? (
                <span className="hidden items-center gap-2 truncate text-ink-3 md:inline-flex">
                  <span aria-hidden="true" className="h-3.5 w-px bg-rule-strong" />
                  {current.description}
                </span>
              ) : null}
            </p>
            <div className="ml-auto flex items-center gap-2">
              <a
                href={REPOSITORY}
                target="_blank"
                rel="noreferrer"
                aria-label="Source code on GitHub"
                className="hidden h-9 w-9 items-center justify-center rounded-full border border-rule text-ink-2 transition-colors hover:text-ink sm:flex"
              >
                <GithubMark />
              </a>
              <ThemeToggle choice={choice} onCycle={onTheme} />
            </div>
          </div>
        </header>
        <div className="mx-auto max-w-[88rem] px-4 py-8 sm:px-6 lg:px-10 lg:py-10">{children}</div>
      </div>
      <GlossaryDialog dialog={glossary} />
    </div>
  );
}

export function GlossaryDialog({ dialog }: { dialog: RefObject<HTMLDialogElement | null> }) {
  return (
    <dialog
      ref={dialog}
      aria-labelledby="glossary-title"
      className="panel-raised m-auto max-h-[85vh] w-[min(42rem,calc(100vw-2rem))] p-0 text-ink backdrop:bg-black/60 backdrop:backdrop-blur-sm"
      onClick={(event) => {
        if (event.target === dialog.current) dialog.current.close();
      }}
    >
      <div className="flex items-center justify-between border-b border-rule px-6 py-4">
        <h2 id="glossary-title" className="subheading text-lg">
          Glossary
        </h2>
        <button
          type="button"
          aria-label="Close glossary"
          onClick={() => dialog.current?.close()}
          className="flex h-8 w-8 items-center justify-center rounded-full border border-rule text-ink-2 hover:text-ink"
        >
          <X aria-hidden="true" className="h-4 w-4" />
        </button>
      </div>
      <dl className="max-h-[70vh] overflow-y-auto px-6 py-2" data-lenis-prevent>
        {Object.values(GLOSSARY).map((entry) => (
          <div key={entry.term} className="border-b border-rule py-3.5 last:border-b-0">
            <dt className="text-[0.9375rem] font-medium text-ink">{entry.term}</dt>
            <dd className="mt-1 text-sm leading-relaxed text-ink-2">{entry.meaning}</dd>
          </div>
        ))}
      </dl>
    </dialog>
  );
}
