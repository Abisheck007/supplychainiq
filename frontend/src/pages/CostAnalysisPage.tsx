
import { useEffect, useMemo, useState } from "react";
import {
  getCostBreakdown,
  getCostHistory,
  getCostSummary,
  getCostTrends,
  type CostBreakdownResponse,
  type CostGroupBy,
  type CostHistoryResponse,
  type CostSummaryResponse,
  type CostTrendsResponse,
  type CostType,
  type CostTrendPoint,
} from "../services/costs";

import "./CostAnalysisPage.css";

const PAGE_SIZE = 10;

const DAY_OPTIONS = [7, 30, 90, 365] as const;

const COST_TYPES: Array<{
  value: "" | CostType;
  label: string;
}> = [
  { value: "", label: "All cost types" },
  { value: "llm", label: "LLM" },
  { value: "tool", label: "Tools" },
  { value: "embedding", label: "Embeddings" },
  { value: "infrastructure", label: "Infrastructure" },
  { value: "workflow", label: "Workflow rollups" },
];

function money(
  value: number | null | undefined
): string {
  if (value == null || !Number.isFinite(value)) {
    return "—";
  }

  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 2,
    maximumFractionDigits: 8,
  }).format(value);
}

function dateTime(
  value: string | null | undefined
): string {
  if (!value) return "—";

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? "—"
    : new Intl.DateTimeFormat("en-IN", {
        dateStyle: "medium",
        timeStyle: "short",
      }).format(date);
}

function shortDate(value: string): string {
  const date = new Date(`${value}T00:00:00Z`);

  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  }).format(date);
}

// ============================================================
// COST TREND CHART
// ============================================================

function CostTrendChart({
  points,
}: {
  points: CostTrendPoint[];
}) {
  const chart = useMemo(() => {
    const left = 64;
    const right = 16;
    const top = 18;
    const bottom = 206;

    const width = 760 - left - right;
    const height = bottom - top;

    const max = Math.max(
      0,
      ...points.map((p) => p.total_spend_usd)
    );

    const range = max > 0 ? max : 1;

    const x = (i: number) =>
      left +
      (i / Math.max(points.length - 1, 1)) * width;

    const y = (value: number) =>
      bottom - (value / range) * height;

    const coordinates = points.map(
      (p, i) => [x(i), y(p.total_spend_usd)] as const
    );

    const line = coordinates
      .map(
        ([px, py]) =>
          `${px.toFixed(2)},${py.toFixed(2)}`
      )
      .join(" ");

    const area = coordinates.length
      ? `M ${left} ${bottom} L ${coordinates
          .map(([px, py]) => `${px} ${py}`)
          .join(" L ")} L ${x(
          points.length - 1
        )} ${bottom} Z`
      : "";

    const labels = [
      0,
      Math.floor((points.length - 1) / 2),
      points.length - 1,
    ].filter(
      (index, position, all) =>
        all.indexOf(index) === position &&
        points[index]
    );

    return {
      left,
      right,
      top,
      bottom,
      max,
      range,
      x,
      y,
      line,
      area,
      labels,
    };
  }, [points]);

  if (
    !points.length ||
    points.every((p) => p.direct_event_count === 0)
  ) {
    return (
      <div className="sci-cost-empty sci-cost-chart-empty">
        No direct cost events in this period.
      </div>
    );
  }

  return (
    <svg
      className="sci-cost-chart"
      viewBox="0 0 760 252"
      role="img"
      aria-label="Daily recorded AI spending in US dollars"
    >
      <defs>
        <linearGradient
          id="sci-cost-area"
          x1="0"
          y1="0"
          x2="0"
          y2="1"
        >
          <stop
            offset="0%"
            stopColor="#3175ec"
            stopOpacity="0.24"
          />
          <stop
            offset="100%"
            stopColor="#3175ec"
            stopOpacity="0.015"
          />
        </linearGradient>
      </defs>

      {[0, 0.5, 1].map((fraction) => {
        const ypos = chart.y(
          fraction * chart.range
        );

        return (
          <g key={fraction}>
            <line
              x1={chart.left}
              x2={760 - chart.right}
              y1={ypos}
              y2={ypos}
              stroke="#e6ecf5"
              strokeDasharray="4 5"
            />
            <text
              x={chart.left - 10}
              y={ypos + 4}
              textAnchor="end"
              className="sci-cost-axis-text"
            >
              {money(fraction * chart.max)}
            </text>
          </g>
        );
      })}

      <path
        d={chart.area}
        fill="url(#sci-cost-area)"
      />

      <polyline
        points={chart.line}
        fill="none"
        stroke="#3175ec"
        strokeWidth="3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />

      {points.map((point, i) => (
        <circle
          key={point.date}
          cx={chart.x(i)}
          cy={chart.y(point.total_spend_usd)}
          r={points.length <= 30 ? 3 : 1.5}
          fill="#3175ec"
        >
          <title>
            {`${point.date}: ${money(
              point.total_spend_usd
            )} (${point.direct_event_count} events)`}
          </title>
        </circle>
      ))}

      {chart.labels.map((i) => (
        <text
          key={i}
          x={chart.x(i)}
          y="242"
          textAnchor={
            i === 0
              ? "start"
              : i === points.length - 1
              ? "end"
              : "middle"
          }
          className="sci-cost-axis-text"
        >
          {shortDate(points[i].date)}
        </text>
      ))}
    </svg>
  );
}

// ============================================================
// COST ANALYSIS PAGE
// ============================================================

export default function CostAnalysisPage() {
  const [days, setDays] = useState<number>(30);

  const [costType, setCostType] =
    useState<"" | CostType>("");

  const [groupBy, setGroupBy] =
    useState<CostGroupBy>("cost_type");

  const [page, setPage] = useState(1);
  const [refreshVersion, setRefreshVersion] = useState(0);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [summary, setSummary] =
    useState<CostSummaryResponse | null>(null);

  const [history, setHistory] =
    useState<CostHistoryResponse | null>(null);

  const [trends, setTrends] =
    useState<CostTrendsResponse | null>(null);

  const [breakdown, setBreakdown] =
    useState<CostBreakdownResponse | null>(null);

  // ============================================================
  // LOAD REAL BACKEND COST DATA
  // ============================================================

  useEffect(() => {
    const controller = new AbortController();

    const filters = {
      days,
      ...(costType ? { cost_type: costType } : {}),
    };

    setLoading(true);
    setError(null);

    Promise.all([
      getCostSummary(filters, controller.signal),

      getCostHistory(
        filters,
        page,
        PAGE_SIZE,
        controller.signal
      ),

      getCostTrends(filters, controller.signal),

      getCostBreakdown(
        filters,
        groupBy,
        controller.signal
      ),
    ])
      .then(
        ([
          nextSummary,
          nextHistory,
          nextTrends,
          nextBreakdown,
        ]) => {
          if (controller.signal.aborted) return;

          setSummary(nextSummary);
          setHistory(nextHistory);
          setTrends(nextTrends);
          setBreakdown(nextBreakdown);
        }
      )
      .catch((cause: unknown) => {
        if (controller.signal.aborted) return;

        setError(
          cause instanceof Error
            ? cause.message
            : "Unable to load cost analytics."
        );

        setSummary(null);
        setHistory(null);
        setTrends(null);
        setBreakdown(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });

    return () => controller.abort();
  }, [
    days,
    costType,
    groupBy,
    page,
    refreshVersion,
  ]);

  const maxBreakdown = Math.max(
    0,
    ...(breakdown?.items.map(
      (item) => item.total_spend_usd
    ) ?? [])
  );

  const totalPages =
    history?.pagination.total_pages ?? 0;

  return (
    <main className="sci-cost-page">
      {/* PAGE HEADER */}

      <header className="sci-cost-header">
        <div>
          <div className="sci-cost-eyebrow">
            OPERATIONS / FINANCIAL INTELLIGENCE
          </div>

          <h1>Cost Analysis</h1>

          <p>
            Monitor recorded AI operating costs,
            usage trends, and workflow rollups.
          </p>
        </div>

        <button
          type="button"
          className="sci-cost-button sci-cost-refresh"
          disabled={loading}
          onClick={() =>
            setRefreshVersion((v) => v + 1)
          }
        >
          <span aria-hidden="true">↻</span>{" "}
          {loading ? "Loading…" : "Refresh"}
        </button>
      </header>

      {/* FILTERS */}

      <section
        className="sci-cost-toolbar"
        aria-label="Cost analysis filters"
      >
        <label>
          <span>Time range</span>

          <select
            value={days}
            onChange={(e) => {
              setDays(Number(e.target.value));
              setPage(1);
            }}
          >
            {DAY_OPTIONS.map((value) => (
              <option key={value} value={value}>
                Last {value} days
              </option>
            ))}
          </select>
        </label>

        <label>
          <span>Cost type</span>

          <select
            value={costType}
            onChange={(e) => {
              setCostType(
                e.target.value as "" | CostType
              );
              setPage(1);
            }}
          >
            {COST_TYPES.map((item) => (
              <option
                key={item.value}
                value={item.value}
              >
                {item.label}
              </option>
            ))}
          </select>
        </label>

        <label>
          <span>Breakdown by</span>

          <select
            value={groupBy}
            onChange={(e) =>
              setGroupBy(
                e.target.value as CostGroupBy
              )
            }
          >
            <option value="cost_type">
              Cost type
            </option>
            <option value="model">
              Model
            </option>
            <option value="workflow">
              Workflow
            </option>
          </select>
        </label>
      </section>

      {/* API ERRORS */}

      {error && (
        <div
          className="sci-cost-error"
          role="alert"
        >
          <strong>
            Could not load cost data.
          </strong>{" "}
          {error}

          <button
            type="button"
            onClick={() =>
              setRefreshVersion((v) => v + 1)
            }
          >
            Try again
          </button>
        </div>
      )}

      {/* LOADING / DASHBOARD */}

      {loading && !summary ? (
        <div
          className="sci-cost-loading"
          role="status"
        >
          Loading cost analysis from SupplyChainIQ…
        </div>
      ) : summary &&
        history &&
        trends &&
        breakdown ? (
        <div
          className={
            loading
              ? "sci-cost-content sci-cost-updating"
              : "sci-cost-content"
          }
          aria-busy={loading}
        >
          {/* KPI CARDS */}

          <section
            className="sci-cost-kpis"
            aria-label="Cost summary"
          >
            <article className="sci-cost-kpi">
              <span>Total AI spend</span>

              <strong>
                {money(summary.total_spend_usd)}
              </strong>

              <small>
                Direct recorded costs only
              </small>
            </article>

            <article className="sci-cost-kpi">
              <span>Direct events</span>

              <strong>
                {summary.direct_event_count.toLocaleString()}
              </strong>

              <small>
                {summary.record_count.toLocaleString()}{" "}
                records in period
              </small>
            </article>

            <article className="sci-cost-kpi">
              <span>Average event cost</span>

              <strong>
                {money(
                  summary.average_direct_event_usd
                )}
              </strong>

              <small>
                Per direct cost event
              </small>
            </article>

            <article className="sci-cost-kpi">
              <span>Workflow rollups</span>

              <strong>
                {money(
                  summary.workflow_rollup_usd
                )}
              </strong>

              <small>
                {summary.rollup_count.toLocaleString()}{" "}
                rollup records · not added twice
              </small>
            </article>
          </section>

          {/* EXCLUDED RECORDS */}

          {summary.excluded_amount_count > 0 && (
            <p className="sci-cost-notice">
              {summary.excluded_amount_count}{" "}
              record(s) have missing, invalid,
              or non-USD amounts and are excluded
              from spending totals.
            </p>
          )}

          {/* CHART AND BREAKDOWN */}

          <div className="sci-cost-visuals">
            <section className="sci-cost-panel sci-cost-trend-panel">
              <div className="sci-cost-panel-heading">
                <div>
                  <h2>Daily cost trends</h2>

                  <p>
                    Recorded direct spending · USD ·
                    UTC days
                  </p>
                </div>

                <span className="sci-cost-chip">
                  {days} days
                </span>
              </div>

              <CostTrendChart
                points={trends.points}
              />
            </section>

            <section className="sci-cost-panel sci-cost-breakdown-panel">
              <div className="sci-cost-panel-heading">
                <div>
                  <h2>Cost breakdown</h2>

                  <p>
                    Grouped by{" "}
                    {groupBy.replace("_", " ")}
                  </p>
                </div>
              </div>

              {breakdown.items.length === 0 ? (
                <div className="sci-cost-empty">
                  No cost records found.
                </div>
              ) : (
                <div className="sci-cost-breakdown-list">
                  {breakdown.items.map((item) => (
                    <div
                      className="sci-cost-breakdown-row"
                      key={item.name}
                    >
                      <div className="sci-cost-breakdown-top">
                        <span title={item.name}>
                          {item.name}
                        </span>

                        <strong>
                          {money(
                            item.total_spend_usd
                          )}
                        </strong>
                      </div>

                      <div className="sci-cost-track">
                        <div
                          style={{
                            width: `${
                              maxBreakdown
                                ? Math.max(
                                    0,
                                    (item.total_spend_usd /
                                      maxBreakdown) *
                                      100
                                  )
                                : 0
                            }%`,
                          }}
                        />
                      </div>

                      <small>
                        {item.direct_event_count}{" "}
                        direct events
                        {item.workflow_rollup_usd > 0
                          ? ` · ${money(
                              item.workflow_rollup_usd
                            )} rollups`
                          : ""}
                      </small>
                    </div>
                  ))}
                </div>
              )}
            </section>
          </div>

          {/* COST HISTORY */}

          <section className="sci-cost-panel sci-cost-history-panel">
            <div className="sci-cost-panel-heading">
              <div>
                <h2>Cost history</h2>

                <p>
                  Tenant-scoped records · newest first
                </p>
              </div>

              <span className="sci-cost-chip">
                {history.pagination.total.toLocaleString()}{" "}
                records
              </span>
            </div>

            {history.items.length === 0 ? (
              <div className="sci-cost-empty">
                No cost records match this time range
                and filter. Records will appear here
                once costs are saved.
              </div>
            ) : (
              <div className="sci-cost-table-wrap">
                <table className="sci-cost-table">
                  <thead>
                    <tr>
                      <th>Date</th>
                      <th>Type</th>
                      <th>Model / workflow</th>
                      <th>Amount (USD)</th>
                      <th>Record</th>
                    </tr>
                  </thead>

                  <tbody>
                    {history.items.map((item) => (
                      <tr key={item.record_id}>
                        <td>
                          {dateTime(item.created_at)}
                        </td>

                        <td>
                          <span
                            className={
                              item.is_rollup
                                ? "sci-cost-pill sci-cost-pill-rollup"
                                : "sci-cost-pill"
                            }
                          >
                            {item.cost_type}
                            {item.is_rollup
                              ? " · rollup"
                              : ""}
                          </span>
                        </td>

                        <td
                          className="sci-cost-identifier"
                          title={
                            item.model_name ||
                            item.workflow_id ||
                            "Unattributed"
                          }
                        >
                          {item.model_name ||
                            item.workflow_id ||
                            "Unattributed"}
                        </td>

                        <td className="sci-cost-amount">
                          {item.valid_amount ? (
                            money(item.amount_usd)
                          ) : (
                            <span className="sci-cost-muted">
                              Unpriced
                            </span>
                          )}
                        </td>

                        <td
                          className="sci-cost-identifier"
                          title={item.record_id}
                        >
                          {item.record_id.slice(0, 8)}…
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {/* PAGINATION */}

            <div className="sci-cost-pagination">
              <span>
                Page {history.pagination.page} of{" "}
                {Math.max(1, totalPages)}
              </span>

              <div>
                <button
                  type="button"
                  disabled={loading || page <= 1}
                  onClick={() =>
                    setPage((p) => p - 1)
                  }
                >
                  Previous
                </button>

                <button
                  type="button"
                  disabled={
                    loading || page >= totalPages
                  }
                  onClick={() =>
                    setPage((p) => p + 1)
                  }
                >
                  Next
                </button>
              </div>
            </div>
          </section>

          <p className="sci-cost-footer-note">
            Recorded estimates, not reconciled provider
            invoices. Workflow rollups are displayed
            separately and excluded from total AI spend.
            All amounts are USD.
          </p>
        </div>
      ) : null}
    </main>
  );
}
