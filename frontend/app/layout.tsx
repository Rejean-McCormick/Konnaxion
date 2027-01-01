// FILE: frontend/app/layout.tsx
// app/layout.tsx
import type { Metadata } from 'next';

import '@/styles/tailwind.css';
import '@/design/facet/dist/tokens.css';
import '@/design/facet/components/facet-workspace.css';
import '@/design/facet/components/facet-shared.css';
import '@/design/facet/adapters/react/facet-tailwind-compat.css';
import '@/styles/theme-profiles.css';
import './renderops-v11.css';
import './renderops-v12.css';
import { LanguageProvider } from '@/context/LanguageContext';
import { ThemeProvider } from '@/context/ThemeContext';
import { WorldProvider } from '@/context/WorldContext';
import { LANGUAGE_LOCALES } from '@/i18n/config';
import { getServerLanguage } from '@/i18n/server';
import Accessibility from '@/shared/Accessibility';
import AppFreshnessProvider from '@/shared/AppFreshnessProvider';
import QueryProvider from '@/shared/QueryProvider';

import '../src/dayjs-setup';

export const metadata: Metadata = {
  title: 'Konnaxion',
  description:
    'Konnaxion · EkoH, ethiKos, keenKonnect, KonnectED, Kreative – orchestration and collaboration suites.',
  icons: {
    icon: '/LogoK.svg',
    shortcut: '/LogoK.svg',
  },
};

export default async function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const language = await getServerLanguage();

  return (
    <html lang={LANGUAGE_LOCALES[language]} className="koa-facet-workspace" suppressHydrationWarning>
      <body className="min-h-screen antialiased">
        <AppFreshnessProvider>
          <LanguageProvider initialLanguage={language}>
            <Accessibility />
            <ThemeProvider>
              <WorldProvider>
                <QueryProvider>{children}</QueryProvider>
              </WorldProvider>
            </ThemeProvider>
          </LanguageProvider>
        </AppFreshnessProvider>
      </body>
    </html>
  );
}
