/** Host-owned projection of existing personal palettes onto shared Facet geometry.
 * Never redefine the canonical brand or modify the vendored adapter. */
import type { ThemeConfig, theme as AntdTheme } from 'antd';
import { facetAntdConfig } from '@/design/facet/adapters/react/FacetAntd';
import type { Theme } from './types';

export const isFacetProfile = (profile: Theme) => profile.id === 'facetLight' || profile.id === 'facetDark';
const focusColor = (profile: Theme) => profile.isDark ? profile.colors.accent1 ?? profile.colors.primary : profile.colors.primary;

export function konnaxionThemeConfig(antdTheme: typeof AntdTheme, profile: Theme): ThemeConfig {
  const mode = profile.isDark ? 'dark' : 'light';
  const shared = facetAntdConfig(antdTheme, mode);
  if (isFacetProfile(profile)) return shared;
  const c = profile.colors;
  const focus = focusColor(profile);
  const selected = c.menuSelectedBg ?? c.primarySubtle;
  const selectedText = c.menuSelectedText ?? c.text;
  const base = profile.isDark ? antdTheme.darkAlgorithm : antdTheme.defaultAlgorithm;
  const personalAlgorithm: typeof antdTheme.darkAlgorithm = seed => ({ ...base(seed), colorPrimary: c.primary, colorSuccess: c.success, colorWarning: c.warning, colorError: c.danger, colorInfo: c.info });
  return {
    ...shared,
    algorithm: personalAlgorithm,
    token: {
      ...shared.token,
      colorPrimary: c.primary, colorPrimaryHover: c.primaryHover, colorPrimaryActive: c.primaryActive,
      colorPrimaryBg: c.primarySubtle, colorPrimaryBorder: c.primarySoft,
      colorPrimaryText: focus, colorPrimaryTextHover: focus, colorPrimaryTextActive: focus,
      colorLink: focus, colorLinkHover: focus, colorTextLightSolid: c.textOnBrand,
      colorTextBase: c.text, colorText: c.text, colorTextSecondary: c.textMuted,
      colorTextTertiary: c.textMuted, colorTextPlaceholder: c.textMuted, colorTextDisabled: c.textMuted,
      colorBgBase: c.background, colorBgLayout: c.background, colorBgContainer: c.surface,
      colorBgElevated: c.surfaceAlt, colorBorder: c.borderStrong, colorBorderSecondary: c.border, colorSplit: c.border,
      colorSuccess: c.success, colorWarning: c.warning, colorError: c.danger, colorInfo: c.info,
      colorFillQuaternary: c.surfaceAlt, controlItemBgHover: c.backgroundAlt, controlItemBgActive: c.primarySubtle,
      controlOutline: c.focusRing ?? focus,
    },
    components: {
      ...shared.components,
      Layout: { ...shared.components?.Layout, headerBg: c.surface, bodyBg: c.background, siderBg: c.backgroundAlt, triggerBg: c.surfaceAlt, triggerColor: c.text },
      Menu: { ...shared.components?.Menu, itemBg: c.surface, itemColor: c.textMuted, itemHoverBg: c.backgroundAlt, itemSelectedBg: selected, itemSelectedColor: selectedText, subMenuItemBg: c.surface, darkItemBg: c.surface, darkItemColor: c.textMuted, darkItemHoverBg: c.backgroundAlt, darkItemSelectedBg: selected, darkItemSelectedColor: selectedText, darkSubMenuItemBg: c.surface },
      Card: { ...shared.components?.Card, headerBg: c.surface }, Button: { ...shared.components?.Button, primaryColor: c.textOnBrand },
      Table: { ...shared.components?.Table, headerBg: c.surfaceAlt, headerColor: c.text, rowHoverBg: c.backgroundAlt, rowSelectedBg: c.primarySubtle },
      Modal: { ...shared.components?.Modal, contentBg: c.surface, headerBg: c.surface, titleColor: c.text },
      Drawer: { colorBgElevated: c.surface }, Dropdown: { colorBgElevated: c.surfaceAlt, controlItemBgHover: c.primarySubtle },
      Popover: { colorBgElevated: c.surfaceAlt }, Popconfirm: { colorBgElevated: c.surfaceAlt },
      Tabs: { itemSelectedColor: focus, inkBarColor: focus }, Input: { activeBorderColor: focus, hoverBorderColor: focus },
      Select: { optionSelectedBg: c.primarySubtle, optionSelectedColor: c.text },
    },
  };
}

/** Tailwind expects HSL channels, not hex strings. All registered colors here are six-digit hex. */
export function hexToHsl(hex: string): string {
  if (!/^#[0-9a-f]{6}$/i.test(hex)) throw new Error(`Invalid palette color: ${hex}`);
  const channel = (i: number) => parseInt(hex.slice(i, i + 2), 16) / 255;
  const r = channel(1), g = channel(3), b = channel(5);
  const max = Math.max(r, g, b), min = Math.min(r, g, b), delta = max - min;
  const l = (max + min) / 2;
  const s = delta === 0 ? 0 : delta / (1 - Math.abs(2 * l - 1));
  let h = delta === 0 ? 0 : max === r ? (g - b) / delta : max === g ? (b - r) / delta + 2 : (r - g) / delta + 4;
  h = (h * 60 + 360) % 360;
  return `${h.toFixed(3)} ${(s * 100).toFixed(3)}% ${(l * 100).toFixed(3)}%`;
}

export function profileCssVariables(profile: Theme): Record<string, string> {
  const c = profile.colors;
  const focus = focusColor(profile);
  // Keep default Facet values exactly as generated, including the optical/material roles.
  if (isFacetProfile(profile)) return {};
  const roles = {
    '--koa-canvas': c.background, '--koa-surface': c.surface, '--koa-raised': c.surfaceAlt,
    '--koa-text': c.text, '--koa-muted': c.textMuted, '--koa-line': c.border, '--koa-control-line': c.borderStrong,
    '--koa-focus': focus, '--koa-selection': c.primarySubtle,
    '--koa-material-top': c.surface, '--koa-material-rim': c.border, '--koa-crystal-tint': c.surfaceAlt,
    '--koa-status-success': c.success, '--koa-status-warning': c.warning, '--koa-status-danger': c.danger, '--koa-status-info': c.info,
    '--konnaxion-action': c.primary, '--konnaxion-action-hover': c.primaryHover, '--konnaxion-action-active': c.primaryActive,
    '--konnaxion-action-text': c.textOnBrand,
  };
  const hslRoles = {
    background: c.background, foreground: c.text, card: c.surface, 'card-foreground': c.text,
    popover: c.surfaceAlt, 'popover-foreground': c.text, primary: c.primary, 'primary-foreground': c.textOnBrand,
    secondary: c.surfaceAlt, 'secondary-foreground': c.text, muted: c.surfaceAlt, 'muted-foreground': c.textMuted,
    accent: c.primarySubtle, 'accent-foreground': c.text, border: c.border, input: c.borderStrong, ring: focus,
    destructive: c.danger, 'destructive-foreground': c.background,
  };
  return { ...roles, ...Object.fromEntries(Object.entries(hslRoles).map(([key, color]) => [`--${key}`, hexToHsl(color)])) };
}
