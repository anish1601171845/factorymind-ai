import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../services/api";
import type { Machine } from "../types";
import { StatusBadge } from "../components/StatusBadge";

export function Machines() {
  const [machines, setMachines] = useState<Machine[]>([]);

  useEffect(() => {
    api.getMachines().then(setMachines);
  }, []);

  return (
    <div className="p-6">
      <h1 className="font-mono-data text-lg font-semibold tracking-wide text-text-primary">MACHINES</h1>
      <div className="mt-4 panel overflow-hidden rounded-sm">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-hairline text-left text-xs uppercase tracking-wider text-text-muted">
              <th className="px-4 py-3">Code</th>
              <th className="px-4 py-3">Name</th>
              <th className="px-4 py-3">Type</th>
              <th className="px-4 py-3">Location</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody>
            {machines.map((m) => (
              <tr key={m.id} className="border-b border-hairline last:border-0 hover:bg-panel-raised">
                <td className="px-4 py-3">
                  <Link to={`/machines/${m.id}`} className="font-mono-data text-signal-cyan hover:underline">
                    {m.machine_code}
                  </Link>
                </td>
                <td className="px-4 py-3 text-text-primary">{m.name}</td>
                <td className="px-4 py-3 text-text-secondary">{m.machine_type}</td>
                <td className="px-4 py-3 text-text-secondary">{m.location}</td>
                <td className="px-4 py-3">
                  <StatusBadge status={m.status} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
