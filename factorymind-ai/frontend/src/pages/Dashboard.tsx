import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../services/api";
import type { FactoryAnalytics, Incident, Machine } from "../types";
import { KpiCard } from "../components/KpiCard";
import { StatusBadge } from "../components/StatusBadge";

export function Dashboard() {
  const [analytics, setAnalytics] = useState<FactoryAnalytics | null>(null);
  const [machines, setMachines] = useState<Machine[]>([]);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([api.getFactoryAnalytics(), api.getMachines(), api.getIncidents()])
      .then(([a, m, i]) => {
        setAnalytics(a);
        setMachines(m);
        setIncidents(i.slice(0, 6));
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="p-6 text-text-muted">Loading factory state...</div>;

  return (
    <div className="space-y-6 p-6">
      <div>
        <h1 className="font-mono-data text-lg font-semibold tracking-wide text-text-primary">FACTORY OVERVIEW</h1>
        <p className="mt-1 text-sm text-text-muted">Real-time status across all monitored equipment.</p>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-6">
        <KpiCard label="Total Machines" value={analytics?.total_machines ?? 0} />
        <KpiCard label="Running" value={analytics?.running ?? 0} tone="running" />
        <KpiCard label="Warning" value={analytics?.warning ?? 0} tone="warning" />
        <KpiCard label="Down" value={analytics?.down ?? 0} tone="down" />
        <KpiCard label="Active Incidents" value={analytics?.active_incidents ?? 0} tone="down" />
        <KpiCard label="Open Investigations" value={analytics?.open_investigations ?? 0} />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="panel rounded-sm p-4">
          <div className="mb-3 text-xs uppercase tracking-wider text-text-muted">Machine Fleet</div>
          <div className="space-y-1">
            {machines.map((m) => (
              <Link
                key={m.id}
                to={`/machines/${m.id}`}
                className="flex items-center justify-between rounded-sm px-2 py-2 text-sm hover:bg-panel-raised"
              >
                <div>
                  <span className="font-mono-data text-text-primary">{m.machine_code}</span>
                  <span className="ml-2 text-text-muted">{m.name}</span>
                </div>
                <StatusBadge status={m.status} />
              </Link>
            ))}
          </div>
        </div>

        <div className="panel rounded-sm p-4">
          <div className="mb-3 text-xs uppercase tracking-wider text-text-muted">Recent Incidents</div>
          <div className="space-y-1">
            {incidents.length === 0 && <div className="px-2 py-2 text-sm text-text-muted">No incidents recorded.</div>}
            {incidents.map((inc) => (
              <Link
                key={inc.id}
                to={`/incidents/${inc.id}`}
                className="flex items-center justify-between rounded-sm px-2 py-2 text-sm hover:bg-panel-raised"
              >
                <div>
                  <span className="font-mono-data text-text-primary">{inc.incident_code}</span>
                  <span className="ml-2 text-text-muted">{inc.description}</span>
                </div>
                <span className="font-mono-data text-xs text-text-muted">{new Date(inc.started_at).toLocaleString()}</span>
              </Link>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
