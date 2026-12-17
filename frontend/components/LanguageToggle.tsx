'use client';

import AccessibleSegmented from '@/components/AccessibleSegmented';

import { useLanguage } from '@/context/LanguageContext';
import type { Language } from '@/i18n/config';

const OPTIONS: Array<{ label: string; value: Language }> = [
  { label: 'FR', value: 'fr' },
  { label: 'EN', value: 'en' },
];

export default function LanguageToggle() {
  const { language, setLanguage, t } = useLanguage();

  return (
    <span title={t('language.tooltip')} style={{ display: 'inline-flex', flex: '0 0 auto' }}>
      <AccessibleSegmented<Language>
        name="konnaxion-header-language"
        value={language}
        options={OPTIONS}
        label={t('language.switchAria')}
        onChange={setLanguage}
      />
    </span>
  );
}
