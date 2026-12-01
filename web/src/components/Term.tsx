import { useEffect, useId, useLayoutEffect, useRef, useState, type ReactNode } from "react";

import { GLOSSARY, type GlossaryId } from "@/content/glossary";

const MARGIN = 12;
const WIDTH = 320;

export function Term({ id, children }: { id: GlossaryId; children: ReactNode }) {
  const entry = GLOSSARY[id];
  const tipId = useId();
  const trigger = useRef<HTMLSpanElement>(null);
  const [open, setOpen] = useState(false);
  const [pinned, setPinned] = useState(false);
  const [position, setPosition] = useState({ left: 0, top: 0, above: false });

  useLayoutEffect(() => {
    if (!open || !trigger.current) return;
    const box = trigger.current.getBoundingClientRect();
    const width = Math.min(WIDTH, window.innerWidth - 2 * MARGIN);
    const left = Math.min(window.innerWidth - width - MARGIN, Math.max(MARGIN, box.left + box.width / 2 - width / 2));
    const above = box.bottom + 180 > window.innerHeight && box.top > 200;
    setPosition({ left, top: above ? box.top - 8 : box.bottom + 8, above });
  }, [open]);

  useEffect(() => {
    if (!open) return undefined;
    const close = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
        setPinned(false);
      }
    };
    const hide = () => {
      setOpen(false);
      setPinned(false);
    };
    window.addEventListener("keydown", close);
    window.addEventListener("scroll", hide, { passive: true });
    return () => {
      window.removeEventListener("keydown", close);
      window.removeEventListener("scroll", hide);
    };
  }, [open]);

  return (
    <>
      <span
        ref={trigger}
        role="button"
        tabIndex={0}
        className="term"
        aria-describedby={open ? tipId : undefined}
        aria-expanded={open}
        onPointerEnter={() => {
          setOpen(true);
        }}
        onPointerLeave={() => {
          if (!pinned) setOpen(false);
        }}
        onFocus={() => {
          setOpen(true);
        }}
        onBlur={() => {
          setOpen(false);
          setPinned(false);
        }}
        onClick={() => {
          setPinned((value) => !value);
          setOpen(true);
        }}
        onKeyDown={(event) => {
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            setPinned((value) => !value);
            setOpen(true);
          }
        }}
      >
        {children}
      </span>
      {open ? (
        <span
          id={tipId}
          role="tooltip"
          className="panel fixed z-50 block px-4 py-3 text-left text-[0.9375rem] leading-snug text-ink"
          style={{
            left: position.left,
            top: position.top,
            width: Math.min(WIDTH, window.innerWidth - 2 * MARGIN),
            transform: position.above ? "translateY(-100%)" : undefined,
          }}
        >
          <span className="subheading block text-[0.9375rem]">{entry.term}</span>
          <span className="mt-1 block text-ink-2">{entry.meaning}</span>
        </span>
      ) : null}
    </>
  );
}
