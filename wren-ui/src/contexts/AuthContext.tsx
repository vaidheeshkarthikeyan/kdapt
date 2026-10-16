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
  getStoredTokenExpiry,
  isAuthRequired,
  redirectToLogin,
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

export interface AuthProviderOption {
  id: string; // local | microsoft | google
  name: string;
}

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  authRequired: boolean;
  // Sign-in methods enabled in kdapt-auth (AUTH_PROVIDERS); null = loading.
  providers: AuthProviderOption[] | null;
  completeSso: (accessToken: string, expiresAt: string) => Promise<AuthUser>;
  login: (email: string, password: string) => Promise<AuthUser>;
  signup: (
    email: string,
    password: string,
    fullName?: string,
  ) => Promise<AuthUser>;
  logout: () => Promise<void>;
  changePassword: (
    currentPassword: string,
    newPassword: string,
  ) => Promise<void>;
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

const CHANGE_PASSWORD_MUTATION = gql`
  mutation AuthChangePassword($data: ChangePasswordInput!) {
    changePassword(data: $data)
  }
`;

export function AuthProvider({ children }: { children: ReactNode }) {
  const authRequired = isAuthRequired();
  const client = useApolloClient();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState<boolean>(authRequired);
  const [providers, setProviders] = useState<AuthProviderOption[] | null>(null);

  useEffect(() => {
    if (!authRequired) return;
    fetch('/api/auth/providers')
      .then((res) => res.json())
      .then((data) => setProviders(data?.providers ?? []))
      .catch(() => setProviders([{ id: 'local', name: 'Email and password' }]));
  }, [authRequired]);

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
  const [changePasswordMutation] = useMutation(CHANGE_PASSWORD_MUTATION);

  // Tokens are not refreshed: when the stored token expires, send the user
  // back to the login page instead of letting requests fail one by one.
  useEffect(() => {
    if (!authRequired || !user) return;
    const expiresAt = getStoredTokenExpiry();
    if (expiresAt === null) return;
    // setTimeout overflows above ~24.8 days; tokens are far shorter.
    const delay = Math.min(Math.max(expiresAt - Date.now(), 0), 2 ** 31 - 1);
    const timer = setTimeout(() => {
      setUser(null);
      redirectToLogin();
    }, delay);
    return () => clearTimeout(timer);
  }, [authRequired, user]);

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

  // Single sign-on: the callback route hands the session token to the login
  // page (URL fragment); store it and load the user like a password login.
  const completeSso = useCallback(
    async (accessToken: string, expiresAt: string): Promise<AuthUser> => {
      setStoredToken(accessToken, expiresAt);
      const { data } = await client.query({
        query: ME_QUERY,
        fetchPolicy: 'network-only',
      });
      if (!data?.me) {
        clearStoredToken();
        throw new Error('Sign-in failed — please try again');
      }
      setUser(data.me);
      await client.resetStore();
      return data.me;
    },
    [client],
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

  const changePassword = useCallback(
    async (currentPassword: string, newPassword: string) => {
      await changePasswordMutation({
        variables: { data: { currentPassword, newPassword } },
      });
    },
    [changePasswordMutation],
  );

  const refresh = useCallback(async () => {
    await meQuery.refetch();
  }, [meQuery]);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      loading,
      authRequired,
      providers,
      completeSso,
      login,
      signup,
      logout,
      changePassword,
      refresh,
    }),
    [
      user,
      loading,
      authRequired,
      providers,
      completeSso,
      login,
      signup,
      logout,
      changePassword,
      refresh,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
