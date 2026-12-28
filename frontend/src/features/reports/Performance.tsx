import { Link } from "react-router";
import { Panel } from "@/components/common/Panel";
import { SCORE_CATEGORIES } from "@/features/investigations/labels";
import { byCategory, byScenario, RECENT } from "@/features/reports/performance";
import { ScoreChart } from "@/features/reports/ScoreChart";
import type { ReportSummary } from "@/types/api";

const CHART_LIMIT = 40;
const HEAD = "px-4 py-2 font-normal";
const CELL = "px-4 py-2.5";

/** `reports` are ordered from the newest to the oldest. */
export function Performance({ reports }: { reports: ReportSummary[] }) {
  const plotted = reports.slice(0, CHART_LIMIT).reverse();
  const hasRecent = reports.length > RECENT;
  return (
    <div className="space-y-6">
      <Panel title="Scores">
        <div className="space-y-4 p-4">
          {plotted.length > 1 ? (
            <>
              <ScoreChart reports={plotted} />
              <p className="max-w-prose text-muted">
                {reports.length > CHART_LIMIT && `The latest ${CHART_LIMIT} reports are shown. `}
                Each point is one report. Scenarios differ in difficulty, and a repeated scenario is
                easier once you have seen its answers.
              </p>
            </>
          ) : (
            <p className="text-muted">
              You have one report, with {reports[0]?.score} of 100 points. The chart appears after
              the second one.
            </p>
          )}
        </div>
      </Panel>
      <div className="grid items-start gap-6 xl:grid-cols-2">
        <Panel title="Points by category">
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <caption className="sr-only">Share of the possible points, weakest first</caption>
              <thead className="border-b border-line text-muted">
                <tr>
                  <th scope="col" className={HEAD}>
                    Category
                  </th>
                  <th scope="col" className={`${HEAD} text-right`}>
                    All reports
                  </th>
                  {hasRecent && (
                    <th scope="col" className={`${HEAD} text-right`}>
                      Last {RECENT}
                    </th>
                  )}
                </tr>
              </thead>
              <tbody className="divide-y divide-line tabular-nums">
                {byCategory(reports).map(({ category, overall, recent }) => (
                  <tr key={category}>
                    <th scope="row" className={`${CELL} font-normal`}>
                      {SCORE_CATEGORIES[category]}
                    </th>
                    <td className={`${CELL} text-right`}>{overall} %</td>
                    {hasRecent && (
                      <td className={`${CELL} text-right`}>
                        {recent === null ? "–" : `${recent} %`}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
        <Panel title="Scores by scenario">
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead className="border-b border-line text-muted">
                <tr>
                  <th scope="col" className={HEAD}>
                    Scenario
                  </th>
                  {["Attempts", "First", "Latest", "Best"].map((label) => (
                    <th key={label} scope="col" className={`${HEAD} text-right`}>
                      {label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-line tabular-nums">
                {byScenario(reports).map((item) => (
                  <tr key={item.id}>
                    <th scope="row" className={`${CELL} font-normal`}>
                      <Link to={`/scenarios/${item.id}`} className="underline underline-offset-2">
                        {item.name}
                      </Link>
                    </th>
                    {[item.attempts, item.first, item.latest, item.best].map((value, index) => (
                      <td key={index} className={`${CELL} text-right`}>
                        {value}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      </div>
    </div>
  );
}
