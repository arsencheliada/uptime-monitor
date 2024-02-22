import { useEffect } from "react";
import { AddMonitor } from "./components/AddMonitor";
import { MonitorDetail } from "./components/MonitorDetail";
import { MonitorList } from "./components/MonitorList";
import { useStore } from "./store";

export const App = () => {
  const summary = useStore((s) => s.summary);
  const error = useStore((s) => s.error);
  const openIncidents = useStore((s) => s.incidents.filter((i) => !i.resolved_at).length);

  useEffect(() => {
    const { refresh } = useStore.getState();
    refresh().catch(() => useStore.setState({ error: "Cannot reach the API." }));
    const timer = setInterval(() => refresh().catch(() => undefined), 10000);
    return () => clearInterval(timer);
  }, []);

  return (
    <div className="app">
      <header>
        <h1>Uptime</h1>
        {summary && (
          <div className="summary">
            <span className="pill up">{summary.up} up</span>
            <span className={`pill ${summary.down ? "down" : ""}`}>{summary.down} down</span>
            {summary.paused > 0 && <span className="pill">{summary.paused} paused</span>}
            <span className="muted">{summary.queued_jobs} checks in queue</span>
          </div>
        )}
        {openIncidents > 0 && <span className="banner">{openIncidents} ongoing incident{openIncidents > 1 ? "s" : ""}</span>}
      </header>
      {error && <p className="error" onClick={() => useStore.getState().clearError()}>{error}</p>}
      <main>
        <section className="card"><MonitorList /></section>
        <div className="side">
          <AddMonitor />
          <MonitorDetail />
        </div>
      </main>
    </div>
  );
};
