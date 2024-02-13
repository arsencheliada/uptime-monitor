import { ago } from "../api";
import { useStore } from "../store";
import { Sparkline } from "./Sparkline";

export const MonitorList = () => {
  const monitors = useStore((s) => s.monitors);
  const selectedId = useStore((s) => s.selectedId);
  const select = useStore((s) => s.select);

  return (
    <table className="monitors">
      <thead>
        <tr><th /><th>Monitor</th><th>Last 30 checks</th><th className="num">24h</th><th className="num">Avg</th><th>Checked</th></tr>
      </thead>
      <tbody>
        {monitors.map((m) => (
          <tr key={m.id} className={m.id === selectedId ? "active" : ""} onClick={() => select(m.id)}>
            <td><span className={`dot ${m.state}`} title={m.state} /></td>
            <td><strong>{m.name}</strong><div className="muted url">{m.url}</div></td>
            <td><Sparkline values={m.sparkline} /></td>
            <td className="num">{m.uptime_24h !== null ? `${m.uptime_24h}%` : "–"}</td>
            <td className="num">{m.avg_response_ms_24h !== null ? `${m.avg_response_ms_24h} ms` : "–"}</td>
            <td className="muted">{ago(m.last_checked_at)}</td>
          </tr>
        ))}
        {monitors.length === 0 && <tr><td colSpan={6} className="muted">No monitors yet. Add one on the right.</td></tr>}
      </tbody>
    </table>
  );
};
