import {
  createContext,
  ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react';
import { useRouter } from 'next/router';
import { gql, useApolloClient, useMutation, useQuery } from '@apollo/client';
import {
  getActiveModelSetId,
  setActiveModelSetId as persistActive,
} from '@/utils/auth';
import { useAuth } from '@/contexts/AuthContext';

export interface ModelSetSummary {
  id: number;
  displayName: string;
  catalog?: string | null;
  schema?: string | null;
  language?: string | null;
  dataSource?: {
    id: number;
    displayName: string;
    type: string;
  } | null;
}

// Mirrors Permission in apollo/server/utils/requestScope.ts.
export type AccessPermission = 'view' | 'ask' | 'analyze' | 'model' | 'admin';

interface ModelSetContextValue {
  modelSets: ModelSetSummary[];
  active: ModelSetSummary | null;
  loading: boolean;
  refresh: () => Promise<void>;
  setActive: (id: number) => Promise<void>;
  // Role on the active ModelSet (null = none / anonymous mode).
  roleName: string | null;
  // False until the user's permissions for the active ModelSet are known.
  accessLoaded: boolean;
  // Whether the user holds `permission` on the active ModelSet. The server
  // enforces the same rules; this only hides what the user can't use.
  can: (permission: AccessPermission) => boolean;
}

const ModelSetContext = createContext<ModelSetContextValue | null>(null);

const LIST_MODEL_SETS = gql`
  query ListModelSets {
    listModelSets {
      id
      displayName
      catalog
      schema
      language
      dataSource {
        id
        displayName
        type
      }
    }
  }
`;

const MY_ACCESS = gql`
  query MyAccess {
    myAccess {
      modelSetId
      roleName
      permissions
    }
  }
`;

const SET_ACTIVE = gql`
  mutation SetActiveModelSet($id: Int!) {
    setActiveModelSet(id: $id) {
      id
      displayName
    }
  }
`;

export function ModelSetProvider({ children }: { children: ReactNode }) {
  const client = useApolloClient();
  const router = useRouter();
  const [activeId, setActiveId] = useState<number | null>(
    getActiveModelSetId(),
  );

  const { user, authRequired } = useAuth();

  const { data, loading, refetch } = useQuery(LIST_MODEL_SETS, {
    fetchPolicy: 'cache-and-network',
    skip: authRequired && !user,
  });

  const [setActiveMutation] = useMutation(SET_ACTIVE);

  const accessQuery = useQuery(MY_ACCESS, {
    fetchPolicy: 'cache-and-network',
    skip: !authRequired || !user,
  });
  // Re-read permissions whenever the active ModelSet changes (the request
  // header carries the active id, so the server answers for that ModelSet).
  useEffect(() => {
    if (authRequired && user && activeId !== null) accessQuery.refetch();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeId, authRequired, user?.id]);
  const access = accessQuery.data?.myAccess as
    | { roleName: string | null; permissions: string[] }
    | undefined;
  const permissionSet = useMemo(
    () => new Set<string>(access?.permissions ?? []),
    [access],
  );
  const can = useCallback(
    (permission: AccessPermission) =>
      !authRequired || permissionSet.has(permission),
    [authRequired, permissionSet],
  );
  const accessLoaded = !authRequired || !!access;
  const roleName = access?.roleName ?? null;

  const modelSets: ModelSetSummary[] = data?.listModelSets ?? [];

  // Initial active selection: stored value > server-suggested first entry.
  useEffect(() => {
    if (activeId === null && modelSets.length > 0) {
      const next = modelSets[0].id;
      setActiveId(next);
      persistActive(next);
    }
  }, [activeId, modelSets]);

  // Keep the account's last-active ModelSet in step with this browser's
  // choice, so server routes that only see the session cookie resolve the
  // same ModelSet (and role).
  useEffect(() => {
    if (!authRequired || !user || activeId === null) return;
    if (user.lastActiveProjectId === activeId) return;
    if (!modelSets.some((m) => m.id === activeId)) return;
    setActiveMutation({ variables: { id: activeId } }).catch(() => {
      // best-effort; requests also carry the id explicitly
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [authRequired, user?.id, user?.lastActiveProjectId, activeId, modelSets]);

  const active = useMemo(
    () => modelSets.find((m) => m.id === activeId) ?? null,
    [modelSets, activeId],
  );

  const setActive = useCallback(
    async (id: number) => {
      setActiveId(id);
      persistActive(id);
      try {
        await setActiveMutation({ variables: { id } });
      } catch {
        // server-side persistence is best-effort; client is the source of truth
      }
      await client.resetStore();
      // The current route may reference an entity (thread, model detail, etc.)
      // that belongs to the OLD ModelSet. Bounce to the relevant index page so
      // we don't render stale data — particularly the chat/thread page, where
      // the recommended-questions empty state is the right "fresh start".
      const path = router.pathname;
      if (path.startsWith('/home/')) {
        router.replace('/home');
      } else if (path.startsWith('/modeling/')) {
        router.replace('/modeling');
      } else if (path.startsWith('/knowledge/')) {
        router.replace('/knowledge');
      } else if (path.startsWith('/api-management/')) {
        router.replace('/api-management');
      }
    },
    [setActiveMutation, client, router],
  );

  const refresh = useCallback(async () => {
    await refetch();
  }, [refetch]);

  const value = useMemo<ModelSetContextValue>(
    () => ({
      modelSets,
      active,
      loading,
      refresh,
      setActive,
      roleName,
      accessLoaded,
      can,
    }),
    [
      modelSets,
      active,
      loading,
      refresh,
      setActive,
      roleName,
      accessLoaded,
      can,
    ],
  );

  return (
    <ModelSetContext.Provider value={value}>
      {children}
    </ModelSetContext.Provider>
  );
}

/** Permissions of the signed-in user on the active ModelSet. */
export function useAccess() {
  const { can, roleName, accessLoaded } = useModelSet();
  return { can, roleName, accessLoaded };
}

export function useModelSet(): ModelSetContextValue {
  const ctx = useContext(ModelSetContext);
  if (!ctx) throw new Error('useModelSet must be used within ModelSetProvider');
  return ctx;
}
