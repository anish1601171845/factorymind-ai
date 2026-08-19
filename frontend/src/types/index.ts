export type MachineStatus = "running" | "warning" | "down";

export interface Machine {
  id: string;
  machine_code: string;
  name: string;
  machine_type: string;
  manufacturer: string;
  model: string;
  installation_date: string;
  location: string;
  status: MachineStatus;
}

export interface SensorReadingPoint {
  timestamp: string;
  value: number;
}

export interface SensorSeries {
  sensor_type: string;
  unit: string;
  normal_min: number;
  normal_max: number;
  readings: SensorReadingPoint[];
}

export interface Incident {
  id: string;
  machine_id: string;
  incident_code: string;
  started_at: string;
  ended_at: string | null;
  incident_type: string;
  description: string;
  status: string;
}

export interface RecommendedAction {
  category: string;
  action: string;
  evidence: string;
}

export interface InvestigationReport {
  root_cause: string | null;
  confidence: number;
  confidence_label?: string;
  supporting_evidence: string[];
  contradictory_evidence: string[];
  recommended_actions: RecommendedAction[];
  rationale?: string;
  message?: string;
  verification_failures?: string[];
  generated_at?: string;
}

export interface Investigation {
  id: string;
  incident_id: string;
  status: string;
  started_at: string;
  completed_at: string | null;
  root_cause: string | null;
  confidence: number | null;
  report: InvestigationReport | null;
}

export interface InvestigationEvidenceItem {
  evidence_type: string;
  source_id: string | null;
  description: string;
  relevance_score: number;
  supports_hypothesis: boolean;
}

export interface AgentRun {
  agent: string;
  tool: string | null;
  latency_ms: number | null;
  error: string | null;
  timestamp: string;
}

export interface FactoryAnalytics {
  total_machines: number;
  running: number;
  warning: number;
  down: number;
  active_incidents: number;
  open_investigations: number;
}

export interface RagSearchResult {
  document_title: string;
  chunk: string;
  similarity: number;
  metadata: Record<string, unknown>;
}
