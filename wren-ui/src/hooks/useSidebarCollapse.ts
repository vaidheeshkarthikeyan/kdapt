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

  // Ctrl/Cmd+B toggles the sidebar, except while typing (inputs, the SQL
  // editor, contentEditable), where B must stay a normal keystroke.
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (!(event.ctrlKey || event.metaKey) || event.altKey || event.shiftKey)
        return;
      if (event.key !== 'b' && event.key !== 'B') return;
      const target = event.target as HTMLElement | null;
      if (
        target &&
        (target.isContentEditable ||
          ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName) ||
          target.closest?.('.monaco-editor, .ace_editor, .cm-editor'))
      )
        return;
      event.preventDefault();
      toggle();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [toggle]);

  return { collapsed, setCollapsed, toggle };
}
