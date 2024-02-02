import { useState } from "react";
import { useStore } from "../store";

export const AddMonitor = () => {
  const add = useStore((s) => s.add);
  const [name, setName] = useState("");
  const [url, setUrl] = useState("https://");
  const [interval, setInterval] = useState(60);
  const [keyword, setKeyword] = useState("");

  return (
    <form
      className="card add"
      onSubmit={async (e) => {
        e.preventDefault();
        if (await add({ name, url, interval_seconds: interval, keyword: keyword || null })) {
          setName(""); setUrl("https://"); setKeyword("");
        }
      }}
    >
      <h3>Add monitor</h3>
      <input required placeholder="Name" value={name} onChange={(e) => setName(e.target.value)} />
      <input required type="url" value={url} onChange={(e) => setUrl(e.target.value)} />
      <div className="row">
        <label>Every
          <select value={interval} onChange={(e) => setInterval(Number(e.target.value))}>
            <option value={30}>30 s</option><option value={60}>1 min</option><option value={300}>5 min</option><option value={900}>15 min</option>
          </select>
        </label>
        <label>Must contain
          <input placeholder="optional text" value={keyword} onChange={(e) => setKeyword(e.target.value)} />
        </label>
      </div>
      <button className="primary">Start monitoring</button>
    </form>
  );
};
