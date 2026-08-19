import type { MachineStatus } from "../types";

const STATUS_CONFIG: Record<MachineStatus, { label: string; dot: string; bg: string; fg: string }> = {
  running: { label: "RUNNING", dot: "bg-status-running", bg: "bg-status-running-dim", fg: "text-status-running" },
  warning: { label: "WARNING", dot: "bg-status-warning", bg: "bg-status-warning-dim", fg: "text-status-warning" },
  down: { label: "DOWN", dot: "bg-status-down", bg: "bg-status-down-dim", fg: "text-status-down" },
};

export function StatusBadge({ status }: { status: MachineStatus }) {
  const cfg = STATUS_CONFIG[status];
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-sm px-2 py-0.5 text-xs font-mono-data tracking-wide ${cfg.bg} ${cfg.fg}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${cfg.dot} ${status === "down" ? "animate-pulse" : ""}`} />
      {cfg.label}
    </span>
  );
}
