import { useEffect } from 'react';
import { AppProps } from 'next/app';
import Head from 'next/head';
import { Inter } from 'next/font/google';
import { App as AntApp, ConfigProvider, Spin, theme } from 'antd';
import posthog from 'posthog-js';
import apolloClient from '@/apollo/client';
import { GlobalConfigProvider } from '@/hooks/useGlobalConfig';
import { PostHogProvider } from 'posthog-js/react';
import { ApolloProvider } from '@apollo/client';
import { defaultIndicator } from '@/components/PageLoading';
import { antdTheme } from '@/styles/antdTheme';
import { AppThemeProvider, useAppTheme } from '@/contexts/AppTheme';
import { AuthProvider } from '@/contexts/AuthContext';
import { ModelSetProvider } from '@/contexts/ModelSetContext';
import RouteGuard from '@/components/auth/RouteGuard';
import 'react-resizable/css/styles.css';
import 'react-grid-layout/css/styles.css';
import 'reactflow/dist/style.css';
import '@antv/s2-react/dist/s2-react.min.css';
import '../styles/index.css';

const inter = Inter({
  subsets: ['latin', 'latin-ext'],
  display: 'swap',
  variable: '--font-inter',
});

Spin.setDefaultIndicator(defaultIndicator);

/**
 * Reads effective light/dark from AppTheme context and feeds the right
 * AntD algorithm to ConfigProvider. Keeps the theme switch instant —
 * AntD tokens swap without a remount.
 */
function ThemedConfigProvider({ children }: { children: React.ReactNode }) {
  const { effectiveMode } = useAppTheme();
  const algorithm =
    effectiveMode === 'dark' ? theme.darkAlgorithm : theme.defaultAlgorithm;
  return (
    <ConfigProvider theme={{ ...antdTheme, algorithm }}>
      {children}
    </ConfigProvider>
  );
}

function App({ Component, pageProps }: AppProps) {
  // Portals (drawers, modals, dropdowns, messages) mount on <body>, outside
  // <main>, so the --font-inter variable must be defined there too —
  // otherwise the theme's font stack is invalid and they render in serif.
  useEffect(() => {
    document.body.classList.add(inter.variable);
  }, []);

  return (
    <>
      <Head>
        <title>K D A P T</title>
        <link rel="icon" href="/KDAPT.ico" />
      </Head>
      <AppThemeProvider>
        <ThemedConfigProvider>
          <AntApp>
            <GlobalConfigProvider>
              <ApolloProvider client={apolloClient}>
                <AuthProvider>
                  <ModelSetProvider>
                    <PostHogProvider client={posthog}>
                      <main className={`app ${inter.variable}`}>
                        <RouteGuard>
                          <Component {...pageProps} />
                        </RouteGuard>
                      </main>
                    </PostHogProvider>
                  </ModelSetProvider>
                </AuthProvider>
              </ApolloProvider>
            </GlobalConfigProvider>
          </AntApp>
        </ThemedConfigProvider>
      </AppThemeProvider>
    </>
  );
}

export default App;
