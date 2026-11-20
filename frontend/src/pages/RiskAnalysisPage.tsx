
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  BarChart3,
  CheckCircle2,
  Clock3,
  Plus,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Truck,
  X,
} from "lucide-react";

import {
  createRiskScenario,
  getRiskAssessments,
  getRiskRecommendations,
  getRiskScenarios,
  getRiskSummary,
  runRiskAssessment,
  type CreateRiskScenarioPayload,
  type RiskAssessment,
  type RiskItem,
  type RiskScenario,
  type RiskSeverity,
} from "../services/api";

import "./risk-analysis.css";

type SeverityFilter = "all" | RiskSeverity;

const emptySeverity = {
  low: 0,
  medium: 0,
  high: 0,
  critical: 0,
};

const initialScenario: CreateRiskScenarioPayload = {
  name: "",
  description: "",
  category: "supplier",
  resource_type: "supplier",
  resource_id: "",
  probability: 3,
  impact: 3,
  assumptions: {
    disruption_duration_days: 7,
    alternative_supplier_available: false,
  },
};

function formatDate(value?: string | null) {
  if (!value) return "Not available";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return value;

  return date.toLocaleString();
}

function severityClass(value?: string) {
  return (value || "low").toLowerCase();
}

function SeverityBadge({ severity }: { severity: string }) {
  return (
    <span className={`risk-severity risk-severity-${severityClass(severity)}`}>
      {severity}
    </span>
  );
}

function MetricCard({
  label,
  value,
  detail,
  icon: Icon,
  tone,
}: {
  label: string;
  value: number;
  detail: string;
  icon: typeof ShieldAlert;
  tone: string;
}) {
  return (
    <div className="risk-metric-card">
      <div className={`risk-metric-icon ${tone}`}>
        <Icon size={20} />
      </div>
      <div className="risk-metric-content">
        <span>{label}</span>
        <strong>{value}</strong>
        <small>{detail}</small>
      </div>
    </div>
  );
}

export default function RiskAnalysisPage() {
  const [summary, setSummary] = useState({
    total_risks: 0,
    severity_summary: { ...emptySeverity },
    category_summary: {} as Record<string, number>,
    assessment_id: null as string | null,
    created_at: null as string | null,
    has_assessment: false,
  });

  const [assessments, setAssessments] = useState<RiskAssessment[]>([]);
  const [scenarios, setScenarios] = useState<RiskScenario[]>([]);
  const [recommendations, setRecommendations] = useState<
    Array<Record<string, unknown>>
  >([]);
  const [selectedAssessment, setSelectedAssessment] =
    useState<RiskAssessment | null>(null);

  const [severityFilter, setSeverityFilter] =
    useState<SeverityFilter>("all");

  const [loading, setLoading] = useState(true);
  const [runningAssessment, setRunningAssessment] = useState(false);
  const [savingScenario, setSavingScenario] = useState(false);
  const [showScenarioForm, setShowScenarioForm] = useState(false);
  const [scenarioForm, setScenarioForm] = useState(initialScenario);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadRiskData = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const [summaryResult, assessmentResult, scenarioResult] =
        await Promise.all([
          getRiskSummary(),
          getRiskAssessments(20, 0),
          getRiskScenarios(20, 0),
        ]);

      const currentSummary = {
        total_risks: summaryResult.total_risks ?? 0,
        severity_summary: {
          ...emptySeverity,
          ...(summaryResult.severity_summary ?? {}),
        },
        category_summary: summaryResult.category_summary ?? {},
        assessment_id: summaryResult.assessment_id ?? null,
        created_at: summaryResult.created_at ?? null,
        has_assessment: summaryResult.has_assessment ?? false,
      };

      setSummary(currentSummary);
      setAssessments(assessmentResult.assessments ?? []);
      setScenarios(scenarioResult.scenarios ?? []);

      const latestAssessment =
        assessmentResult.assessments?.[0] ?? null;

      setSelectedAssessment((previous) => {
        if (
          previous &&
          previous.assessment_id === latestAssessment?.assessment_id
        ) {
          return previous;
        }

        return latestAssessment;
      });

      const recommendationResult = await getRiskRecommendations(
        currentSummary.assessment_id ?? undefined
      );

      setRecommendations(recommendationResult.recommendations ?? []);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load risk analysis data."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadRiskData();
  }, [loadRiskData]);

  const activeAssessment = selectedAssessment;
  const riskItems = activeAssessment?.risks ?? [];

  const filteredRisks = useMemo(() => {
    if (severityFilter === "all") return riskItems;

    return riskItems.filter(
      (risk) =>
        risk.severity.toLowerCase() === severityFilter
    );
  }, [riskItems, severityFilter]);

  const handleRunAssessment = async () => {
    setRunningAssessment(true);
    setError("");
    setSuccess("");

    try {
      const result = await runRiskAssessment();

      setSuccess(
        result.message || "Risk assessment completed successfully."
      );

      await loadRiskData();

      if (result.assessment) {
        setSelectedAssessment(result.assessment);
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Risk assessment failed."
      );
    } finally {
      setRunningAssessment(false);
    }
  };

  const handleCreateScenario = async (
    event: React.FormEvent<HTMLFormElement>
  ) => {
    event.preventDefault();
    setSavingScenario(true);
    setError("");
    setSuccess("");

    try {
      const result = await createRiskScenario(scenarioForm);

      setSuccess(
        result.message || "Scenario created successfully."
      );

      setScenarioForm(initialScenario);
      setShowScenarioForm(false);

      const updatedScenarios = await getRiskScenarios(20, 0);
      setScenarios(updatedScenarios.scenarios ?? []);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to create scenario."
      );
    } finally {
      setSavingScenario(false);
    }
  };

  const categoryEntries = Object.entries(summary.category_summary);

  return (
    <main className="risk-page">
      <header className="risk-page-header">
        <div>
          <div className="risk-eyebrow">
            <ShieldAlert size={15} />
            SUPPLY CHAIN INTELLIGENCE
          </div>
          <h1>Risk Analysis</h1>
          <p>
            Identify operational threats, assess business impact and
            simulate potential supply chain disruptions.
          </p>
        </div>

        <div className="risk-header-actions">
          <button
            className="risk-button risk-button-secondary"
            onClick={() => void loadRiskData()}
            disabled={loading}
          >
            <RefreshCw size={16} className={loading ? "risk-spin" : ""} />
            Refresh
          </button>

          <button
            className="risk-button risk-button-primary"
            onClick={handleRunAssessment}
            disabled={runningAssessment || loading}
          >
            <Activity size={16} />
            {runningAssessment ? "Assessing..." : "Run Assessment"}
          </button>
        </div>
      </header>

      {error && (
        <div className="risk-alert risk-alert-error">
          <AlertTriangle size={18} />
          <span>{error}</span>
          <button onClick={() => setError("")} aria-label="Dismiss error">
            <X size={16} />
          </button>
        </div>
      )}

      {success && (
        <div className="risk-alert risk-alert-success">
          <CheckCircle2 size={18} />
          <span>{success}</span>
          <button onClick={() => setSuccess("")} aria-label="Dismiss message">
            <X size={16} />
          </button>
        </div>
      )}

      <section className="risk-metrics-grid">
        <MetricCard
          label="Total Risks"
          value={summary.total_risks}
          detail="Detected in latest assessment"
          icon={ShieldAlert}
          tone="risk-icon-blue"
        />
        <MetricCard
          label="Critical Risks"
          value={summary.severity_summary.critical}
          detail="Require immediate attention"
          icon={AlertTriangle}
          tone="risk-icon-red"
        />
        <MetricCard
          label="High Risks"
          value={summary.severity_summary.high}
          detail="Require mitigation planning"
          icon={Activity}
          tone="risk-icon-orange"
        />
        <MetricCard
          label="Scenarios"
          value={scenarios.length}
          detail="Saved simulations"
          icon={BarChart3}
          tone="risk-icon-purple"
        />
      </section>

      <section className="risk-overview-grid">
        <div className="risk-panel">
          <div className="risk-panel-heading">
            <div>
              <h2>Risk Severity Overview</h2>
              <p>Distribution from the latest assessment</p>
            </div>
            <span className="risk-panel-icon">
              <BarChart3 size={18} />
            </span>
          </div>

          {loading ? (
            <div className="risk-empty-state">Loading severity data...</div>
          ) : (
            <div className="risk-severity-list">
              {(
                ["critical", "high", "medium", "low"] as RiskSeverity[]
              ).map((severity) => {
                const count = summary.severity_summary[severity] ?? 0;
                const percentage =
                  summary.total_risks > 0
                    ? (count / summary.total_risks) * 100
                    : 0;

                return (
                  <div className="risk-severity-row" key={severity}>
                    <div className="risk-severity-label">
                      <SeverityBadge severity={severity} />
                      <strong>{count}</strong>
                    </div>
                    <div className="risk-progress-track">
                      <div
                        className={`risk-progress-fill risk-fill-${severity}`}
                        style={{ width: `${percentage}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          <div className="risk-panel-footer">
            Last assessment: {formatDate(summary.created_at)}
          </div>
        </div>

        <div className="risk-panel">
          <div className="risk-panel-heading">
            <div>
              <h2>Risk Categories</h2>
              <p>Detected risk distribution by category</p>
            </div>
            <span className="risk-panel-icon">
              <Truck size={18} />
            </span>
          </div>

          {categoryEntries.length === 0 ? (
            <div className="risk-empty-state">
              No category data available yet.
            </div>
          ) : (
            <div className="risk-category-list">
              {categoryEntries.map(([category, count]) => (
                <div className="risk-category-row" key={category}>
                  <span>{category.replaceAll("_", " ")}</span>
                  <strong>{count}</strong>
                </div>
              ))}
            </div>
          )}

          <div className="risk-panel-footer">
            {summary.has_assessment
              ? `Assessment ID: ${summary.assessment_id}`
              : "Run an assessment to populate categories."}
          </div>
        </div>
      </section>

      <section className="risk-panel risk-register-panel">
        <div className="risk-panel-heading risk-register-heading">
          <div>
            <h2>Risk Register</h2>
            <p>
              {activeAssessment
                ? `Assessment ${activeAssessment.assessment_id}`
                : "Risks identified by the assessment engine"}
            </p>
          </div>

          <div className="risk-filter">
            <label htmlFor="risk-severity-filter">Severity</label>
            <select
              id="risk-severity-filter"
              value={severityFilter}
              onChange={(event) =>
                setSeverityFilter(event.target.value as SeverityFilter)
              }
            >
              <option value="all">All risks</option>
              <option value="critical">Critical</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
          </div>
        </div>

        {assessments.length > 0 && (
          <div className="risk-assessment-select">
            <label htmlFor="risk-assessment-history">
              Assessment history
            </label>
            <select
              id="risk-assessment-history"
              value={activeAssessment?.assessment_id ?? ""}
              onChange={(event) => {
                const selected = assessments.find(
                  (item) => item.assessment_id === event.target.value
                );

                setSelectedAssessment(selected ?? null);
              }}
            >
              {assessments.map((assessment) => (
                <option
                  key={assessment.assessment_id}
                  value={assessment.assessment_id}
                >
                  {assessment.assessment_id} —{" "}
                  {formatDate(assessment.created_at)}
                </option>
              ))}
            </select>
          </div>
        )}

        {loading ? (
          <div className="risk-empty-state">Loading risk register...</div>
        ) : filteredRisks.length === 0 ? (
          <div className="risk-empty-state risk-empty-large">
            <ShieldAlert size={30} />
            <strong>No risks found</strong>
            <span>
              {activeAssessment
                ? "No risks match this severity filter."
                : "Run a risk assessment to identify supply chain risks."}
            </span>
          </div>
        ) : (
          <div className="risk-table-wrap">
            <table className="risk-table">
              <thead>
                <tr>
                  <th>Risk</th>
                  <th>Category</th>
                  <th>Resource</th>
                  <th>Probability</th>
                  <th>Impact</th>
                  <th>Score</th>
                  <th>Severity</th>
                </tr>
              </thead>
              <tbody>
                {filteredRisks.map((risk: RiskItem, index) => (
                  <tr key={`${risk.resource_id}-${index}`}>
                    <td>
                      <strong>{risk.title}</strong>
                      <small>{risk.description}</small>
                    </td>
                    <td className="risk-capitalize">{risk.category}</td>
                    <td>
                      <strong>{risk.resource_id || "—"}</strong>
                      <small>{risk.resource_type || "—"}</small>
                    </td>
                    <td>{risk.probability}/5</td>
                    <td>{risk.impact}/5</td>
                    <td>
                      <strong>{risk.risk_score}</strong>
                    </td>
                    <td>
                      <SeverityBadge severity={risk.severity} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="risk-bottom-grid">
        <div className="risk-panel">
          <div className="risk-panel-heading">
            <div>
              <h2>Mitigation Recommendations</h2>
              <p>Suggested actions from the recommendation engine</p>
            </div>
            <Sparkles size={19} className="risk-heading-accent" />
          </div>

          {recommendations.length === 0 ? (
            <div className="risk-empty-state">
              No recommendations available for the current assessment.
            </div>
          ) : (
            <div className="risk-recommendation-list">
              {recommendations.map((recommendation, index) => {
                const title =
                  recommendation.title ??
                  recommendation.recommendation ??
                  recommendation.description ??
                  recommendation.action ??
                  recommendation.message ??
                  JSON.stringify(recommendation);

                return (
                  <div className="risk-recommendation-item" key={index}>
                    <span>{index + 1}</span>
                    <p>{String(title)}</p>
                    <ArrowUpRight size={16} />
                  </div>
                );
              })}
            </div>
          )}
        </div>

        <div className="risk-panel">
          <div className="risk-panel-heading">
            <div>
              <h2>Scenario Simulation</h2>
              <p>Model hypothetical supply chain disruptions</p>
            </div>
            <button
              className="risk-button risk-button-primary risk-button-small"
              onClick={() => setShowScenarioForm((value) => !value)}
            >
              {showScenarioForm ? <X size={15} /> : <Plus size={15} />}
              {showScenarioForm ? "Close" : "New Scenario"}
            </button>
          </div>

          {showScenarioForm && (
            <form
              className="risk-scenario-form"
              onSubmit={handleCreateScenario}
            >
              <label>
                Scenario name
                <input
                  required
                  value={scenarioForm.name}
                  onChange={(event) =>
                    setScenarioForm({
                      ...scenarioForm,
                      name: event.target.value,
                    })
                  }
                  placeholder="Supplier disruption scenario"
                />
              </label>

              <label>
                Description
                <textarea
                  required
                  value={scenarioForm.description}
                  onChange={(event) =>
                    setScenarioForm({
                      ...scenarioForm,
                      description: event.target.value,
                    })
                  }
                  placeholder="Describe the potential disruption..."
                  rows={2}
                />
              </label>

              <div className="risk-form-row">
                <label>
                  Category
                  <select
                    value={scenarioForm.category}
                    onChange={(event) =>
                      setScenarioForm({
                        ...scenarioForm,
                        category: event.target.value,
                        resource_type: event.target.value,
                      })
                    }
                  >
                    <option value="supplier">Supplier</option>
                    <option value="inventory">Inventory</option>
                    <option value="procurement">Procurement</option>
                    <option value="logistics">Logistics</option>
                  </select>
                </label>

                <label>
                  Resource ID
                  <input
                    required
                    value={scenarioForm.resource_id}
                    onChange={(event) =>
                      setScenarioForm({
                        ...scenarioForm,
                        resource_id: event.target.value,
                      })
                    }
                    placeholder="SUP-1001"
                  />
                </label>
              </div>

              <div className="risk-form-row">
                <label>
                  Probability (1–5)
                  <input
                    type="number"
                    min="1"
                    max="5"
                    required
                    value={scenarioForm.probability}
                    onChange={(event) =>
                      setScenarioForm({
                        ...scenarioForm,
                        probability: Number(event.target.value),
                      })
                    }
                  />
                </label>

                <label>
                  Impact (1–5)
                  <input
                    type="number"
                    min="1"
                    max="5"
                    required
                    value={scenarioForm.impact}
                    onChange={(event) =>
                      setScenarioForm({
                        ...scenarioForm,
                        impact: Number(event.target.value),
                      })
                    }
                  />
                </label>
              </div>

              <label>
                Disruption duration (days)
                <input
                  type="number"
                  min="1"
                  value={scenarioForm.assumptions.disruption_duration_days}
                  onChange={(event) =>
                    setScenarioForm({
                      ...scenarioForm,
                      assumptions: {
                        ...scenarioForm.assumptions,
                        disruption_duration_days: Number(event.target.value),
                      },
                    })
                  }
                />
              </label>

              <label className="risk-checkbox-label">
                <input
                  type="checkbox"
                  checked={
                    scenarioForm.assumptions.alternative_supplier_available
                  }
                  onChange={(event) =>
                    setScenarioForm({
                      ...scenarioForm,
                      assumptions: {
                        ...scenarioForm.assumptions,
                        alternative_supplier_available: event.target.checked,
                      },
                    })
                  }
                />
                Alternative supplier available
              </label>

              <button
                type="submit"
                className="risk-button risk-button-primary"
                disabled={savingScenario}
              >
                {savingScenario ? "Creating..." : "Create Scenario"}
              </button>
            </form>
          )}

          <div className="risk-scenario-list">
            {scenarios.length === 0 ? (
              <div className="risk-empty-state">
                No scenarios created yet.
              </div>
            ) : (
              scenarios.slice(0, 5).map((scenario) => (
                <div
                  className="risk-scenario-item"
                  key={scenario.scenario_id}
                >
                  <div className="risk-scenario-icon">
                    <Clock3 size={17} />
                  </div>
                  <div className="risk-scenario-info">
                    <strong>{scenario.name}</strong>
                    <span>
                      {scenario.scenario_id} ·{" "}
                      {formatDate(scenario.created_at)}
                    </span>
                  </div>
                  <SeverityBadge severity={scenario.severity} />
                </div>
              ))
            )}
          </div>
        </div>
      </section>

      <footer className="risk-page-footer">
        <span>
          <span className="risk-live-dot" />
          Risk engine connected
        </span>
        <span>
          {assessments.length} assessment records · {scenarios.length} scenarios
        </span>
      </footer>
    </main>
  );
}
