import { useEffect, useState } from "react";
import { fetchDashboardInsights } from "../api/client";

interface InsightRow {
  month: string;
  total_users: number;
  active_users: number;
  query_hits: number;
  correct_output: number;
  feedback_captured: number;
  incidents_raised: number;
}

export function DashboardInsights() {
  const [rows, setRows] = useState<InsightRow[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showTable, setShowTable] = useState(false);

  useEffect(() => {
    if (!showTable) {
      return;
    }

    let isMounted = true;

    const loadData = async () => {
      setLoading(true);
      setError(null);

      try {
        const data = await fetchDashboardInsights();
        if (isMounted) {
          setRows(data.rows);
        }
      } catch (err) {
        if (isMounted) {
          setError(err instanceof Error ? err.message : "Unable to load dashboard insights.");
        }
      } finally {
        if (isMounted) {
          setLoading(false);
        }
      }
    };

    // load once when the table is shown; remove automatic polling
    loadData();

    return () => {
      isMounted = false;
    };
  }, [showTable]);

  return (
    <section className="dashboard-insights">
      <div className="dashboard-insights-header">
        <h3>Application insights</h3>
        <button
          type="button"
          className="dashboard-insights-button"
          onClick={() => setShowTable((current) => !current)}
        >
          {showTable ? "Hide application insights" : "View application insights"}
        </button>
      </div>
      {showTable && (
        <>
          {loading ? (
            <p className="dashboard-loading">Loading insights...</p>
          ) : error ? (
            <p className="dashboard-error">{error}</p>
          ) : rows.length === 0 ? (
            <p className="dashboard-empty">No insight data available.</p>
          ) : (
            <div className="dashboard-table-wrap">
              <table className="dashboard-table">
                <thead>
                  <tr>
                    <th>Month</th>
                    <th>Total users</th>
                    <th>Active users</th>
                    <th>Query hits</th>
                    <th>Feedback captured</th>
                    <th>Incidents raised</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row) => (
                    <tr key={row.month}>
                      <td>{row.month}</td>
                      <td>{row.total_users}</td>
                      <td>{row.active_users}</td>
                      <td>{row.query_hits}</td>
                      <td>{row.feedback_captured}</td>
                      <td>{row.incidents_raised}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </section>
  );
}
