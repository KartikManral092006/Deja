import type { ReactNode } from "react";

export function Page({ children }: { children: ReactNode }) {
  return <div className="mx-auto max-w-[84rem] px-4 pt-10 pb-6 sm:px-8 sm:pt-14">{children}</div>;
}

export function PageIntro({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="mb-8">
      <h1 className="heading text-[2.25rem] sm:text-[3rem]">{title}</h1>
      <div className="prose-measure mt-3 text-[1.0625rem] text-ink-2">{children}</div>
    </div>
  );
}

export function Section({ title, intro, children, id }: { title: string; intro?: ReactNode; children: ReactNode; id?: string }) {
  return (
    <section className="mt-14" aria-labelledby={id}>
      <h2 id={id} className="heading text-[1.75rem] sm:text-[2rem]">
        {title}
      </h2>
      {intro ? <div className="prose-measure mt-2 text-ink-2">{intro}</div> : null}
      <div className="mt-6">{children}</div>
    </section>
  );
}

export function Filters({ children }: { children: ReactNode }) {
  return <div className="mb-8 flex flex-wrap items-center gap-x-6 gap-y-3">{children}</div>;
}
