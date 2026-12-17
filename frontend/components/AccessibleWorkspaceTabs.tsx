'use client';

import { useCallback, useEffect, useId, useRef, useState, type KeyboardEvent, type ReactNode } from 'react';
import styled from 'styled-components';

const Root = styled.div`
  min-width: 0;
  max-width: 100%;
`;
const Strip = styled.div`
  display: flex;
  flex-wrap: nowrap;
  align-items: stretch;
  gap: 4px;
  min-width: 0;
  max-width: 100%;
  overflow-x: auto;
  padding: 4px 4px 8px;
  margin-bottom: 16px;
  border-bottom: 1px solid var(--ant-color-border, currentColor);
`;
const Tab = styled.button`
  flex: 0 0 auto;
  max-width: 100%;
  min-height: 36px;
  padding: 7px 12px;
  border: 1px solid transparent;
  border-radius: 8px;
  background: transparent;
  color: var(--koa-text, var(--ant-color-text));
  font: inherit;
  white-space: normal;
  overflow-wrap: anywhere;
  cursor: pointer;
  &[aria-selected="true"] {
    border-color: var(--ant-color-border, currentColor);
    background: var(--koa-raised, var(--ant-color-bg-elevated));
    box-shadow: inset 0 -2px 0 var(--kx-readable-active-text, currentColor);
    font-weight: 600;
  }
  &:focus-visible {
    outline: 2px solid var(--koa-focus, currentColor);
    outline-offset: -2px;
  }
`;
const Panel = styled.div`
  min-width: 0;
  max-width: 100%;
  &[hidden] { display: none; }
  &:focus-visible { outline: 2px solid var(--koa-focus, currentColor); outline-offset: -2px; }
`;

export type WorkspaceTabItem = { key: string; label: ReactNode; children?: ReactNode };
type Props = {
  label: string;
  items: readonly WorkspaceTabItem[];
  activeKey: string;
  onChange: (key: string) => void;
};

/** Local Workspace navigation. All panel IDs exist; content is mounted lazily and retained. */
export default function AccessibleWorkspaceTabs({ label, items, activeKey, onChange }: Props) {
  const id = useId();
  const strip = useRef<HTMLDivElement>(null);
  const buttons = useRef(new Map<string, HTMLButtonElement>());
  const [visited, setVisited] = useState<Set<string>>(() => new Set([activeKey]));
  const selected = items.some(item => item.key === activeKey) ? activeKey : items[0]?.key;
  const reveal = useCallback((key: string) => {
    const element = buttons.current.get(key);
    const container = strip.current;
    if (element && container) {
      const tab = element.getBoundingClientRect();
      const box = container.getBoundingClientRect();
      if (tab.left < box.left + 4) container.scrollLeft -= box.left + 4 - tab.left;
      else if (tab.right > box.right - 4) container.scrollLeft += tab.right - box.right + 4;
    }
  }, []);
  useEffect(() => {
    if (!selected) return;
    setVisited(previous => previous.has(selected) ? previous : new Set(Array.from(previous).concat(selected)));
    reveal(selected);
  }, [selected, reveal]);
  const handleKey = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    if (!items.length) return;
    let next: number;
    switch (event.key) {
      case 'ArrowRight': next = (index + 1) % items.length; break;
      case 'ArrowLeft': next = (index + items.length - 1) % items.length; break;
      case 'Home': next = 0; break;
      case 'End': next = items.length - 1; break;
      default: return;
    }
    event.preventDefault();
    const item = items[next];
    if (!item) return;
    onChange(item.key);
    buttons.current.get(item.key)?.focus({ preventScroll: true });
    reveal(item.key);
  };
  return <Root>
    <Strip ref={strip} role="tablist" aria-label={label} aria-orientation="horizontal" data-kx-workspace-tabs="true">
      {items.map((item, index) => <Tab
        key={item.key}
        ref={element => { if (element) buttons.current.set(item.key, element); else buttons.current.delete(item.key); }}
        type="button" role="tab"
        id={id + '-tab-' + item.key} aria-controls={id + '-panel-' + item.key}
        aria-selected={selected === item.key} tabIndex={selected === item.key ? 0 : -1}
        onClick={() => onChange(item.key)} onKeyDown={event => handleKey(event, index)}
      >{item.label}</Tab>)}
    </Strip>
    {items.map(item => <Panel
      key={item.key} id={id + '-panel-' + item.key} role="tabpanel"
      aria-labelledby={id + '-tab-' + item.key}
      hidden={selected !== item.key} tabIndex={selected === item.key ? 0 : -1}
    >{(selected === item.key || visited.has(item.key)) && item.children}</Panel>)}
  </Root>;
}
