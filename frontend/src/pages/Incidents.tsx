import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../services/api";
import type { Incident } from "../types";

export function Incidents() {
  const [incidents, setIncidents] = useState<Incident[]>([]);

  useEffect(() => {
    api.getIncidents().then(setIncidents);
  }, []);

  return (
    <div className="p-6">
      <h1 className="font-mono-data text-lg font-semibold tracking-wide text-text-primary">INCIDENTS</h1>
      <div className="mt-4 space-y-2">
        {incidents.map((inc) => (
          <Link key={inc.id} to={`/incidents/${inc.id}`} className="panel flex items-center justify-between rounded-sm p-4 hover:bg-panel-raised">
            <div>
              <div className="font-mono-data text-status-down">{inc.incident_code}</div>
              <div className="mt-1 text-sm text-text-secondary">{inc.description}</div>
            </div>
            <div className="text-right">
              <div className="text-xs uppercase tracking-wider text-text-muted">{inc.status}</div>
              <div className="mt-1 font-mono-data text-xs text-text-muted">{new Date(inc.started_at).toLocaleString()}</div>
            </div>
          </Link>
        ))}
        {incidents.length === 0 && <div className="text-sm text-text-muted">No incidents recorded.</div>}
      </div>
    </div>
  );
}
