'use client';

import {
  LoginOutlined,
  LogoutOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
  UserOutlined,
} from '@ant-design/icons';
import type { MenuProps } from 'antd';
import { Breadcrumb, Dropdown, Layout } from 'antd';
import Link from 'next/link';
import Image from 'next/image';
import { useRouter } from 'next/navigation';
import { useCallback, useEffect, useMemo, useState } from 'react';
import styled from 'styled-components';

import api from '@/api';
import LanguageToggle from '@/components/LanguageToggle';
import ThemeSwitcher from '@/components/ThemeSwitcher';
import WorldSwitcher from '@/components/worlds/WorldSwitcher';
import { useLanguage } from '@/context/LanguageContext';
import { useWorld } from '@/context/WorldContext';
import { GlobalSearchBar } from '@/global/components';
import {
  DEFAULT_ENTRY,
  isSuiteKey,
  SUITE_LABELS,
} from '@/routes/suites';
import type { Route } from '@/routes/types';
import ActiveHeaderWidget from '@/widgets/header/ActiveHeaderWidget';

const { Header } = Layout;

const ResponsiveHeader = styled(Header)`
  && {
    position: sticky;
    top: 0;
    z-index: 100;
    height: auto;
    padding: 0;
    line-height: normal;
    container-type: inline-size;
    background: var(--ant-color-bg-container);
    box-shadow: none;
    border-bottom: 1px solid var(--koa-line);
  }
`;

const RAW_API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? '';
const BACKEND_ROOT =
  RAW_API_BASE.replace(/\/+$/, '').replace(/\/api$/, '') || '';

function backendUrl(path: string): string {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  return BACKEND_ROOT ? `${BACKEND_ROOT}${normalizedPath}` : normalizedPath;
}

const NavBar = styled.div`
  display: flex;
  align-items: center;
  min-height: 64px;
  padding: 8px 16px;
  flex-wrap: wrap;
  gap: 12px;
  min-width: 0;

  @container (max-width: 820px) {
    padding: 8px;
    gap: 8px;
  }
`;

const MobileMark = styled.span`
  display: none;
  @media (max-width: 575.98px) {
    display: inline-flex;
    align-items: center;
    line-height: normal;
  }
`;

const NavigationToggle = styled.button`
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: 0 0 36px;
  width: 36px;
  height: 36px;
  border: 1px solid var(--koa-control-line);
  border-radius: var(--koa-facet-control-radius);
  background: var(--koa-surface);
  color: var(--koa-text);
  cursor: pointer;

  &:hover { background: var(--koa-raised); }
  &:focus-visible { outline: 2px solid var(--koa-focus); outline-offset: 2px; }
`;

const Crumb = styled(Breadcrumb)`
  margin-left: 4px;
  color: var(--ant-color-text);
  max-width: min(22vw, 300px);
  min-width: 0;
  overflow: hidden;
  white-space: nowrap;

  .ant-breadcrumb-link,
  .ant-breadcrumb-separator {
    color: var(--ant-color-text-secondary);
    font-size: 13px;
  }

  @media (max-width: 1050px) {
    max-width: 180px;
  }

  @container (max-width: 820px) {
    display: none;
  }
`;

const WorldSlot = styled.div`
  flex: 0 1 auto;
  max-width: 100%;
  flex-wrap: wrap;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 8px;

  @container (max-width: 820px) {
    flex: 1 1 200px;
  }
`;

const HeaderBlock = styled.button`
  padding: 0 12px;
  height: 32px;
  display: flex;
  align-items: center;
  border-radius: 999px;
  border: 1px solid var(--ant-color-border);
  background: var(--ant-color-bg-elevated);
  cursor: pointer;
  font-size: 13px;
  color: var(--ant-color-text);
  transition:
    background 0.3s ease,
    box-shadow 0.3s ease;

  &:hover {
    background: var(--ant-color-fill-secondary);
    box-shadow: 0 0 0 1px var(--ant-color-border-secondary);
  }

  gap: 6px;
  min-width: 0;
  flex: 0 0 auto;
  &:focus-visible { outline: 2px solid var(--koa-focus); outline-offset: 2px; }

  .k-account-name {
    max-width: 20ch;
    overflow: hidden;
    white-space: nowrap;
    text-overflow: ellipsis;
  }

  @container (max-width: 720px) {
    padding: 0 9px;

    .k-account-name {
      display: none;
    }
  }
`;

const CenterRegion = styled.div`
  display: flex;
  align-items: center;
  flex: 1 1 300px;
  min-width: min(100%, 300px);
  gap: 12px;

  @container (max-width: 1180px) {
    flex: 1 1 200px;
    min-width: min(100%, 200px);
  }
`;

const SearchWrapper = styled.div`
  flex: 1;
  min-width: 0;
  display: flex;
  justify-content: center;

`;

const HeaderActions = styled.div`
  display: flex;
  gap: 8px;
  align-items: center;
  margin-left: auto;
  min-width: 0;
  max-width: 100%;
  flex: 0 1 auto;

  .k-theme-switcher { min-width: 0; max-width: 100%; }
  .k-theme-label { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
`;

const WidgetSlot = styled.div`
  flex: 0 0 auto;
  width: 14ch;
  max-width: 14ch;
  min-width: 14ch;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-left: 4px;
  font-size: 12px;
  color: var(--ant-color-text-secondary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;

  @container (max-width: 1180px) {
    display: none;
  }
`;

type CurrentUser = {
  username: string;
  name: string | null;
};

type AccountMenuClickEvent = Parameters<NonNullable<MenuProps['onClick']>>[0];

function pathMatches(routePath: string, currentPath: string): boolean {
  if (routePath === '/') return currentPath === '/';
  return currentPath === routePath || currentPath.startsWith(`${routePath}/`);
}

function leafScore(routes: Route[]): number {
  for (let index = routes.length - 1; index >= 0; index -= 1) {
    const path = routes[index]?.path;
    if (path) return path.length;
  }
  return -1;
}

/** Pick the most specific matching route, including nested section context. */
function trail(routes: Route[], currentPath: string): Route[] {
  let best: Route[] = [];
  let bestScore = -1;

  for (const route of routes) {
    if (route.views?.length) {
      const subTrail = trail(route.views, currentPath);
      if (subTrail.length) {
        const candidate = [route, ...subTrail];
        const score = leafScore(candidate);
        if (score > bestScore) {
          best = candidate;
          bestScore = score;
        }
      }
    }

    if (route.path && pathMatches(route.path, currentPath)) {
      const score = route.path.length;
      if (score > bestScore) {
        best = [route];
        bestScore = score;
      }
    }
  }

  return best;
}

function normalizeBreadcrumbPath(path?: string): string | undefined {
  if (!path) return undefined;
  return path === '/' ? '/' : path.replace(/\/+$/, '');
}

interface Props {
  collapsed: boolean;
  navigationExpanded?: boolean;
  handleToggle: () => void;
  routes?: Route[];
  selectedSidebar?: string;
}

export default function HeaderBar({
  collapsed,
  navigationExpanded = !collapsed,
  handleToggle,
  routes = [],
  selectedSidebar = '',
}: Props) {
  const router = useRouter();
  const { t, language } = useLanguage();
  const { appPath, href } = useWorld();
  const [logoUnavailable, setLogoUnavailable] = useState(false);

  const [currentUser, setCurrentUser] = useState<CurrentUser | null>(null);
  const [loadingUser, setLoadingUser] = useState(true);

  useEffect(() => {
    let canceled = false;

    const load = async () => {
      try {
        const data = await api.get<CurrentUser>('users/me/');
        if (!canceled) setCurrentUser(data);
      } catch {
        if (!canceled) setCurrentUser(null);
      } finally {
        if (!canceled) setLoadingUser(false);
      }
    };

    void load();
    return () => {
      canceled = true;
    };
  }, []);

  const accountMenuItems = useMemo<MenuProps['items']>(() => {
    if (currentUser) {
      return [
        { key: 'profile', icon: <UserOutlined />, label: t('header.myProfile') },
        { type: 'divider' as const },
        { key: 'logout', icon: <LogoutOutlined />, label: t('header.signOut') },
      ];
    }

    return [{ key: 'signin', icon: <LoginOutlined />, label: t('header.signIn') }];
  }, [currentUser, t]);

  const handleAccountMenuClick: MenuProps['onClick'] = useCallback(
    ({ key }: AccountMenuClickEvent) => {
      if (key === 'profile') {
        router.push(href('/reputation?sidebar=ethikos'));
        return;
      }

      if (key === 'logout') {
        window.location.href = backendUrl('/accounts/logout/');
        return;
      }

      if (key === 'signin') {
        window.location.href = backendUrl('/accounts/login/');
      }
    },
    [href, router],
  );

  const breadcrumbItems = useMemo(() => {
    const branch = trail(routes, appPath);
    const normalizedSidebar = selectedSidebar.toLowerCase();
    const suite = isSuiteKey(normalizedSidebar) ? normalizedSidebar : null;

    const root: Route = {
      name: suite ? SUITE_LABELS[suite] : t('common.home'),
      path: suite ? DEFAULT_ENTRY[suite] : '/',
    };

    const crumbs = branch.length ? [root, ...branch] : [root];
    const dedupedCrumbs = crumbs.filter((crumb, index, items) => {
      const path = normalizeBreadcrumbPath(crumb.path);
      if (!path) return true;

      return !items
        .slice(index + 1)
        .some(
          (candidate) => normalizeBreadcrumbPath(candidate.path) === path,
        );
    });

    return dedupedCrumbs.map((crumb) => ({
      key: crumb.path ?? crumb.name,
      title: crumb.path ? (
        <Link
          href={{
            pathname: href(crumb.path),
            query: suite ? { sidebar: suite } : undefined,
          }}
          style={{ color: 'var(--ant-color-text)' }}
        >
          {crumb.labelKey
            ? t(crumb.labelKey, undefined, crumb.name)
            : crumb.name}
        </Link>
      ) : (
        <span style={{ color: 'var(--ant-color-text)' }}>
          {crumb.labelKey
            ? t(crumb.labelKey, undefined, crumb.name)
            : crumb.name}
        </span>
      ),
    }));
  }, [routes, appPath, selectedSidebar, href, t]);

  const displayName = useMemo(
    () =>
      (currentUser?.name && currentUser.name.trim()) ||
      currentUser?.username ||
      t('common.account'),
    [currentUser, t],
  );

  return (
    <ResponsiveHeader className="facet-workspace-topbar">
      <NavBar>
        <MobileMark>
          <a href="http://127.0.0.1:47653/" target="_blank" rel="noopener noreferrer" aria-label={language === 'fr' ? 'Ouvrir Wormhole' : 'Open Wormhole'} title={language === 'fr' ? 'Ouvrir Wormhole' : 'Open Wormhole'}>
            {logoUnavailable ? <strong>kOA</strong> : (
              <Image src="/LogoK.svg" width={38} height={32} style={{ objectFit: 'contain' }} alt="kOA" onError={() => setLogoUnavailable(true)} />
            )}
          </a>
        </MobileMark>
        <NavigationToggle
          type="button"
          data-testid="navigation-toggle"
          aria-label={t('header.toggleNavigation')}
          aria-expanded={navigationExpanded}
          onClick={handleToggle}
        >
          {!navigationExpanded ? (
            <MenuUnfoldOutlined
              style={{ fontSize: 20, color: 'var(--ant-color-text)' }}
            />
          ) : (
            <MenuFoldOutlined
              style={{ fontSize: 20, color: 'var(--ant-color-text)' }}
            />
          )}
        </NavigationToggle>

        <Crumb items={breadcrumbItems} />

        <WorldSlot>
          <WorldSwitcher />
          <LanguageToggle />
        </WorldSlot>

        <CenterRegion>
          <SearchWrapper>
            <GlobalSearchBar />
          </SearchWrapper>
          <WidgetSlot aria-label={t('header.widgetAria')}>
            <ActiveHeaderWidget />
          </WidgetSlot>
        </CenterRegion>

        <HeaderActions>
          <ThemeSwitcher />
          <Dropdown
            placement="bottomRight"
            trigger={['click']}
            menu={{ items: accountMenuItems, onClick: handleAccountMenuClick }}
          >
            <HeaderBlock type="button" aria-labelledby="kx-account-caption kx-account-name" aria-haspopup="menu">
              <UserOutlined
                aria-hidden="true"
                style={{ color: 'var(--ant-color-text)' }}
              />
              <span id="kx-account-caption" className="sr-only">{t('common.account')}</span>
              <span id="kx-account-name" className="k-account-name">
                {loadingUser ? t('common.loading') : displayName}
              </span>
            </HeaderBlock>
          </Dropdown>
        </HeaderActions>
      </NavBar>
    </ResponsiveHeader>
  );
}
