import { useEffect, useRef, useState } from 'react';

/**
 * Renders an ECharts option off-screen using a canvas renderer and returns
 * a PNG data URL (e.g. "data:image/png;base64,...") suitable for embedding
 * in a @react-pdf/renderer <Image> element.
 * Returns null while loading or if no option is provided.
 */
export function usePdfChartSvg(
  echartsOption: Record<string, any> | null,
): string | null {
  const [pngDataUrl, setPngDataUrl] = useState<string | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!echartsOption || typeof window === 'undefined') {
      setPngDataUrl(null);
      return;
    }

    let isCancelled = false;
    let instance: any = null;

    const run = async () => {
      try {
        const echarts = await import('echarts');
        // Off-screen container — canvas renderer produces a real PNG
        const container = document.createElement('div');
        container.style.position = 'fixed';
        container.style.left = '-9999px';
        container.style.top = '-9999px';
        container.style.width = '800px';
        container.style.height = '400px';
        document.body.appendChild(container);
        containerRef.current = container;

        // Use canvas renderer so getDataURL returns a valid PNG
        instance = echarts.init(container, null, { renderer: 'canvas' });
        instance.setOption(echartsOption);

        // Give ECharts time to finish rendering animations/layout
        await new Promise((r) => setTimeout(r, 300));

        if (!isCancelled) {
          const png: string = instance.getDataURL({
            type: 'png',
            pixelRatio: 2,
            backgroundColor: '#fff',
          });
          setPngDataUrl(png || null);
        }
      } catch (err) {
        console.warn('[usePdfChartSvg] Failed to render chart to PNG:', err);
        if (!isCancelled) setPngDataUrl(null);
      } finally {
        if (containerRef.current) {
          try {
            document.body.removeChild(containerRef.current);
          } catch {}
          containerRef.current = null;
        }
        if (instance) {
          try {
            instance.dispose();
          } catch {}
        }
      }
    };

    run();

    return () => {
      isCancelled = true;
    };
  }, [echartsOption]);

  return pngDataUrl;
}
