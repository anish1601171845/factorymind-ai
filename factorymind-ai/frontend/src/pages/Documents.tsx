import { useState } from "react";
import api from "../services/api";
import type { RagSearchResult } from "../types";

export function Documents() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<RagSearchResult[]>([]);
  const [searching, setSearching] = useState(false);

  async function runSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!query.trim()) return;
    setSearching(true);
    try {
      setResults(await api.ragSearch(query));
    } finally {
      setSearching(false);
    }
  }

  return (
    <div className="p-6">
      <h1 className="font-mono-data text-lg font-semibold tracking-wide text-text-primary">DOCUMENTS</h1>
      <p className="mt-1 text-sm text-text-muted">Search maintenance manuals, troubleshooting guides, and safety procedures.</p>

      <form onSubmit={runSearch} className="mt-4 flex gap-2">
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="e.g. vibration increasing before shutdown"
          className="flex-1 rounded-sm border border-hairline bg-panel px-3 py-2 text-sm text-text-primary placeholder:text-text-muted focus:border-signal-cyan focus:outline-none"
        />
        <button type="submit" disabled={searching} className="rounded-sm bg-signal-amber px-4 py-2 font-mono-data text-sm font-semibold text-graphite-950 disabled:opacity-50">
          {searching ? "SEARCHING..." : "SEARCH"}
        </button>
      </form>

      <div className="mt-4 space-y-3">
        {results.map((r, i) => (
          <div key={i} className="panel rounded-sm p-4">
            <div className="flex items-center justify-between">
              <span className="text-sm font-semibold text-text-primary">{r.document_title}</span>
              <span className="font-mono-data text-xs text-text-muted">similarity {r.similarity.toFixed(3)}</span>
            </div>
            <p className="mt-2 whitespace-pre-line text-sm text-text-secondary">{r.chunk}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
