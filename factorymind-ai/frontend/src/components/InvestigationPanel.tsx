import { AlertOctagon, CheckCircle2, ShieldAlert, XCircle } from "lucide-react";
import type { Investigation } from "../types";

function ConfidenceBar({ value }: { value: number }) {
  const pct = Math.round(value * 100);
  const tone = pct >= 70 ? "bg-status-running" : pct >= 40 ? "bg-status-warning" : "bg-status-down";
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-24 overflow-hidden rounded-full bg-panel-raised">
        <div className={`h-full ${tone}`} style={{ width: `${pct}%` }} />
      </div>
      <span className="font-mono-data text-sm">{pct}%</span>
    </div>
  );
}

const CATEGORY_ORDER = ["IMMEDIATE", "DIAGNOSTIC", "PREVENTIVE", "FOLLOW-UP"];

export function InvestigationPanel({ investigation }: { investigation: Investigation }) {
  const report = investigation.report;

  if (investigation.status === "running") {
    return (
      <div className="panel rounded-sm p-5 text-sm text-text-secondary">
        <div className="animate-pulse font-mono-data">INVESTIGATION IN PROGRESS...</div>
      </div>
    );
  }

  if (investigation.status === "awaiting_human_review" || !report?.root_cause) {
    return (
      <div className="panel rounded-sm border-status-warning/40 p-5">
        <div className="flex items-center gap-2 text-status-warning">
          <ShieldAlert size={18} />
          <span className="font-mono-data text-sm font-semibold tracking-wide">HUMAN INSPECTION REQUIRED</span>
        </div>
        <p className="mt-2 text-sm text-text-secondary">
          {report?.message ?? "Insufficient evidence -- escalate to qualified maintenance personnel."}
        </p>
        {report?.verification_failures && report.verification_failures.length > 0 && (
          <ul className="mt-3 space-y-1 text-xs text-text-muted">
            {report.verification_failures.map((f, i) => (
              <li key={i}>&middot; {f}</li>
            ))}
          </ul>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="panel rounded-sm p-5">
        <div className="text-xs uppercase tracking-wider text-text-muted">AI Hypothesis -- not a confirmed fact</div>
        <div className="mt-1 font-mono-data text-xl font-semibold text-text-primary">
          {report.root_cause.replace(/_/g, " ")}
        </div>
        <div className="mt-3 flex items-center justify-between">
          <span className="text-xs uppercase tracking-wider text-text-muted">{report.confidence_label ?? "System confidence"}</span>
          <ConfidenceBar value={report.confidence} />
        </div>
        {report.rationale && <p className="mt-3 text-sm text-text-secondary">{report.rationale}</p>}
      </div>

      <div className="panel rounded-sm p-5">
        <div className="mb-3 flex items-center gap-2 text-status-running">
          <CheckCircle2 size={16} />
          <span className="text-xs uppercase tracking-wider">Supporting Evidence</span>
        </div>
        {report.supporting_evidence.length === 0 ? (
          <p className="text-sm text-text-muted">None recorded.</p>
        ) : (
          <ul className="space-y-2">
            {report.supporting_evidence.map((e, i) => (
              <li key={i} className="flex gap-2 text-sm text-text-secondary">
                <span className="text-status-running">&#10003;</span>
                {e}
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="panel rounded-sm p-5">
        <div className="mb-3 flex items-center gap-2 text-status-down">
          <XCircle size={16} />
          <span className="text-xs uppercase tracking-wider">Contradictory Evidence</span>
        </div>
        {report.contradictory_evidence.length === 0 ? (
          <p className="text-sm text-text-muted">None detected.</p>
        ) : (
          <ul className="space-y-2">
            {report.contradictory_evidence.map((e, i) => (
              <li key={i} className="flex gap-2 text-sm text-text-secondary">
                <span className="text-status-down">&times;</span>
                {e}
              </li>
            ))}
          </ul>
        )}
      </div>

      {report.recommended_actions.length > 0 && (
        <div className="panel rounded-sm p-5">
          <div className="mb-3 flex items-center gap-2 text-signal-amber">
            <AlertOctagon size={16} />
            <span className="text-xs uppercase tracking-wider">Recommended Actions</span>
          </div>
          <div className="space-y-3">
            {CATEGORY_ORDER.filter((cat) => report.recommended_actions.some((a) => a.category === cat)).map((cat) => (
              <div key={cat}>
                <div className="font-mono-data text-[11px] tracking-wider text-text-muted">{cat}</div>
                {report.recommended_actions
                  .filter((a) => a.category === cat)
                  .map((a, i) => (
                    <div key={i} className="mt-1 rounded-sm bg-panel-raised px-3 py-2 text-sm text-text-secondary">
                      {a.action}
                      <div className="mt-0.5 text-xs text-text-muted">evidence: {a.evidence}</div>
                    </div>
                  ))}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
