import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react';
import {
  DEFAULT_MODE,
  DEFAULT_PRESET_ID,
  getPreset,
  ThemeMode,
  ThemePreset,
  ThemePresetId,
} from '@/constants/themePresets';

const PRESET_STORAGE_KEY = 'theme:preset';
const MODE_STORAGE_KEY = 'theme:mode';

/** Must match the key name used by the inline FOUC script in _document.tsx. */
export { PRESET_STORAGE_KEY, MODE_STORAGE_KEY };

type EffectiveMode = 'light' | 'dark';

interface AppThemeContextValue {
  preset: ThemePreset;
  mode: ThemeMode;
  effectiveMode: EffectiveMode;
  setPreset: (id: ThemePresetId) => void;
  setMode: (mode: ThemeMode) => void;
}

const AppThemeContext = createContext<AppThemeContextValue | null>(null);

const readPresetFromStorage = (): ThemePresetId => {
  if (typeof window === 'undefined') return DEFAULT_PRESET_ID;
  try {
    const stored = window.localStorage.getItem(PRESET_STORAGE_KEY);
    return (stored as ThemePresetId) || DEFAULT_PRESET_ID;
  } catch {
    return DEFAULT_PRESET_ID;
  }
};

const readModeFromStorage = (): ThemeMode => {
  if (typeof window === 'undefined') return DEFAULT_MODE;
  try {
    const stored = window.localStorage.getItem(MODE_STORAGE_KEY);
    if (stored === 'light' || stored === 'dark' || stored === 'system') {
      return stored;
    }
    return DEFAULT_MODE;
  } catch {
    return DEFAULT_MODE;
  }
};

const resolveEffectiveMode = (mode: ThemeMode): EffectiveMode => {
  if (mode === 'light' || mode === 'dark') return mode;
  if (typeof window === 'undefined') return 'light';
  try {
    return window.matchMedia('(prefers-color-scheme: dark)').matches
      ? 'dark'
      : 'light';
  } catch {
    return 'light';
  }
};

const applyHtmlAttributes = (
  presetId: ThemePresetId,
  effectiveMode: EffectiveMode,
) => {
  if (typeof document === 'undefined') return;
  document.documentElement.setAttribute('data-theme-preset', presetId);
  document.documentElement.setAttribute('data-theme', effectiveMode);
};

interface ProviderProps {
  children: React.ReactNode;
}

export function AppThemeProvider({ children }: ProviderProps) {
  // Start with defaults so SSR output matches; hydrate from storage on mount.
  const [presetId, setPresetId] = useState<ThemePresetId>(DEFAULT_PRESET_ID);
  const [mode, setModeState] = useState<ThemeMode>(DEFAULT_MODE);
  const [effectiveMode, setEffectiveMode] = useState<EffectiveMode>('light');

  // Hydrate from localStorage on mount.
  useEffect(() => {
    const stored = readPresetFromStorage();
    const storedMode = readModeFromStorage();
    setPresetId(stored);
    setModeState(storedMode);
    setEffectiveMode(resolveEffectiveMode(storedMode));
  }, []);

  // Track OS-level dark-mode changes whenever `mode === 'system'`.
  useEffect(() => {
    if (mode !== 'system' || typeof window === 'undefined') return;
    let mql: MediaQueryList;
    try {
      mql = window.matchMedia('(prefers-color-scheme: dark)');
    } catch {
      return;
    }
    const handler = (e: MediaQueryListEvent) => {
      setEffectiveMode(e.matches ? 'dark' : 'light');
    };
    mql.addEventListener('change', handler);
    return () => mql.removeEventListener('change', handler);
  }, [mode]);

  // Sync html attributes whenever effective theme changes.
  useEffect(() => {
    applyHtmlAttributes(presetId, effectiveMode);
  }, [presetId, effectiveMode]);

  const setPreset = useCallback((id: ThemePresetId) => {
    setPresetId(id);
    try {
      window.localStorage.setItem(PRESET_STORAGE_KEY, id);
    } catch {
      /* ignore quota/denial */
    }
  }, []);

  const setMode = useCallback((next: ThemeMode) => {
    setModeState(next);
    setEffectiveMode(resolveEffectiveMode(next));
    try {
      window.localStorage.setItem(MODE_STORAGE_KEY, next);
    } catch {
      /* ignore */
    }
  }, []);

  const value = useMemo<AppThemeContextValue>(
    () => ({
      preset: getPreset(presetId),
      mode,
      effectiveMode,
      setPreset,
      setMode,
    }),
    [presetId, mode, effectiveMode, setPreset, setMode],
  );

  return (
    <AppThemeContext.Provider value={value}>
      {children}
    </AppThemeContext.Provider>
  );
}

export function useAppTheme(): AppThemeContextValue {
  const ctx = useContext(AppThemeContext);
  if (!ctx) {
    throw new Error('useAppTheme must be used within AppThemeProvider');
  }
  return ctx;
}
