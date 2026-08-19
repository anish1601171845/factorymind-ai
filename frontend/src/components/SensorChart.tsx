import { Area, ComposedChart, Line, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { SensorSeries } from "../types";

function formatTime(ts: string) {
  const d = new Date(ts);
  return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

export function SensorChart({ series }: { series: SensorSeries }) {
  const data = series.readings.map((r) => ({ ts: r.timestamp, value: r.value, label: formatTime(r.timestamp) }));
  const latest = data[data.length - 1]?.value;
  const isOutOfRange = latest !== undefined && (latest < series.normal_min || latest > series.normal_max);

  return (
    <div className="panel rounded-sm p-4">
      <div className="mb-2 flex items-baseline justify-between">
        <div className="text-xs uppercase tracking-wider text-text-muted">{series.sensor_type.replace("_", " ")}</div>
        <div className={`font-mono-data text-lg font-semibold ${isOutOfRange ? "text-status-down" : "text-text-primary"}`}>
          {latest?.toFixed(2)} <span className="text-xs text-text-muted">{series.unit}</span>
        </div>
      </div>
      <ResponsiveContainer width="100%" height={140}>
        <ComposedChart data={data} margin={{ top: 4, right: 4, left: -24, bottom: 0 }}>
          <XAxis dataKey="label" tick={{ fontSize: 10, fill: "var(--color-text-muted)" }} interval="preserveStartEnd" axisLine={{ stroke: "var(--color-hairline)" }} tickLine={false} />
          <YAxis tick={{ fontSize: 10, fill: "var(--color-text-muted)" }} axisLine={false} tickLine={false} domain={["auto", "auto"]} />
          <ReferenceArea y1={series.normal_min} y2={series.normal_max} fill="var(--color-status-running)" fillOpacity={0.08} />
          <Tooltip
            contentStyle={{ background: "var(--color-panel-raised)", border: "1px solid var(--color-hairline)", borderRadius: 2, fontSize: 12 }}
            labelStyle={{ color: "var(--color-text-muted)" }}
          />
          <Area type="monotone" dataKey="value" stroke="none" fill="var(--color-signal-cyan)" fillOpacity={0.06} />
          <Line type="monotone" dataKey="value" stroke="var(--color-signal-cyan)" strokeWidth={1.5} dot={false} />
        </ComposedChart>
      </ResponsiveContainer>
      <div className="mt-1 text-right font-mono-data text-[10px] text-text-muted">
        normal: {series.normal_min}-{series.normal_max}
      </div>
    </div>
  );
}
