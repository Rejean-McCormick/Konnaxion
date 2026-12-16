'use client';

import { Button, Dropdown } from 'antd';
import type { MenuProps } from 'antd';
import React from 'react';
import { useLanguage } from '@/context/LanguageContext';
import { useTheme } from '@/context/ThemeContext';
import { allThemes, themeById } from '@/theme';
import type { ThemeId } from '@/theme/types';

const ThemeSwitcher: React.FC = () => {
  const { t } = useLanguage();
  const { token, themeType, setThemeType } = useTheme();
  const items: MenuProps['items'] = allThemes.map(profile => ({
    key: profile.id,
    label: <span className="konnaxion-theme-option">
      <span aria-hidden="true" className="konnaxion-theme-swatch" style={{ background: profile.colors.surface, borderColor: profile.colors.borderStrong }}>
        <span style={{ background: profile.colors.primary }} />
      </span>
      {profile.label}
    </span>,
  }));
  return (
    <Dropdown trigger={['click']} menu={{ items, selectable: true, selectedKeys: [themeType], onClick: ({ key }) => {
      if (Object.prototype.hasOwnProperty.call(themeById, key)) setThemeType(key as ThemeId);
    } }}>
      <Button className="k-theme-switcher" aria-label={`${t('theme.change')}: ${token.label ?? t('theme.fallbackLabel')}`} aria-haspopup="menu">
        <span aria-hidden="true">{token.icon}</span><span className="k-theme-label">{token.label ?? t('theme.fallbackLabel')}</span>
      </Button>
    </Dropdown>
  );
};
export default ThemeSwitcher;
