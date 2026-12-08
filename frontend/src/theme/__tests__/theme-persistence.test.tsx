import React from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import { ThemeProvider, useTheme } from '@/context/ThemeContext';
import { themeById } from '../index';

jest.mock('@/context/LanguageContext', () => ({ useLanguage: () => ({ language: 'en' }) }));
// Exercise the real provider and registry, not the Ant Design rendering internals.
jest.mock('antd', () => {
  const actual = jest.requireActual('antd');
  return { ...actual, ConfigProvider: ({ children }: { children: React.ReactNode }) => children,
    App: ({ children }: { children: React.ReactNode }) => children };
});

function Probe() {
  const { themeType, setThemeType } = useTheme();
  return <><output>{themeType}</output><button onClick={() => setThemeType('facetDark')}>Facet Dark</button><button onClick={() => setThemeType('sunburst')}>Copper Sand</button></>;
}

afterEach(() => { localStorage.clear(); document.documentElement.removeAttribute('style'); document.documentElement.removeAttribute('class'); document.documentElement.removeAttribute('data-theme'); document.documentElement.removeAttribute('data-koa-theme'); });

it('restores an exact historical ID, switches to Facet without stale colors, and survives remount', () => {
  localStorage.setItem('themeType', 'mauveAurora');
  const view = render(<ThemeProvider><Probe /></ThemeProvider>);
  expect(screen.getByText('mauveAurora')).toBeInTheDocument();
  expect(localStorage.getItem('themeType')).toBe('mauveAurora');
  expect(document.documentElement.style.getPropertyValue('--koa-surface')).toBe(themeById.mauveAurora.colors.surface);
  fireEvent.click(screen.getByRole('button', { name: 'Facet Dark' }));
  expect(localStorage.getItem('themeType')).toBe('facetDark');
  expect(document.documentElement.style.getPropertyValue('--koa-surface')).toBe('');
  expect(document.documentElement.style.getPropertyValue('--primary')).toBe('');
  fireEvent.click(screen.getByRole('button', { name: 'Copper Sand' }));
  expect(localStorage.getItem('themeType')).toBe('sunburst');
  expect(document.documentElement.dataset.koaTheme).toBe('light');
  view.unmount();
  render(<ThemeProvider><Probe /></ThemeProvider>);
  expect(screen.getByText('sunburst')).toBeInTheDocument();
  expect(localStorage.getItem('themeType')).toBe('sunburst');
});
