import { useCallback, useEffect, useState } from 'react';

const STORAGE_KEY = 'sidebar:collapsed';

const readPersisted = (): boolean => {
  if (typeof window === 'undefined') return false;
  try {
    return window.localStorage.getItem(STORAGE_KEY) === 'true';
  } catch {
    return false;
  }
};

const writePersisted = (value: boolean) => {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.setItem(STORAGE_KEY, String(value));
  } catch {
    // ignore quota/denial errors
  }
};

export default function useSidebarCollapse() {
  // Start uncollapsed to match SSR; hydrate from localStorage on mount.
  const [collapsed, setCollapsedState] = useState<boolean>(false);

  useEffect(() => {
    setCollapsedState(readPersisted());
  }, []);

  const setCollapsed = useCallback((value: boolean) => {
    setCollapsedState(value);
    writePersisted(value);
  }, []);

  const toggle = useCallback(() => {
    setCollapsedState((prev) => {
      const next = !prev;
      writePersisted(next);
      return next;
    });
  }, []);

  return { collapsed, setCollapsed, toggle };
}
