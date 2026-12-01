import type { ReactNode } from "react";

export function Page({ children }: { children: ReactNode }) {
  return <div className="flex flex-col gap-8">{children}</div>;
}

export function PageIntro({ title, children, actions }: { title: string; children: ReactNode; actions?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-6">
      <div className="min-w-0">
        <h1 className="heading text-[1.875rem] text-ink sm:text-[2.25rem]">{title}</h1>
        <div className="prose-measure mt-2 text-[0.9875rem] leading-relaxed text-ink-2">{children}</div>
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-3">{actions}</div> : null}
    </div>
  );
}

export function Section({ title, intro, children, id }: { title: string; intro?: ReactNode; children: ReactNode; id?: string }) {
  return (
    <section className="flex flex-col gap-4" aria-labelledby={id}>
      <div>
        <h2 id={id} className="subheading text-[1.25rem] text-ink">
          {title}
        </h2>
        {intro ? <div className="prose-measure mt-1 text-sm text-ink-3">{intro}</div> : null}
      </div>
      {children}
    </section>
  );
}

export function Filters({ children }: { children: ReactNode }) {
  return <div className="panel flex flex-wrap items-center gap-x-6 gap-y-3 px-4 py-3">{children}</div>;
}
