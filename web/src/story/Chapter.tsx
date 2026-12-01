import type { ReactNode } from "react";

export function Chapter({
  number,
  title,
  intro,
  children,
  id,
}: {
  number: number;
  title: string;
  intro?: ReactNode;
  children: ReactNode;
  id: string;
}) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className="mx-auto max-w-[84rem] px-4 pt-28 sm:px-8 sm:pt-36">
      <div className="grid gap-x-10 lg:grid-cols-[4.5rem_1fr]">
        <p aria-hidden="true" className="figure hidden pt-2 text-[3.5rem] text-rule lg:block">
          {number}
        </p>
        <div className="min-w-0">
          <h2 id={`${id}-title`} className="heading text-[2.25rem] sm:text-[3.25rem]">
            <span className="sr-only">Chapter {number}: </span>
            {title}
          </h2>
          {intro ? <div className="prose-measure mt-4 text-[1.1875rem] leading-relaxed text-ink-2">{intro}</div> : null}
          <div className="mt-10">{children}</div>
        </div>
      </div>
    </section>
  );
}
