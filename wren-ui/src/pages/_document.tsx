/* eslint-disable react/display-name */
import Document, {
  Html,
  Head,
  Main,
  NextScript,
  DocumentContext,
  DocumentInitialProps,
} from 'next/document';
import { ServerStyleSheet } from 'styled-components';
import { createCache, extractStyle, StyleProvider } from '@ant-design/cssinjs';

export default class AppDocument extends Document<{
  antdStyleHtml: string;
}> {
  static async getInitialProps(
    ctx: DocumentContext,
  ): Promise<DocumentInitialProps & { antdStyleHtml: string }> {
    const originalRenderPage = ctx.renderPage;

    const sheet = new ServerStyleSheet();
    const antdCache = createCache();

    ctx.renderPage = () =>
      originalRenderPage({
        enhanceApp: (App) => (props) =>
          sheet.collectStyles(
            <StyleProvider cache={antdCache} hashPriority="low">
              <App {...props} />
            </StyleProvider>,
          ),
        enhanceComponent: (Component) => Component,
      });

    const initialProps = await Document.getInitialProps(ctx);
    const scStyles = sheet.getStyleElement();
    const antdStyleHtml = extractStyle(antdCache, true);

    return {
      ...initialProps,
      styles: (
        <>
          {initialProps.styles}
          {scStyles}
        </>
      ),
      antdStyleHtml,
    };
  }

  render() {
    // Runs before React hydration to avoid a flash of the wrong theme.
    // Storage keys must stay in sync with src/contexts/AppTheme.tsx.
    const themeBootstrap = `
(function(){
  try {
    var p = localStorage.getItem('theme:preset') || 'kdapt-teal';
    var m = localStorage.getItem('theme:mode') || 'system';
    var effective = m;
    if (m === 'system') {
      effective = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
    }
    document.documentElement.setAttribute('data-theme-preset', p);
    document.documentElement.setAttribute('data-theme', effective);
  } catch (_) {}
})();
`;
    return (
      <Html>
        <Head>
          <style
            id="antd-cssinjs"
            dangerouslySetInnerHTML={{ __html: this.props.antdStyleHtml }}
          />
          {this.props.styles}
        </Head>
        <body>
          <script dangerouslySetInnerHTML={{ __html: themeBootstrap }} />
          <Main />
          <NextScript />
        </body>
      </Html>
    );
  }
}
