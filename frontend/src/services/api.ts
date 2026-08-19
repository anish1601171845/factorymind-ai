import axios from "axios";
import type {
  AgentRun,
  FactoryAnalytics,
  Incident,
  Investigation,
  InvestigationEvidenceItem,
  Machine,
  RagSearchResult,
  SensorSeries,
} from "../types";

const client = axios.create({ baseURL: "/api" });

export const api = {
  getMachines: () => client.get<Machine[]>("/machines").then((r) => r.data),
  getMachine: (id: string) => client.get<Machine>(`/machines/${id}`).then((r) => r.data),
  getMachineSensors: (id: string, hours = 48) =>
    client.get<SensorSeries[]>(`/machines/${id}/sensors`, { params: { hours } }).then((r) => r.data),

  getIncidents: (statusFilter?: string) =>
    client.get<Incident[]>("/incidents", { params: statusFilter ? { status_filter: statusFilter } : {} }).then((r) => r.data),
  getIncident: (id: string) => client.get<Incident>(`/incidents/${id}`).then((r) => r.data),

  investigateIncident: (incidentId: string) =>
    client.post<Investigation>(`/incidents/${incidentId}/investigate`).then((r) => r.data),
  getInvestigation: (id: string) => client.get<Investigation>(`/investigations/${id}`).then((r) => r.data),
  getInvestigationEvidence: (id: string) =>
    client.get<InvestigationEvidenceItem[]>(`/investigations/${id}/evidence`).then((r) => r.data),
  getInvestigationTrace: (id: string) => client.get<AgentRun[]>(`/investigations/${id}/trace`).then((r) => r.data),

  getFactoryAnalytics: () => client.get<FactoryAnalytics>("/analytics/factory").then((r) => r.data),
  ragSearch: (query: string, machineType?: string) =>
    client.post<RagSearchResult[]>("/rag/search", { query, machine_type: machineType ?? null }).then((r) => r.data),
};

export default api;
