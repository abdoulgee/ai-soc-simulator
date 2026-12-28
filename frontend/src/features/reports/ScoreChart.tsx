import { useState } from "react";
import { Link } from "react-router";
import type { ReportSummary } from "@/types/api";
import { formatDate } from "@/utils/format";

const TICKS = [100, 50, 0];

/** Scores in the order of submission. `reports` are ordered from the oldest to the newest. */
export function ScoreChart({ reports }: { reports: ReportSummary[] }) {
  const [active, setActive] = useState<number | null>(null);
  const last = reports.length - 1;
  const x = (index: number) => (last === 0 ? 50 : (index / last) * 100);
  const [oldest, newest] = [reports[0], reports[last]];
  if (!oldest || !newest) return null;
  const shown = active === null ? undefined : reports[active];

  return (
    <figure>
      <div className="flex gap-3">
        <div aria-hidden className="relative h-48 w-7 text-right text-[13px] text-muted">
          {TICKS.map((tick) => (
            <span
              key={tick}
              className="absolute right-0 -translate-y-1/2 tabular-nums"
              style={{ top: `${100 - tick}%` }}
            >
              {tick}
            </span>
          ))}
        </div>
        <div
          className="relative mr-10 ml-2 h-48 grow"
          onPointerMove={(event) => {
            const box = event.currentTarget.getBoundingClientRect();
            const position = (event.clientX - box.left) / box.width;
            setActive(Math.round(Math.min(1, Math.max(0, position)) * last));
          }}
          onPointerLeave={() => setActive(null)}
        >
          {TICKS.map((tick) => (
            <div
              key={tick}
              className="absolute inset-x-0 border-t border-line"
              style={{ top: `${100 - tick}%` }}
            />
          ))}
          {active !== null && (
            <div
              className="absolute inset-y-0 border-l border-muted"
              style={{ left: `${x(active)}%` }}
            />
          )}
          <svg
            aria-hidden
            viewBox="0 0 100 100"
            preserveAspectRatio="none"
            className="absolute inset-0 size-full overflow-visible"
          >
            <polyline
              points={reports.map((report, index) => `${x(index)},${100 - report.score}`).join(" ")}
              fill="none"
              stroke="var(--color-accent)"
              strokeWidth={2}
              strokeLinejoin="round"
              strokeLinecap="round"
              vectorEffect="non-scaling-stroke"
            />
          </svg>
          <ol>
            {reports.map((report, index) => (
              <li key={report.exercise_id}>
                <Link
                  to={`/reports/${report.exercise_id}`}
                  aria-label={`${report.score} of 100, ${report.scenario_name}, ${formatDate(report.submitted_at)}`}
                  onFocus={() => setActive(index)}
                  onBlur={() => setActive(null)}
                  className="absolute flex size-6 -translate-1/2 items-center justify-center rounded-full"
                  style={{ left: `${x(index)}%`, top: `${100 - report.score}%` }}
                >
                  <span
                    className={`rounded-full bg-accent ring-2 ring-card ${active === index ? "size-3" : "size-2"}`}
                  />
                </Link>
              </li>
            ))}
          </ol>
          <span
            aria-hidden
            className="absolute left-full ml-3 -translate-y-1/2 font-medium"
            style={{ top: `${100 - newest.score}%` }}
          >
            {newest.score}
          </span>
          {shown && active !== null && (
            <div
              aria-hidden
              className={`pointer-events-none absolute top-2 z-10 w-max max-w-56 rounded border border-line bg-elevated px-3 py-2 ${x(active) > 50 ? "-translate-x-full -ml-3" : "ml-3"}`}
              style={{ left: `${x(active)}%` }}
            >
              <p className="font-semibold">{shown.score} of 100</p>
              <p className="text-muted">{shown.scenario_name}</p>
              <p className="text-muted">{formatDate(shown.submitted_at)}</p>
            </div>
          )}
        </div>
      </div>
      <figcaption className="mt-3 mr-10 ml-12 flex justify-between text-[13px] text-muted">
        <span>{formatDate(oldest.submitted_at)}</span>
        <span>{formatDate(newest.submitted_at)}</span>
      </figcaption>
    </figure>
  );
}
