'use client';

import styled from 'styled-components';

const Group = styled.fieldset`
  display: inline-flex;
  flex: 0 1 auto;
  flex-wrap: wrap;
  align-items: center;
  gap: 2px;
  min-inline-size: 0;
  max-width: 100%;
  margin: 0;
  padding: 2px;
  border: 1px solid var(--ant-color-border);
  border-radius: 999px;
  background: var(--koa-surface, var(--ant-color-bg-container));
  color: var(--koa-text, var(--ant-color-text));

  legend {
    position: absolute;
    width: 1px;
    height: 1px;
    padding: 0;
    overflow: hidden;
    clip-path: inset(50%);
    white-space: nowrap;
    border: 0;
  }
  label { position: relative; display: inline-flex; min-width: 0; cursor: pointer; }
  input { position: absolute; inset: 0; width: 100%; height: 100%; margin: 0; opacity: 0; cursor: pointer; }
  label span {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 28px;
    min-height: 26px;
    padding: 0 7px;
    border: 1px solid transparent;
    border-radius: 999px;
    color: inherit;
    font-size: 12px;
    line-height: 1.3;
    font-weight: 600;
    overflow-wrap: anywhere;
  }
  input:checked + span {
    border-color: var(--kx-readable-active-text, var(--koa-text, var(--ant-color-text)));
    background: var(--koa-raised, var(--ant-color-bg-elevated));
    font-weight: 700;
  }
  input:focus-visible + span {
    outline: 2px solid var(--koa-focus, currentColor);
    outline-offset: 2px;
  }
`;

interface Props<T extends string> {
  name: string;
  label: string;
  value: T;
  options: ReadonlyArray<{ label: string; value: T }>;
  onChange: (value: T) => void;
}

/** Native radios: checked state, accessible legend and browser keyboard behavior. */
export default function AccessibleSegmented<T extends string>({ name, label, value, options, onChange }: Props<T>) {
  return (
    <Group>
      <legend>{label}</legend>
      {options.map(option => (
        <label key={option.value}>
          <input type="radio" name={name} value={option.value} checked={value === option.value}
            onChange={event => { if (event.currentTarget.checked) onChange(option.value); }} />
          <span>{option.label}</span>
        </label>
      ))}
    </Group>
  );
}
