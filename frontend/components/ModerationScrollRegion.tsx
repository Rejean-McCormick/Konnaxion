'use client';

import { useEffect, useRef, useState, type ReactNode } from 'react';
import styled from 'styled-components';

const Viewport = styled.div`
  width: 100%;
  min-width: 0;
  max-width: 100%;
  overflow-x: auto;
  &:focus-visible {
    outline: 2px solid var(--koa-focus, currentColor);
    outline-offset: -2px;
  }
`;
const Content = styled.div`
  width: 100%;
  min-width: 450px;
`;

/** The only horizontal scroll owner; the width is the measured v16 minimum for moderation. */
export default function ModerationScrollRegion({ label, children }: { label: string; children: ReactNode }) {
  const viewport = useRef<HTMLDivElement>(null);
  const content = useRef<HTMLDivElement>(null);
  const [scrollable, setScrollable] = useState(false);
  useEffect(() => {
    const outer = viewport.current;
    const inner = content.current;
    if (!outer || !inner) return;
    const update = () => setScrollable(outer.scrollWidth > outer.clientWidth + 2);
    update();
    const observer = new ResizeObserver(update);
    observer.observe(outer);
    observer.observe(inner);
    // Observe the table size too, if it changes when rows load.
    const table = inner.querySelector('table');
    if (table) observer.observe(table);
    const mutations = new MutationObserver(update);
    mutations.observe(inner, { childList: true, subtree: true, characterData: true });
    return () => { observer.disconnect(); mutations.disconnect(); };
  }, []);
  return <Viewport
    ref={viewport} data-kx-moderation-scroll="true"
    role={scrollable ? 'region' : undefined}
    aria-label={scrollable ? label : undefined}
    tabIndex={scrollable ? 0 : undefined}
  ><Content ref={content}>{children}</Content></Viewport>;
}
