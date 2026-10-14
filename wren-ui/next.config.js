/* eslint-disable @typescript-eslint/no-var-requires */
const fs = require('fs');
const path = require('path');
const withBundleAnalyzer = require('@next/bundle-analyzer')({
  enabled: process.env.ANALYZE === 'true',
});

// ─────────────────────────────────────────────────────────────────────────────
// Vendor sideEffects patch (runs at config-load time, before webpack starts)
//
// @ant-design/plots → @antv/g2 indirectly call G2's `stdlib()` factory through
// a namespace import. Webpack honors @antv/g2's restrictive `sideEffects`
// hint (`["./esm/exports.js"]`) and tree-shakes the stdlib factory away,
// crashing the runtime with `(0, V.stdlib) is not a function`. Per-rule
// sideEffects overrides don't fix this because the package.json hint is
// applied at module-resolution time, before module rules apply.
//
// Patching the package.json files on disk is the only reliable remedy short
// of forking. We do it here so the patch runs in every environment that
// loads next.config.js — `next dev`, `next build`, and the docker builder.
// Idempotent — safe to re-run.
(function patchVendorSideEffects() {
  const TARGETS = [
    '@antv/g2',
    '@antv/g6',
    '@antv/g',
    '@antv/g-canvas',
    '@antv/g-svg',
    '@antv/g-webgl',
    '@antv/util',
    '@antv/scale',
    '@antv/coord',
    '@antv/event-emitter',
    '@antv/component',
    '@antv/path-util',
    '@antv/l7',
    '@antv/l7plot',
    '@ant-design/plots',
    '@ant-design/maps',
    '@ant-design/charts-util',
  ];
  const nodeModules = path.join(__dirname, 'node_modules');
  let patched = 0;
  for (const pkg of TARGETS) {
    const pkgJsonPath = path.join(nodeModules, pkg, 'package.json');
    if (!fs.existsSync(pkgJsonPath)) continue;
    try {
      const json = JSON.parse(fs.readFileSync(pkgJsonPath, 'utf8'));
      if (json.sideEffects === true) continue;
      json.sideEffects = true;
      fs.writeFileSync(pkgJsonPath, JSON.stringify(json, null, 2) + '\n');
      patched += 1;
    } catch (err) {
      console.warn(`[next.config.js] failed to patch ${pkg}:`, err.message);
    }
  }
  if (patched > 0) {
    console.log(
      `[next.config.js] patched sideEffects=true on ${patched} vendor package(s) to keep G2's stdlib factory bundled.`,
    );
  }
})();

/** @type {import('next').NextConfig} */
const nextConfig = {
  output: 'standalone',
  staticPageGenerationTimeout: 1000,
  transpilePackages: [
    'antd',
    '@ant-design/icons',
    '@ant-design/icons-svg',
    '@ant-design/cssinjs',
    '@ant-design/cssinjs-utils',
    '@ant-design/colors',
    '@rc-component/trigger',
    '@rc-component/portal',
    '@rc-component/mutate-observer',
    '@rc-component/async-validator',
    '@rc-component/color-picker',
    '@rc-component/context',
    '@rc-component/mini-decimal',
    '@rc-component/tour',
    '@rc-component/qrcode',
    'rc-cascader',
    'rc-checkbox',
    'rc-collapse',
    'rc-dialog',
    'rc-drawer',
    'rc-dropdown',
    'rc-field-form',
    'rc-image',
    'rc-input',
    'rc-input-number',
    'rc-mentions',
    'rc-menu',
    'rc-motion',
    'rc-notification',
    'rc-overflow',
    'rc-pagination',
    'rc-picker',
    'rc-progress',
    'rc-rate',
    'rc-resize-observer',
    'rc-segmented',
    'rc-select',
    'rc-slider',
    'rc-steps',
    'rc-switch',
    'rc-table',
    'rc-tabs',
    'rc-textarea',
    'rc-tooltip',
    'rc-tree',
    'rc-tree-select',
    'rc-upload',
    'rc-util',
    'rc-virtual-list',
    'nanoid',
    'lodash-es',
    // @ant-design/plots ships its ESM build with re-exports from @antv/g2.
    // Without transpiling these, webpack's "loose" esmExternals mode mangles
    // named re-exports like `stdlib` into `(0, $.stdlib)` calls that resolve
    // to undefined at runtime ("$.stdlib is not a function").
    '@ant-design/plots',
    '@ant-design/maps',
    '@ant-design/charts-util',
    '@antv/g2',
    '@antv/g6',
    '@antv/g',
    '@antv/g-canvas',
    '@antv/g-svg',
    '@antv/g-webgl',
    '@antv/util',
    '@antv/scale',
    '@antv/coord',
    '@antv/event-emitter',
    '@antv/component',
    '@antv/path-util',
    '@antv/l7',
    '@antv/l7plot',
  ],
  experimental: {
    // Required for @antv/l7plot (used by @ant-design/maps) which uses
    // `require('lodash-es')` from inside its CJS dist build. Removing this
    // breaks the build with "ESM packages (lodash-es) need to be imported".
    esmExternals: 'loose',
  },
  eslint: {
    ignoreDuringBuilds: true,
  },
  compiler: {
    styledComponents: {
      displayName: true,
      ssr: true,
    },
  },
  webpack: (config, { webpack }) => {
    // This project is AntD v5 + plain CSS only — we do not maintain any
    // .less files of our own and there is no less-loader in the chain. The
    // webpack tweaks below exist purely to neutralize third-party node_modules
    // code that tries to import .less / CSS at module-load time.

    // The "(0, V.stdlib) is not a function" crash from @ant-design/plots is
    // patched at install time via scripts/patch-vendor-sideeffects.js (run
    // automatically by `yarn prebuild` / `yarn predev`). That script
    // overwrites the restrictive `sideEffects` hint in @antv/g2 etc. so
    // webpack stops tree-shaking the stdlib factory the Plots wrapper calls
    // through a namespace import.

    const emptyModule = path.resolve(__dirname, 'src/empty-module.js');
    // @antv/g2 is only referenced by @antv/s2's chart-cell extension, which
    // we do not use. Alias it to an empty module.
    //
    // @ant-design/plots is aliased to its pre-bundled UMD-style file
    // (`dist/plots.min.js`). The shipped ESM build (`es/index.js`) re-exports
    // through @antv/g2's namespace, and webpack's tree-shaker strips the
    // `stdlib` factory the wrapper calls indirectly — the chart then crashes
    // with "(0, V.stdlib) is not a function". The dist bundle has G2 inlined
    // so the call resolves locally.
    const plotsDist = path.resolve(
      __dirname,
      'node_modules/@ant-design/plots/dist/plots.min.js',
    );
    config.resolve.alias = {
      ...(config.resolve.alias || {}),
      '@antv/g2$': emptyModule,
      '@ant-design/plots$': plotsDist,
    };
    // @antv/s2 + @antv/s2-react ship .less and .css imports inside their
    // esm/lib builds. We load the pre-compiled s2-react CSS from
    // pages/_app.tsx (via `@antv/s2-react/dist/s2-react.min.css`), so every
    // transitive .less/.css import from inside node_modules/@antv/** is
    // redirected to an empty module. This runs before Next.js's CSS
    // gatekeeper ("Global CSS cannot be imported from within node_modules")
    // and before any would-be less-loader, which this project doesn't have.
    config.plugins.push(
      new webpack.NormalModuleReplacementPlugin(
        /\.(less|css)$/,
        (resource) => {
          const ctx = resource.context || '';
          if (/node_modules[\\/]@antv[\\/]/.test(ctx)) {
            resource.request = emptyModule;
          }
        },
      ),
    );
    return config;
  },
  async redirects() {
    return [
      {
        source: '/setup',
        destination: '/setup/connection',
        permanent: true,
      },
    ];
  },
};

module.exports = withBundleAnalyzer(nextConfig);
