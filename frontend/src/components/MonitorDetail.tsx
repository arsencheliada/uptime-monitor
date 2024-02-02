import { duration } from "../api";
import { useStore } from "../store";

export const MonitorDetail = () => {
  const m = useStore((s) => s.detail);
  const { toggle, remove, checkNow } = useStore.getState();
  if (!m) return null;

  return (
    <section className="card detail">
      <div className="detail-head">
        <div>
          <h3><span className={`dot ${m.state}`} /> {m.name}</h3>
          <a className="muted" href={m.url} target="_blank" rel="noreferrer">{m.url}</a>
        </div>
        <div className="actions">
          <button onClick={() => checkNow(m.id)} disabled={!m.active}>Check now</button>
          <button onClick={() => toggle(m)}>{m.active ? "Pause" : "Resume"}</button>
          <button className="danger" onClick={() => remove(m.id)}>Delete</button>
        </div>
      </div>
      <div className="numbers">
        <div><span>Uptime 24h</span><b>{m.uptime_24h ?? "–"}{m.uptime_24h !== null && "%"}</b></div>
        <div><span>Uptime 7d</span><b>{m.uptime_7d ?? "–"}{m.uptime_7d !== null && "%"}</b></div>
        <div><span>Avg response</span><b>{m.avg_response_ms_24h ?? "–"}{m.avg_response_ms_24h !== null && " ms"}</b></div>
        <div><span>Interval</span><b>{m.interval_seconds >= 60 ? `${m.interval_seconds / 60} min` : `${m.interval_seconds} s`}</b></div>
      </div>
      <h4>Incidents</h4>
      {m.incidents.length === 0 ? <p className="muted">No incidents.</p> : (
        <ul className="incidents">
          {m.incidents.map((i) => (
            <li key={i.id} className={i.resolved_at ? "" : "open"}>
              <span>{i.cause}</span>
              <span className="muted">{new Date(`${i.started_at}Z`).toLocaleString("uk-UA")}</span>
              <span>{i.resolved_at ? `lasted ${duration(i.duration_seconds)}` : `ongoing ${duration(i.duration_seconds)}`}</span>
            </li>
          ))}
        </ul>
      )}
      <h4>Recent checks</h4>
      <ul className="checks">
        {m.checks.slice(0, 15).map((c) => (
          <li key={c.checked_at + c.response_ms} className={c.ok ? "ok" : "fail"}>
            <span className="muted">{new Date(`${c.checked_at}Z`).toLocaleTimeString("uk-UA")}</span>
            <span>{c.ok ? `${c.status_code} OK` : c.error}</span>
            <span className="num">{c.response_ms !== null ? `${c.response_ms} ms` : ""}</span>
          </li>
        ))}
      </ul>
    </section>
  );
};
