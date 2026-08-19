import { Route, Routes } from "react-router-dom";
import { Sidebar } from "./components/Sidebar";
import { Dashboard } from "./pages/Dashboard";
import { Machines } from "./pages/Machines";
import { MachineDetail } from "./pages/MachineDetail";
import { Incidents } from "./pages/Incidents";
import { IncidentDetail } from "./pages/IncidentDetail";
import { Documents } from "./pages/Documents";

function Placeholder({ title }: { title: string }) {
  return (
    <div className="p-6">
      <h1 className="font-mono-data text-lg font-semibold tracking-wide text-text-primary">{title}</h1>
      <p className="mt-2 text-sm text-text-muted">This section is not implemented in the demo build.</p>
    </div>
  );
}

export default function App() {
  return (
    <div className="flex min-h-screen bg-graphite-950">
      <Sidebar />
      <main className="flex-1 overflow-y-auto">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/machines" element={<Machines />} />
          <Route path="/machines/:id" element={<MachineDetail />} />
          <Route path="/incidents" element={<Incidents />} />
          <Route path="/incidents/:id" element={<IncidentDetail />} />
          <Route path="/investigations" element={<Placeholder title="INVESTIGATIONS" />} />
          <Route path="/maintenance" element={<Placeholder title="MAINTENANCE" />} />
          <Route path="/documents" element={<Documents />} />
          <Route path="/analytics" element={<Placeholder title="ANALYTICS" />} />
          <Route path="/evaluations" element={<Placeholder title="AI EVALUATIONS" />} />
          <Route path="/settings" element={<Placeholder title="SETTINGS" />} />
        </Routes>
      </main>
    </div>
  );
}
