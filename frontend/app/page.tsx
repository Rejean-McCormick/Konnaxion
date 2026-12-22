// FILE: frontend/app/page.tsx
import type { Metadata } from 'next';
import { cookies } from 'next/headers';
import Image from 'next/image';
import ThemeSwitcher from '@/components/ThemeSwitcher';

import { getServerI18n } from '@/i18n/server';

export async function generateMetadata(): Promise<Metadata> {
  const { t } = await getServerI18n();
  return {
    title: t('home.metadataTitle'),
    description: t('home.metadataDescription'),
  };
}

type SuiteKey = 'ekoh' | 'ethikos' | 'keenkonnect' | 'konnected' | 'kreative';

// Home URL for each module (with sidebar param)
const HOME_BY_SUITE: Record<SuiteKey, string> = {
  ekoh: '/ekoh/dashboard?sidebar=ekoh',
  ethikos: '/ethikos/insights?sidebar=ethikos',
  keenkonnect: '/keenkonnect/dashboard?sidebar=keenkonnect',
  konnected: '/konnected/dashboard?sidebar=konnected',
  kreative: '/kreative/dashboard?sidebar=kreative',
};

// Display label for each module (brand casing)
const SUITE_LABEL: Record<SuiteKey, string> = {
  ekoh: 'EkoH',
  ethikos: 'ethiKos',
  keenkonnect: 'keenKonnect',
  konnected: 'KonnectED',
  kreative: 'Kreative',
};

// Cookie name storing preferred home suite
const HOME_SUITE_COOKIE = 'konnaxion.homeSuite';

// Normalize cookie value
function normalizeSuite(raw: string | undefined | null): SuiteKey {
  const value = (raw ?? '').toLowerCase();

  if (
    value === 'ekoh' ||
    value === 'ethikos' ||
    value === 'keenkonnect' ||
    value === 'konnected' ||
    value === 'kreative'
  ) {
    return value;
  }

  return 'ekoh';
}

function normalizeOptionalBase(value: string | undefined | null): string {
  return (value ?? '').trim().replace(/\/+$/, '');
}

function backendRootFromEnv(): string {
  const explicitBackendBase = normalizeOptionalBase(
    process.env.NEXT_PUBLIC_BACKEND_BASE,
  );

  if (explicitBackendBase) {
    return explicitBackendBase;
  }

  const apiBase = normalizeOptionalBase(
    process.env.NEXT_PUBLIC_API_BASE ?? '/api',
  );

  // Same-origin API path: keep login/signup same-origin too.
  if (!apiBase || apiBase.startsWith('/')) {
    return '';
  }

  // Absolute API URL: strip optional /api suffix to get backend root.
  return apiBase.replace(/\/api$/, '');
}

const BACKEND_ROOT = backendRootFromEnv();

if (process.env.NODE_ENV === 'production') {
  console.log(
    '[Konnaxion] Home page BACKEND_ROOT (prod) =',
    BACKEND_ROOT || '(same-origin)',
  );
}

// Full backend login/signup URLs
const BACKEND_LOGIN_URL = BACKEND_ROOT
  ? `${BACKEND_ROOT}/accounts/login/`
  : '/accounts/login/';

const BACKEND_SIGNUP_URL = BACKEND_ROOT
  ? `${BACKEND_ROOT}/accounts/signup/`
  : '/accounts/signup/';

export default async function Page() {
  const { t, language } = await getServerI18n();
  const store = await cookies();
  const rawPref = store.get(HOME_SUITE_COOKIE)?.value ?? null;

  const suite = normalizeSuite(rawPref);
  const preferredPath = HOME_BY_SUITE[suite];
  const preferredLabel = SUITE_LABEL[suite];

  const suiteIcons: Record<SuiteKey, string> = {
    ekoh: 'M4 17h16 M6 13v4 M12 7v10 M18 10v7',
    ethikos: 'M12 3v17 M5 6h14 M5 6l-3 7h6L5 6 M19 6l-3 7h6l-3-7 M8 20h8',
    keenkonnect: 'M14 5l5 5 M4 20l10-10 M12 7l3-3 5 5-3 3 M4 16l4 4',
    konnected: 'M12 6c-3-3-6-3-9-2v15c3-1 6-1 9 2 3-3 6-3 9-2V4c-3-1-6-1-9 2v15',
    kreative: 'M3 4h18v16H3z M3 16l5-5 4 4 4-4 5 5 M16 8h.01',
  };
  const suites = [
    { key: 'ekoh' as const, title: t('home.ekohTitle'), description: t('home.ekohDescription') },
    { key: 'ethikos' as const, title: t('home.ethikosTitle'), description: t('home.ethikosDescription') },
    { key: 'keenkonnect' as const, title: t('home.keenkonnectTitle'), description: t('home.keenkonnectDescription') },
    { key: 'konnected' as const, title: t('home.konnectedTitle'), description: t('home.konnectedDescription') },
    { key: 'kreative' as const, title: t('home.kreativeTitle'), description: t('home.kreativeDescription') },
  ];

  return (
    <main className="facet-workspace-landing">
      <header className="facet-workspace-welcome">
        <a href="http://127.0.0.1:47653/" target="_blank" rel="noopener noreferrer" aria-label={language === 'fr' ? 'Ouvrir Wormhole' : 'Open Wormhole'} title={language === 'fr' ? 'Ouvrir Wormhole' : 'Open Wormhole'} style={{ display: 'inline-flex' }}><Image src="/LogoK.svg" alt={t('ui.home.konnaxionLogo')} width={48} height={48} priority /></a>
        <h1>{t('home.welcome')}</h1>
        <p>{t('home.tagline')}</p>
        <div className="facet-workspace-actions">
          <ThemeSwitcher />
          <a href={BACKEND_LOGIN_URL} className="facet-workspace-action" data-primary>{t('home.signIn')}</a>
          <a href={BACKEND_SIGNUP_URL} className="facet-workspace-action">{t('home.createAccount')}</a>
          <a href={preferredPath} className="facet-workspace-action">{t('home.preferredSpace', { suite: preferredLabel })}</a>
        </div>
        <small className="facet-workspace-meta">{t('home.signInReturn')} {t('home.switchSpaceHint')}</small>
      </header>
      <section className="facet-workspace-grid" aria-label="Konnaxion">
        {suites.map(({ key, title, description }) => (
          <a key={key} href={HOME_BY_SUITE[key]} className="facet-workspace-tile">
            <span className="facet-workspace-tile-icon" aria-hidden="true"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"><path d={suiteIcons[key]} /></svg></span>
            <h2>{title}</h2>
            <p>{description}</p>
          </a>
        ))}
      </section>
    </main>
  );
}
