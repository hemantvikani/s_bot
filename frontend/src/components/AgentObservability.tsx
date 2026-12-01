import { useCallback, useEffect, useState } from "react";
import { AgentObservabilityResponse, fetchAgentObservability } from "../api/client";

const eventLabels: Record<string, string> = {
  action_selected: "Action selected",
  incident_bmc_auth_succeeded: "BMC authentication succeeded",
  incident_bmc_auth_failed: "BMC authentication failed",
  incident_offer_accepted: "Incident offer accepted",
  incident_offer_declined: "Incident offer declined",
  incident_details_reviewed: "Details reviewed",
  incident_submission_confirmed: "Submission confirmed",
  incident_submission_succeeded: "Submitted to BMC",
  incident_submission_failed: "Submission failed",
};

export function AgentObservability() {
  const [data, setData] = useState<AgentObservabilityResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showObservability, setShowObservability] = useState(false);

  const loadObservability = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await fetchAgentObservability());
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to load agent observability.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (showObservability) {
      void loadObservability();
    }
  }, [loadObservability, showObservability]);

  const cards = data
    ? [
        ["Queries", data.total_queries],
        ["Answers", data.answers],
        ["Clarifications", data.clarifications],
        ["Incident offers", data.incident_offers],
        ["Accepted", data.incidents_accepted],
        ["Reviewed", data.details_reviewed],
        ["Confirmed", data.submissions_confirmed],
        ["Submitted", data.submissions_succeeded],
        ["Failed", data.submissions_failed],
      ] as const
    : [];

  return (
    <section className="agent-observability">
      <div className="agent-observability-header">
        <h2>Agent workflow observability</h2>
        <button
          type="button"
          className="dashboard-insights-button"
          aria-expanded={showObservability}
          aria-controls="agent-observability-content"
          onClick={() => setShowObservability((visible) => !visible)}
        >
          {showObservability ? "Hide agent workflow observability" : "View agent workflow observability"}
        </button>
      </div>

      <div id="agent-observability-content" hidden={!showObservability}>
        {showObservability && (
          <>
            <p>Workflow actions and human-approved incident outcomes from the last {data?.period_days ?? 30} days.</p>
            <button type="button" className="dashboard-insights-button" onClick={() => void loadObservability()} disabled={loading}>
              {loading ? "Refreshing..." : "Refresh"}
            </button>
            {loading && !data ? (
              <p className="dashboard-loading">Loading agent workflow activity...</p>
            ) : error ? (
              <p className="dashboard-error" role="alert">{error}</p>
            ) : data ? (
              <>
                <div className="agent-metric-grid">
                  {cards.map(([label, value]) => (
                    <article className="agent-metric-card" key={label}>
                      <span>{label}</span>
                      <strong>{value}</strong>
                    </article>
                  ))}
                </div>

                <div className="agent-funnel" aria-label="Incident escalation funnel">
                  <h3>Incident escalation funnel</h3>
                  <div className="agent-funnel-steps">
                    {[
                      ["Offered", data.incident_offers],
                      ["Accepted", data.incidents_accepted],
                      ["Reviewed", data.details_reviewed],
                      ["Confirmed", data.submissions_confirmed],
                      ["Submitted", data.submissions_succeeded],
                    ].map(([label, value]) => {
                      const count = Number(value);
                      const max = Math.max(data.incident_offers, 1);
                      return (
                        <div className="agent-funnel-row" key={label}>
                          <span>{label}</span>
                          <div className="agent-funnel-track">
                            <div className="agent-funnel-bar" style={{ width: `${Math.min(Math.max((count / max) * 100, count ? 4 : 0), 100)}%` }} />
                          </div>
                          <strong>{count}</strong>
                        </div>
                      );
                    })}
                  </div>
                </div>

                <div className="agent-events">
                  <h3>Recent workflow events</h3>
                  {data.recent_events.length === 0 ? (
                    <p className="dashboard-empty">No agent workflow events recorded in this period.</p>
                  ) : (
                    <div className="dashboard-table-wrap">
                      <table className="dashboard-table agent-events-table">
                        <thead>
                          <tr>
                            <th>Time</th>
                            <th>Session</th>
                            <th>Workflow</th>
                            <th>Event</th>
                            <th>Action / result</th>
                            <th>Duration</th>
                          </tr>
                        </thead>
                        <tbody>
                          {data.recent_events.map((event) => (
                            <tr key={event.id}>
                              <td>{new Date(event.created_at).toLocaleString()}</td>
                              <td>#{event.session_id}</td>
                              <td>{event.workflow_id.slice(0, 8)}</td>
                              <td>{eventLabels[event.event_type] ?? event.event_type}</td>
                              <td>{event.next_action ?? event.outcome ?? "—"}</td>
                              <td>{event.duration_ms == null ? "—" : `${event.duration_ms} ms`}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
                <p className="agent-privacy-note">This view records workflow actions and outcomes, not chat text, incident form values, credentials, or model reasoning.</p>
              </>
            ) : null}
          </>
        )}
      </div>
    </section>
  );
}
