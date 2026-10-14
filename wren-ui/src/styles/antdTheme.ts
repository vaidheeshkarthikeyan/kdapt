/**
 * AntD 5 theme configuration. Replaces the former antd-variables.less overrides.
 *
 * Global tokens map 1:1 to the Less variables from the AntD 4 setup; component
 * tokens replace @layout-*, @card-*, @table-*, @tooltip-*, @typography-* Less vars.
 *
 * To rebrand, edit values here — no CSS recompile needed. This is the single
 * source of truth for AntD component theming.
 */
import type { ThemeConfig } from 'antd';

/* KDAPT brand palette (kept in sync with :root CSS vars in styles/layouts/global.css) */
const citrus = {
  1: '#fff9f0',
  2: '#ffedd9',
  3: '#ffd9b0',
  4: '#ffc187',
  5: '#ffa75e',
  6: '#f58433',
  7: '#cf6421',
  8: '#a84713',
  9: '#822f08',
  10: '#5c1d05',
};

const gray = {
  1: '#ffffff',
  2: '#fafafa',
  3: '#f5f5f5',
  4: '#f0f0f0',
  5: '#d9d9d9',
  6: '#bfbfbf',
  7: '#8c8c8c',
  8: '#65676c',
  9: '#434343',
  10: '#262626',
  13: '#000000',
};

const geekblue = {
  1: '#f0f5ff',
  5: '#597ef7',
  6: '#2f54eb', // primary
  7: '#1d39c4',
};

const green6 = '#52c41a';
const gold6 = '#faad14';
const red5 = '#ff4d4f';

export const antdTheme: ThemeConfig = {
  token: {
    // Brand
    colorPrimary: geekblue[6],
    colorSuccess: green6,
    colorWarning: gold6,
    colorError: red5,
    colorInfo: geekblue[6],

    // Text
    colorTextBase: gray[10],
    colorText: gray[10],
    colorTextHeading: gray[9],
    colorTextSecondary: gray[8],
    colorTextTertiary: gray[7],
    colorTextDisabled: 'rgba(0, 0, 0, 0.25)',

    // Backgrounds
    colorBgBase: gray[1],
    colorBgContainer: gray[1],
    colorBgLayout: gray[1],
    colorBgElevated: gray[1],

    // Borders / Radius — bumped from 4 to softer modern scale
    borderRadius: 8,
    borderRadiusLG: 12,
    borderRadiusSM: 6,
    colorBorder: gray[5],
    colorBorderSecondary: gray[4],

    // Typography
    fontFamily:
      "var(--font-inter), -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, 'Noto Sans', sans-serif, 'Apple Color Emoji', 'Segoe UI Emoji', 'Segoe UI Symbol', 'Noto Color Emoji'",
    fontSizeHeading1: 40,
    fontSizeHeading2: 32,
    fontSizeHeading3: 26,
    fontSizeHeading4: 22,
    fontSizeHeading5: 18,

    // Motion — a little more lively than AntD default
    motionDurationFast: '0.1s',
    motionDurationMid: '0.2s',
    motionDurationSlow: '0.3s',

    // Focus — thicker ring for keyboard accessibility visibility
    controlOutlineWidth: 3,
  },
  components: {
    Layout: {
      headerHeight: 20,
      headerBg: gray[1],
      bodyBg: gray[1],
      siderBg: gray[1],
    },
    Card: {
      colorBgContainer: gray[1],
      boxShadowTertiary:
        '0 1px 2px rgba(0, 0, 0, 0.04), 0 4px 12px rgba(0, 0, 0, 0.06)',
    },
    Modal: {
      borderRadiusLG: 12,
    },
    Breadcrumb: {
      lastItemColor: gray[10],
    },
    Table: {
      cellPaddingBlock: 12,
      headerSplitColor: 'transparent',
      headerBg: '#fbfbfc',
      headerColor: gray[9],
      borderColor: gray[4],
    },
    Typography: {
      fontWeightStrong: 600,
      titleMarginBottom: 0,
    },
    Tooltip: {
      colorBgSpotlight: gray[10],
      colorTextLightSolid: gray[1],
    },
    Button: {
      colorPrimary: geekblue[6],
      colorPrimaryHover: geekblue[5],
      colorPrimaryActive: geekblue[7],
      controlHeight: 36,
      controlHeightLG: 44,
    },
    Tag: {
      colorText: gray[9],
    },
    Menu: {
      itemSelectedBg: geekblue[1],
      itemSelectedColor: geekblue[6],
    },
    Tabs: {
      itemSelectedColor: geekblue[6],
      itemHoverColor: geekblue[5],
      inkBarColor: geekblue[6],
    },
    // Hook: expose citrus as a secondary accent — used by .adm-fix-it-btn etc.
    // (Citrus is not a first-class AntD token; consumers reference it via
    // var(--citrus-N) or the `citrus` palette export from this module.)
  },
};

export { citrus, gray, geekblue };
