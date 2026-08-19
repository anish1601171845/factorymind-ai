import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import api from "../services/api";
import type { Incident, Investigation, Machine, SensorSeries } from "../types";
import { SensorChart } from "../components/SensorChart";
import { InvestigationPanel } from "../components/InvestigationPanel";
import { AgentTrace } from "../components/AgentTrace";

export function IncidentDetail() {
  const { id } = useParams<{ id: string }>();
  const [incident, setIncident] = useState<Incident | null>(null);
  const [machine, setMachine] = useState<Machine | null>(null);
  const [sensors, setSensors] = useState<SensorSeries[]>([]);
  const [investigation, setInvestigation] = useState<Investigation | null>(null);
  const [trace, setTrace] = useState<Awaited<ReturnType<typeof api.getInvestigationTrace>>>([]);
  const [investigating, setInvestigating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    api.getIncident(id).then((inc) => {
      setIncident(inc);
      api.getMachine(inc.machine_id).then(setMachine);
      api.getMachineSensors(inc.machine_id, 48).then(setSensors);
    });
  }, [id]);

  async function runInvestigation() {
    if (!incident) return;
    setInvestigating(true);
    setError(null);
    try {
      const inv = await api.investigateIncident(incident.id);
      setInvestigation(inv);
      const t = await api.getInvestigationTrace(inv.id);
      setTrace(t);
    } catch (e) {
      const msg = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ?? "Investigation failed.";
      setError(msg);
    } finally {
      setInvestigating(false);
    }
  }

  if (!incident || !machine) return <div className="p-6 text-text-muted">Loading...</div>;

  return (
    <div className="grid grid-cols-1 gap-4 p-6 lg:grid-cols-[280px_1fr_360px]">
      {/* LEFT: incident information */}
      <div className="space-y-4">
        <div className="panel rounded-sm p-4">
          <div className="text-xs uppercase tracking-wider text-text-muted">Incident</div>
          <div className="mt-1 font-mono-data text-lg font-semibold text-status-down">{incident.incident_code}</div>
          <div className="mt-2 text-sm text-text-secondary">{incident.description}</div>
          <dl className="mt-4 space-y-2 text-sm">
            <div className="flex justify-between">
              <dt className="text-text-muted">Machine</dt>
              <dd className="font-mono-data text-text-primary">{machine.machine_code}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-text-muted">Started</dt>
              <dd className="text-text-primary">{new Date(incident.started_at).toLocaleString()}</dd>
            </div>
            {incident.ended_at && (
              <div className="flex justify-between">
                <dt className="text-text-muted">Duration</dt>
                <dd className="text-text-primary">
                  {Math.round((new Date(incident.ended_at).getTime() - new Date(incident.started_at).getTime()) / 60000)} min
                </dd>
              </div>
            )}
            <div className="flex justify-between">
              <dt className="text-text-muted">Type</dt>
              <dd className="text-text-primary">{incident.incident_type.replace(/_/g, " ")}</dd>
            </div>
          </dl>
        </div>

        {!investigation && (
          <button
            onClick={runInvestigation}
            disabled={investigating}
            className="w-full rounded-sm bg-signal-amber px-4 py-2.5 font-mono-data text-sm font-semibold text-graphite-950 transition-opacity hover:opacity-90 disabled:opacity-50"
          >
            {investigating ? "INVESTIGATING..." : "RUN INVESTIGATION"}
          </button>
        )}
        {error && (
          <div className="rounded-sm border border-status-down/40 bg-status-down-dim p-3 text-xs text-status-down">{error}</div>
        )}

        {trace.length > 0 && <AgentTrace runs={trace} />}
      </div>

      {/* CENTER: sensor charts */}
      <div className="space-y-4">
        <div className="text-xs uppercase tracking-wider text-text-muted">Sensor Readings (48h window)</div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          {sensors.map((s) => (
            <SensorChart key={s.sensor_type} series={s} />
          ))}
        </div>
      </div>

      {/* RIGHT: AI investigation */}
      <div>
        <div className="mb-2 text-xs uppercase tracking-wider text-text-muted">AI Investigation</div>
        {investigation ? (
          <InvestigationPanel investigation={investigation} />
        ) : (
          <div className="panel rounded-sm p-5 text-sm text-text-muted">
            No investigation run yet. Click "Run Investigation" to gather evidence and generate a root-cause hypothesis.
          </div>
        )}
      </div>
    </div>
  );
}
