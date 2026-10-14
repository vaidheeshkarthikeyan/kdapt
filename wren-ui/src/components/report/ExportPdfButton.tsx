import { useState } from 'react';
import { pdf } from '@react-pdf/renderer';
import { Button, Tooltip, message } from 'antd';
import DownloadOutlined from '@ant-design/icons/DownloadOutlined';
import { ReportData, ReportTemplate } from './types';
import PdfReportDocument from './pdf/PdfReportDocument';

interface Props {
  reportData: ReportData;
  template: ReportTemplate;
  /** DOM id of the ReportRenderer root, used to locate the rendered ECharts instance */
  rootElementId?: string;
}

/**
 * Collect every CSS rule from all <style> tags and <link rel="stylesheet">
 * in the document head and return them as a single inlined <style> block.
 * This ensures class-based styles in cloned SVGs still apply when the SVG
 * is loaded via a blob URL into an <img> element (a separate document).
 */
function collectDocumentStyles(): string {
  const parts: string[] = [];
  try {
    for (const sheet of Array.from(document.styleSheets)) {
      try {
        const rules = (sheet as CSSStyleSheet).cssRules;
        if (!rules) continue;
        for (const rule of Array.from(rules)) {
          parts.push(rule.cssText);
        }
      } catch {
        // Cross-origin stylesheets throw on cssRules access — skip silently
      }
    }
  } catch {}
  return parts.join('\n');
}

/**
 * Rasterize an SVG DOM element to a PNG data URL by drawing it onto an
 * offscreen canvas. Works for Visx charts, which render real <svg> elements.
 */
async function rasterizeSvgToPng(svgEl: SVGSVGElement): Promise<string | null> {
  return new Promise((resolve) => {
    try {
      // Prefer the rendered layout box (Visx uses ParentSize; width/height
      // attributes may be 100%, which won't serialize to real pixels)
      const bbox = svgEl.getBoundingClientRect();
      const width = Math.round(bbox.width || svgEl.clientWidth || 800);
      const height = Math.round(bbox.height || svgEl.clientHeight || 400);

      if (width < 10 || height < 10) {
        console.warn(
          `[ExportPdfButton] SVG too small to rasterize: ${width}x${height}`,
        );
        resolve(null);
        return;
      }

      const clone = svgEl.cloneNode(true) as SVGSVGElement;
      clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
      clone.setAttribute('xmlns:xlink', 'http://www.w3.org/1999/xlink');
      clone.setAttribute('width', String(width));
      clone.setAttribute('height', String(height));
      // Ensure viewBox is present so proportions are preserved
      if (!clone.getAttribute('viewBox')) {
        clone.setAttribute('viewBox', `0 0 ${width} ${height}`);
      }

      // Inline all document stylesheets so class-based Visx styles apply
      const styleTag = document.createElementNS(
        'http://www.w3.org/2000/svg',
        'style',
      );
      styleTag.textContent = collectDocumentStyles();
      clone.insertBefore(styleTag, clone.firstChild);

      const svgString = new XMLSerializer().serializeToString(clone);
      const svgBlob = new Blob([svgString], {
        type: 'image/svg+xml;charset=utf-8',
      });
      const url = URL.createObjectURL(svgBlob);

      const img = new Image();
      img.onload = () => {
        try {
          const scale = 2;
          const canvas = document.createElement('canvas');
          canvas.width = width * scale;
          canvas.height = height * scale;
          const ctx = canvas.getContext('2d');
          if (!ctx) {
            URL.revokeObjectURL(url);
            resolve(null);
            return;
          }
          ctx.fillStyle = '#ffffff';
          ctx.fillRect(0, 0, canvas.width, canvas.height);
          ctx.scale(scale, scale);
          ctx.drawImage(img, 0, 0, width, height);
          URL.revokeObjectURL(url);
          const png = canvas.toDataURL('image/png');
          console.log(
            `[ExportPdfButton] Rasterized SVG ${width}x${height} → PNG (${png.length} bytes)`,
          );
          resolve(png);
        } catch (err) {
          console.warn('[ExportPdfButton] canvas draw failed:', err);
          URL.revokeObjectURL(url);
          resolve(null);
        }
      };
      img.onerror = (err) => {
        URL.revokeObjectURL(url);
        console.warn('[ExportPdfButton] SVG image load failed:', err);
        resolve(null);
      };
      img.src = url;
    } catch (err) {
      console.warn('[ExportPdfButton] rasterizeSvgToPng threw:', err);
      resolve(null);
    }
  });
}

/** Wait two animation frames so any in-flight G2 / @antv/g render can flush. */
const waitForRenderFlush = () =>
  new Promise<void>((resolve) =>
    requestAnimationFrame(() => requestAnimationFrame(() => resolve())),
  );

/**
 * Cheap heuristic: a freshly-allocated, never-painted canvas exported via
 * toDataURL produces ~120 bytes ("data:image/png;base64,iVBOR..." with the
 * tiny PNG header for an all-transparent image). Real chart captures are
 * always >5 KB. Use 1 KB as a safe floor.
 */
const looksEmpty = (dataUrl: string | null | undefined) =>
  !dataUrl || dataUrl.length < 1024;

/**
 * Capture an HTMLCanvasElement as a PNG data URL. AntD Plots / G2 (the
 * AntDesignSmartChart renderer) draws into a `<canvas>` rather than an
 * `<svg>`, so the SVG-rasterization path doesn't apply.
 *
 * Tries the direct `canvas.toDataURL()` first (this is what AntD Plots'
 * own `chartInstance.toDataURL()` does, see
 * `node_modules/@ant-design/plots/lib/hooks/useChart.js`). Only falls back
 * to the white-background composite path if the direct read returns an
 * apparently-empty PNG — that path is needed when the source canvas has
 * an alpha channel that makes the chart invisible against react-pdf's
 * transparent backdrop.
 */
function captureCanvasToPng(canvas: HTMLCanvasElement): string | null {
  const w = canvas.width;
  const h = canvas.height;
  const cssRect = canvas.getBoundingClientRect();
  console.log(
    `[ExportPdfButton] canvas candidate: buffer=${w}x${h}, css=${Math.round(cssRect.width)}x${Math.round(cssRect.height)}`,
  );
  if (w < 10 || h < 10) {
    console.warn(`[ExportPdfButton] canvas too small (${w}x${h}), skipping`);
    return null;
  }

  // 1. Direct path — works for opaque canvases.
  let direct: string | null = null;
  try {
    direct = canvas.toDataURL('image/png');
  } catch (err) {
    // Canvas marked tainted (e.g. by drawing a cross-origin image into it).
    console.warn('[ExportPdfButton] direct toDataURL threw:', err);
  }
  if (!looksEmpty(direct)) {
    console.log(
      `[ExportPdfButton] direct canvas → PNG (${direct!.length} bytes)`,
    );
    return direct;
  }

  // 2. Composite onto white. drawImage between two 2D canvases occasionally
  //    fails silently (e.g. when the source canvas's context2d state is in
  //    a transient mid-frame state), so we wrap in try/catch and fall back
  //    to whatever the direct path returned.
  try {
    const out = document.createElement('canvas');
    out.width = w;
    out.height = h;
    const ctx = out.getContext('2d');
    if (!ctx) {
      console.warn('[ExportPdfButton] failed to get 2D context for compositor');
      return direct ?? null;
    }
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, w, h);
    ctx.drawImage(canvas, 0, 0);
    const composited = out.toDataURL('image/png');
    if (!looksEmpty(composited)) {
      console.log(
        `[ExportPdfButton] composited canvas → PNG (${composited.length} bytes)`,
      );
      return composited;
    }
    console.warn(
      `[ExportPdfButton] composited PNG looks empty (${composited.length} bytes)`,
    );
  } catch (err) {
    console.warn('[ExportPdfButton] composite path failed:', err);
  }

  // Both paths returned tiny PNGs — but if direct produced *something*,
  // hand it back rather than returning null. A faintly-empty PNG still
  // proves a canvas existed; null forces the "Chart not available"
  // placeholder which is strictly worse.
  return direct ?? null;
}

/**
 * Try every canvas inside a wrapper, biggest first. AntD Plots / G2 stack
 * additional canvases for hover / tooltip interaction layers; the main
 * chart canvas is usually the biggest, but if that one happens to be
 * empty (animation in flight, etc.) we still want to try the others.
 */
function captureFromWrapperCanvases(wrapper: HTMLElement): string | null {
  const canvases = Array.from(
    wrapper.querySelectorAll('canvas'),
  ) as HTMLCanvasElement[];
  console.log(
    `[ExportPdfButton] wrapper has ${canvases.length} canvas element(s)`,
  );
  if (canvases.length === 0) return null;

  const sorted = [...canvases].sort(
    (a, b) => b.width * b.height - a.width * a.height,
  );
  for (const c of sorted) {
    const png = captureCanvasToPng(c);
    if (!looksEmpty(png)) return png;
  }
  return null;
}

/**
 * Capture the live, already-rendered chart from the report DOM as a PNG.
 * Supports ECharts (via getDataURL), Visx / SVG (rasterization), and
 * AntD Plots / G2 (canvas → PNG).
 */
async function captureLiveChartAsPng(
  rootElementId: string,
): Promise<string | null> {
  const root = document.getElementById(rootElementId);
  if (!root) {
    console.warn('[ExportPdfButton] report root element not found');
    return null;
  }

  // Give @antv/g (G2's renderer) two animation frames to flush any
  // in-flight commit. Without this, capturing immediately after a state
  // change in the report (e.g. the user just toggled the chart style) can
  // pull pixels from a half-painted canvas.
  await waitForRenderFlush();

  // 1. Look for explicitly-marked chart section wrappers first
  const markedWrappers = Array.from(
    root.querySelectorAll('[data-report-chart]'),
  ) as HTMLElement[];
  console.log(
    `[ExportPdfButton] found ${markedWrappers.length} marked chart section(s)`,
  );

  for (const wrapper of markedWrappers) {
    const kind = wrapper.getAttribute('data-report-chart');
    console.log(`[ExportPdfButton] trying wrapper kind="${kind}"`);

    if (kind === 'echarts') {
      try {
        const echartsDiv = wrapper.querySelector(
          'div[_echarts_instance_]',
        ) as HTMLElement | null;
        if (echartsDiv) {
          const echarts = await import('echarts');
          const instance =
            echarts.getInstanceByDom(echartsDiv) ||
            (echarts as any).default?.getInstanceByDom?.(echartsDiv);
          if (instance) {
            const png: string = instance.getDataURL({
              type: 'png',
              pixelRatio: 2,
              backgroundColor: '#fff',
              excludeComponents: ['toolbox'],
            });
            if (!looksEmpty(png)) {
              console.log(
                `[ExportPdfButton] captured ECharts via getDataURL (${png.length} bytes)`,
              );
              return png;
            }
          }
        }
      } catch (err) {
        console.warn('[ExportPdfButton] ECharts capture failed:', err);
      }
    }

    // AntD Plots / G2 (the AntDesignSmartChart renderer) draws into a
    // <canvas>. Try every canvas in the wrapper, biggest first.
    const canvasPng = captureFromWrapperCanvases(wrapper);
    if (!looksEmpty(canvasPng)) return canvasPng;

    // Visx / SVG fallback (or ECharts SVG renderer)
    const svg = wrapper.querySelector('svg') as SVGSVGElement | null;
    if (svg) {
      const png = await rasterizeSvgToPng(svg);
      if (!looksEmpty(png)) return png;
    }
  }

  // 2. Fallback: every canvas anywhere in the report root, biggest first.
  const allCanvases = Array.from(
    root.querySelectorAll('canvas'),
  ) as HTMLCanvasElement[];
  if (allCanvases.length > 0) {
    console.log(
      `[ExportPdfButton] root-level fallback: scanning ${allCanvases.length} canvas(es)`,
    );
    const sorted = [...allCanvases].sort(
      (a, b) => b.width * b.height - a.width * a.height,
    );
    for (const c of sorted) {
      if (c.width * c.height < 10000) continue;
      const png = captureCanvasToPng(c);
      if (!looksEmpty(png)) return png;
    }
  }

  // 3. Last fallback: largest svg
  const allSvgs = Array.from(root.querySelectorAll('svg')) as SVGSVGElement[];
  console.log(
    `[ExportPdfButton] root-level fallback: scanning ${allSvgs.length} SVG(s)`,
  );

  let bestSvg: SVGSVGElement | null = null;
  let bestArea = 0;
  for (const svg of allSvgs) {
    const r = svg.getBoundingClientRect();
    const area = r.width * r.height;
    if (area > bestArea) {
      bestArea = area;
      bestSvg = svg;
    }
  }

  if (bestSvg && bestArea > 10000) {
    console.log(
      `[ExportPdfButton] using largest SVG (area=${bestArea}) as chart`,
    );
    return rasterizeSvgToPng(bestSvg);
  }

  console.warn(
    '[ExportPdfButton] no suitable chart canvas/SVG found in report',
  );
  return null;
}

export default function ExportPdfButton({
  reportData,
  template,
  rootElementId = 'report-renderer-root',
}: Props) {
  const [loading, setLoading] = useState(false);

  const handleExport = async () => {
    console.log('[ExportPdfButton] Export clicked');
    setLoading(true);
    try {
      // Always attempt capture — the template may use Visx, ECharts, or both.
      // The capture function handles absence gracefully and returns null.
      const hasChartSection = template.config.sections.some(
        (s) =>
          s.visible && (s.type === 'CHART_ECHARTS' || s.type === 'CHART_VISX'),
      );
      console.log(
        `[ExportPdfButton] hasChartSection=${hasChartSection}, echartsOption=${!!reportData.echartsOption}`,
      );
      let chartSvg: string | null = null;
      if (hasChartSection) {
        chartSvg = await captureLiveChartAsPng(rootElementId);
      }
      console.log(`[ExportPdfButton] chartSvg captured: ${!!chartSvg}`);

      const blob = await pdf(
        <PdfReportDocument
          reportData={reportData}
          template={template}
          chartSvg={chartSvg}
        />,
      ).toBlob();

      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${template.name.replace(/\s+/g, '_')}_${new Date().toISOString().slice(0, 10)}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err: any) {
      console.error('[ExportPdfButton] PDF export failed:', err);
      message.error(`PDF export failed: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <Tooltip title="Download as PDF">
      <Button
        size="small"
        icon={<DownloadOutlined />}
        loading={loading}
        onClick={handleExport}
      >
        {loading ? 'Generating…' : 'Export PDF'}
      </Button>
    </Tooltip>
  );
}
