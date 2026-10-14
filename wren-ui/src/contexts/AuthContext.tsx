import {
  createContext,
  ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react';
import { gql, useApolloClient, useMutation, useQuery } from '@apollo/client';
import {
  clearStoredToken,
  getStoredToken,
  isAuthRequired,
  setStoredToken,
} from '@/utils/auth';

export interface AuthUser {
  id: number;
  externalId: string;
  email: string;
  fullName?: string | null;
  isAdmin: boolean;
  status: string;
  lastActiveProjectId?: number | null;
}

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  authRequired: boolean;
  login: (email: string, password: string) => Promise<AuthUser>;
  signup: (
    email: string,
    password: string,
    fullName?: string,
  ) => Promise<AuthUser>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

const ME_QUERY = gql`
  query AuthMe {
    me {
      id
      externalId
      email
      fullName
      isAdmin
      status
      lastActiveProjectId
    }
  }
`;

const LOGIN_MUTATION = gql`
  mutation AuthLogin($data: AuthLoginInput!) {
    login(data: $data) {
      accessToken
      expiresAt
      user {
        id
        externalId
        email
        fullName
        isAdmin
        status
        lastActiveProjectId
      }
    }
  }
`;

const SIGNUP_MUTATION = gql`
  mutation AuthSignup($data: AuthSignupInput!) {
    signup(data: $data) {
      id
      externalId
      email
      fullName
      isAdmin
      status
    }
  }
`;

const LOGOUT_MUTATION = gql`
  mutation AuthLogout {
    logout
  }
`;

export function AuthProvider({ children }: { children: ReactNode }) {
  const authRequired = isAuthRequired();
  const client = useApolloClient();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState<boolean>(authRequired);

  const meQuery = useQuery(ME_QUERY, {
    skip: !authRequired || !getStoredToken(),
    fetchPolicy: 'network-only',
    onCompleted: (data) => {
      setUser(data?.me ?? null);
      setLoading(false);
    },
    onError: () => {
      setUser(null);
      setLoading(false);
    },
  });

  useEffect(() => {
    if (!authRequired) {
      setLoading(false);
      return;
    }
    if (!getStoredToken()) {
      setLoading(false);
    }
  }, [authRequired]);

  const [loginMutation] = useMutation(LOGIN_MUTATION);
  const [signupMutation] = useMutation(SIGNUP_MUTATION);
  const [logoutMutation] = useMutation(LOGOUT_MUTATION);

  const login = useCallback(
    async (email: string, password: string): Promise<AuthUser> => {
      const { data } = await loginMutation({
        variables: { data: { email, password } },
      });
      const result = data?.login;
      if (!result) throw new Error('Login failed');
      setStoredToken(result.accessToken, result.expiresAt);
      setUser(result.user);
      // Reset Apollo cache so subsequent queries pick up the new auth context
      // (and any per-user filtering on the server).
      await client.resetStore();
      return result.user;
    },
    [loginMutation, client],
  );

  const signup = useCallback(
    async (
      email: string,
      password: string,
      fullName?: string,
    ): Promise<AuthUser> => {
      const { data } = await signupMutation({
        variables: { data: { email, password, fullName } },
      });
      return data?.signup;
    },
    [signupMutation],
  );

  const logout = useCallback(async () => {
    try {
      await logoutMutation();
    } catch {
      // best-effort — clear local token regardless
    }
    clearStoredToken();
    setUser(null);
    await client.resetStore();
  }, [logoutMutation, client]);

  const refresh = useCallback(async () => {
    await meQuery.refetch();
  }, [meQuery]);

  const value = useMemo<AuthContextValue>(
    () => ({ user, loading, authRequired, login, signup, logout, refresh }),
    [user, loading, authRequired, login, signup, logout, refresh],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
