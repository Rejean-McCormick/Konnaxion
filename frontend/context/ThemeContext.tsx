// FILE: frontend/context/ThemeContext.tsx
'use client'

import { App as AntdApp, theme as antdTheme, ConfigProvider } from 'antd'
import enUS from 'antd/locale/en_US'
import frFR from 'antd/locale/fr_FR'
import React, {
  createContext,
  type ReactNode,
  useContext,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from 'react'

import { useLanguage } from '@/context/LanguageContext'
import { allThemes, defaultTheme, themeById } from '@/theme'
import { konnaxionThemeConfig, profileCssVariables } from '@/theme/profile'
import type { ThemeColors, ThemeId, Theme as ThemeModel } from '@/theme/types'

/** Theme ids from the registry */
type ThemeType = ThemeId

/** What the rest of the app sees as “tokens” */
type TokenBag = ThemeColors & {
  id: ThemeId
  name: string
  /** UI label used by ThemeSwitcher */
  label: string
  /** Icon/emoji used by ThemeSwitcher */
  icon?: string
  isDark: boolean
  // Convenience fields for CSS vars / layout
  bgMain: string
  bgLight: string
  bgDark: string
  textMain: string
  accent: string
}

/** Custom CSS variables to export on <html> */
const cssVars = ['bgMain', 'bgLight', 'bgDark', 'textMain', 'brand', 'brandText'] as const
type CssVarKey = (typeof cssVars)[number]

/** All known theme keys from the registry */
const THEME_KEYS = Object.keys(themeById) as ThemeType[]
const PROFILE_KEYS = allThemes.map(t => t.id)

interface ThemeContextProps {
  token: Readonly<Partial<TokenBag>>
  themeType: ThemeType
  setThemeType: (t: ThemeType) => void
  cycleTheme: () => void
}

const ThemeContext = createContext<ThemeContextProps | null>(null)

export const useTheme = (): ThemeContextProps => {
  const ctx = useContext(ThemeContext)
  if (!ctx) {
    throw new Error('useTheme must be used inside ThemeProvider')
  }
  return ctx
}

export const ThemeProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const { language } = useLanguage()

  /** Current theme id */
  const [themeType, setThemeType] = useState<ThemeType>(defaultTheme.id)

  const [restored, setRestored] = useState(false)
  const projectedKeys = useRef<string[]>([])

  /** Restore from localStorage on client */
  useLayoutEffect(() => {
    if (typeof window === 'undefined') return
    try {
      const saved = localStorage.getItem('themeType') as ThemeType | null
      if (saved && THEME_KEYS.includes(saved)) {
        setThemeType(saved)
      }
    } catch {
      // Storage unavailable: ignore
    } finally {
      setRestored(true)
    }
  }, [])

  /** Current theme from registry */
  const currentTheme: ThemeModel = useMemo(
    () => themeById[themeType] ?? defaultTheme,
    [themeType],
  )

  const colors: ThemeColors = currentTheme.colors

  /** Palette + meta + convenience fields */
  const tokenBag: TokenBag = useMemo(
    () => ({
      id: currentTheme.id,
      name: currentTheme.name,
      label: currentTheme.label ?? currentTheme.name,
      icon: currentTheme.icon,
      isDark: currentTheme.isDark,
      ...colors,
      bgMain: colors.background,
      bgLight: colors.surface,
      bgDark: colors.backgroundAlt ?? colors.surfaceAlt ?? colors.background,
      textMain: colors.text,
      accent: colors.accent1 ?? colors.primary ?? colors.brand,
    }),
    [
      currentTheme.id,
      currentTheme.name,
      currentTheme.label,
      currentTheme.icon,
      currentTheme.isDark,
      colors,
    ],
  )

  /** Frozen token for consumers (includes id/name/label/icon) */
  const safeToken: Readonly<Partial<TokenBag>> = useMemo(
    () => Object.freeze({ ...tokenBag }),
    [tokenBag],
  )

  /** data-theme + CSS classes + CSS variables on <html> */
  useLayoutEffect(() => {
    if (typeof window === 'undefined') return
    const html = document.documentElement

    // data-theme attribute
    html.setAttribute('data-theme', themeType)
    html.dataset.koaTheme = currentTheme.isDark ? 'dark' : 'light'
    html.classList.toggle('dark', currentTheme.isDark)
    html.style.colorScheme = currentTheme.isDark ? 'dark' : 'light'

    // Normalized classes
    THEME_KEYS.forEach(k => html.classList.remove(`theme-${k}`))
    html.classList.add(`theme-${themeType}`)

    // Remove the previous personal projection before applying the next one.
    projectedKeys.current.forEach(key => html.style.removeProperty(key))
    const projection = profileCssVariables(currentTheme)
    Object.entries(projection).forEach(([key, value]) => html.style.setProperty(key, value))
    projectedKeys.current = Object.keys(projection)

    // Custom CSS variables
    const cssValues: Record<CssVarKey, string | undefined> = {
      bgMain: tokenBag.bgMain,
      bgLight: tokenBag.bgLight,
      bgDark: tokenBag.bgDark,
      textMain: tokenBag.textMain,
      brand: tokenBag.brand,
      brandText: tokenBag.textOnBrand,
    }

    cssVars.forEach(key => {
      const name = `--${key.replace(/[A-Z]/g, m => '-' + m.toLowerCase())}`
      const val = cssValues[key]
      if (val != null) {
        html.style.setProperty(name, String(val))
      } else {
        html.style.removeProperty(name)
      }
    })
  }, [currentTheme, themeType, tokenBag])

  /** Persist only after storage restoration; never overwrite an unread preference. */
  useEffect(() => {
    if (!restored || typeof window === 'undefined') return
    try {
      localStorage.setItem('themeType', themeType)
    } catch {
      // Storage unavailable: ignore
    }
  }, [themeType, restored])

  /** Cycle through themes in THEME_KEYS order */
  const cycleTheme = () => {
    const keys = PROFILE_KEYS
    const idx = keys.indexOf(themeType)
    const next = keys[(idx + 1) % keys.length] ?? defaultTheme.id
    setThemeType(next)
  }

  const facetConfig = useMemo(() => konnaxionThemeConfig(antdTheme, currentTheme), [currentTheme])

  return (
    <ThemeContext.Provider
      value={{ token: safeToken, themeType, setThemeType: t => { if (THEME_KEYS.includes(t)) setThemeType(t) }, cycleTheme }}
    >
      <ConfigProvider
        locale={language === 'fr' ? frFR : enUS}
        componentSize="middle"
        theme={facetConfig}
      >
        <AntdApp>{children}</AntdApp>
      </ConfigProvider>
    </ThemeContext.Provider>
  )
}
