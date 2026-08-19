export function KpiCard({ label, value, tone = "default" }: { label: string; value: number | string; tone?: "default" | "running" | "warning" | "down" }) {
  const toneClass = {
    default: "text-text-primary",
    running: "text-status-running",
    warning: "text-status-warning",
    down: "text-status-down",
  }[tone];

  return (
    <div className="panel rounded-sm p-4">
      <div className="text-xs uppercase tracking-wider text-text-muted">{label}</div>
      <div className={`mt-1.5 font-mono-data text-3xl font-semibold ${toneClass}`}>{value}</div>
    </div>
  );
}
