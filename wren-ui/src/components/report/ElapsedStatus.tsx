// Live elapsed-time status line shown while a report is being assembled.
//
// A progress bar is always rendered while `running` is true. Behaviour
// degrades gracefully:
//   - actualRows known         → bar at 100% (status="success"), suffix "(N rows)"
//   - progressTarget known     → bar animates 0→95% from elapsed/expected,
//                                 suffix "(estimated K of N)"
//   - neither known            → bar animates 0→90% from elapsed alone
//                                 (saturates at FALLBACK_TIME_TO_90_S),
//                                 suffix "(up to maxRows max)" when supplied
//
// The animation never reaches 100% from elapsed time alone — that's
// reserved for "actual data has arrived". This avoids the confusing
// "100% but still spinning" state.
//
// Shared by FullReportAnswer.tsx, ReportAnswer.tsx (Dash Reports),
// SavedFullReportViewer.tsx, and ForecastAnswer.tsx so all report
// surfaces show the same loading UX.

import { useEffect, useRef, useState } from 'react';
import { Progress } from 'antd';

interface Props {
  running: boolean;
  /** Phase label to display (without the elapsed-seconds suffix). */
  label: string;
  /**
   * Optional upper bound, shown inline as "(up to N max)" when no
   * progressTarget AND no actualRows are available. Lets the viewer
   * estimate magnitude during the opaque SQL-fetch phase.
   */
  maxRows?: number;
  /**
   * Once the fetch completes, the caller can pass the realized row count.
   * If provided, replaces the "(up to N max)" hint with "(N rows)" and
   * snaps the progress bar to 100%.
   */
  actualRows?: number | null;
  /**
   * If provided, the bar's percentage is driven by elapsed time scaled
   * to (target / assumedRowsPerSecond). Result of a pre-flight COUNT(*)
   * against the same SQL.
   */
  progressTarget?: number | null;
  /**
   * Heuristic for the progress bar animation when progressTarget is
   * known. Defaults to 5000 rows/second.
   */
  assumedRowsPerSecond?: number;
}

const DEFAULT_ROWS_PER_SECOND = 5000;
// We never reach 100% from elapsed time alone — that's reserved for
// "actual data has arrived". Stop short to avoid a confusing
// "100% but still spinning" state.
const PROGRESS_CEILING = 95;
// When neither progressTarget nor actualRows is known, fall back to a
// purely time-based progress curve. Saturates at 90% at this many
// seconds. 12s feels right: most fetches complete by then; if a fetch
// runs longer the bar reads "still going" without claiming any
// number.
const FALLBACK_TIME_TO_90_S = 12;
const FALLBACK_CEILING = 90;

export default function ElapsedStatus({
  running,
  label,
  maxRows,
  actualRows,
  progressTarget,
  assumedRowsPerSecond = DEFAULT_ROWS_PER_SECOND,
}: Props) {
  const [elapsed, setElapsed] = useState(0);
  const startRef = useRef<number | null>(null);

  useEffect(() => {
    if (!running) return;
    startRef.current = Date.now();
    setElapsed(0);
    const id = setInterval(() => {
      if (startRef.current !== null) {
        setElapsed((Date.now() - startRef.current) / 1000);
      }
    }, 250);
    return () => clearInterval(id);
  }, [running]);

  const elapsedSeconds = Math.floor(elapsed);
  const hasActual = typeof actualRows === 'number' && actualRows >= 0;
  const hasTarget = typeof progressTarget === 'number' && progressTarget > 0;

  // Compute the bar percentage and suffix based on what we know.
  let percent: number;
  let suffix = '';

  if (hasActual) {
    // Snap to 100%. Show real row count.
    percent = 100;
    suffix = ` (${actualRows!.toLocaleString()} rows)`;
  } else if (hasTarget) {
    // Animate based on elapsed-time vs expected at assumedRowsPerSecond.
    const expectedSeconds = Math.max(
      1,
      progressTarget! / assumedRowsPerSecond,
    );
    const raw = (elapsed / expectedSeconds) * PROGRESS_CEILING;
    percent = Math.max(2, Math.min(PROGRESS_CEILING, raw));
    const estimatedRows = Math.floor((percent / 100) * progressTarget!);
    suffix = ` (${estimatedRows.toLocaleString()} of ${progressTarget!.toLocaleString()})`;
  } else {
    // No target known — fall back to pure elapsed-time curve. Bar still
    // visibly moves so the user sees progress.
    const raw = (elapsed / FALLBACK_TIME_TO_90_S) * FALLBACK_CEILING;
    percent = Math.max(2, Math.min(FALLBACK_CEILING, raw));
    if (typeof maxRows === 'number' && maxRows > 0) {
      suffix = ` (up to ${maxRows.toLocaleString()} max)`;
    }
  }

  return (
    <div style={{ marginTop: 12, color: 'var(--gray-7)', fontSize: 12 }}>
      <div>
        {label}
        {suffix}
        {elapsedSeconds > 0 ? (
          <>
            {' '}
            <strong>{elapsedSeconds}s</strong>
          </>
        ) : null}
      </div>
      {running && (
        <Progress
          percent={Math.round(percent)}
          size="small"
          status={hasActual ? 'success' : 'active'}
          showInfo={false}
          style={{ maxWidth: 480, marginTop: 4 }}
        />
      )}
    </div>
  );
}
