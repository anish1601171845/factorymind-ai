import type { AgentRun } from "../types";

function formatTime(ts: string) {
  return new Date(ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export function AgentTrace({ runs }: { runs: AgentRun[] }) {
  if (runs.length === 0) {
    return <div className="text-sm text-text-muted">No trace recorded yet.</div>;
  }

  return (
    <div className="panel rounded-sm p-4">
      <div className="mb-2 text-xs uppercase tracking-wider text-text-muted">Agent Trace</div>
      <div className="font-mono-data text-[13px] leading-relaxed">
        {runs.map((run, i) => (
          <div key={i} className="flex items-center gap-3 border-b border-hairline py-1.5 last:border-0">
            <span className="text-text-muted">{formatTime(run.timestamp)}</span>
            <span className="flex-1 text-text-primary">{run.agent}</span>
            {run.tool && <span className="text-text-muted">{run.tool}</span>}
            {run.latency_ms !== null && <span className="text-text-muted">{run.latency_ms}ms</span>}
            <span className={run.error ? "text-status-down" : "text-status-running"}>{run.error ? "\u2717" : "\u2713"}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
