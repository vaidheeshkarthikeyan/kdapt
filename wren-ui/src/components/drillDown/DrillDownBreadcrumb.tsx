// Breadcrumb showing the drill stack. Clicking a segment pops back to
// that level (truncates the stack). The leading "Home" segment resets
// to an empty stack — equivalent to viewing the full unfiltered data.

import { Breadcrumb } from 'antd';
import type { DrillStackEntry } from './drillDownUtils';

export interface DrillDownBreadcrumbProps {
  stack: DrillStackEntry[] | null | undefined;
  // Called with the new stack length after a segment click. 0 means
  // "Home"; values in [1..stack.length-1] truncate to that depth.
  onPopTo: (targetLength: number) => void;
}

export function DrillDownBreadcrumb({
  stack,
  onPopTo,
}: DrillDownBreadcrumbProps) {
  const s = stack ?? [];
  const items = [
    {
      title:
        s.length === 0 ? (
          // No drill applied — show Home as bold, non-clickable text.
          <span style={{ fontWeight: 600 }}>All data</span>
        ) : (
          <a
            onClick={(e) => {
              e.preventDefault();
              onPopTo(0);
            }}
          >
            All data
          </a>
        ),
    },
    ...s.map((entry, idx) => {
      const isLast = idx === s.length - 1;
      const label = `${entry.dimensionKey}: ${entry.label}`;
      return {
        title: isLast ? (
          <span style={{ fontWeight: 600 }}>{label}</span>
        ) : (
          <a
            onClick={(e) => {
              e.preventDefault();
              // Pop so the clicked segment becomes the new last one.
              onPopTo(idx + 1);
            }}
          >
            {label}
          </a>
        ),
      };
    }),
  ];

  return <Breadcrumb items={items} style={{ marginBottom: 8 }} />;
}

export default DrillDownBreadcrumb;
