import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import api from "../services/api";
import type { Machine, SensorSeries } from "../types";
import { StatusBadge } from "../components/StatusBadge";
import { SensorChart } from "../components/SensorChart";

export function MachineDetail() {
  const { id } = useParams<{ id: string }>();
  const [machine, setMachine] = useState<Machine | null>(null);
  const [sensors, setSensors] = useState<SensorSeries[]>([]);

  useEffect(() => {
    if (!id) return;
    api.getMachine(id).then(setMachine);
    api.getMachineSensors(id, 48).then(setSensors);
  }, [id]);

  if (!machine) return <div className="p-6 text-text-muted">Loading...</div>;

  return (
    <div className="p-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-mono-data text-lg font-semibold tracking-wide text-text-primary">{machine.machine_code}</h1>
          <p className="mt-1 text-sm text-text-secondary">
            {machine.name} &middot; {machine.manufacturer} {machine.model} &middot; {machine.location}
          </p>
        </div>
        <StatusBadge status={machine.status} />
      </div>

      <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {sensors.map((s) => (
          <SensorChart key={s.sensor_type} series={s} />
        ))}
      </div>
    </div>
  );
}
