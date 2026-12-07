import { useEffect, useState } from "react";
import "./App.css";

type Overview = {
  total_repairs: number;
  total_dealerships: number;
  total_audio: number;
  incomplete_repairs: number;
  transcription_status: Record<string, number>;
};

type Dealership = {
  dealership_id: string;
  repair_count: number;
  latest_repair_at: string | null;
};

type Repair = {
  id: string;
  dealership_id: string;
  repair_order_id: string;
  symptom: string;
  status: string;
  created_at: string;
};

type Failure = {
  audio_id: string;
  dealership_id: string;
  error: string | null;
};

type Transcription = {
  status: string;
  transcript: string | null;
  error: string | null;
};

type Extraction = {
  data: Record<string, {
    value: string | null;
    evidence: string | null;
  }>;
  review_status: string;
  review_flags: string[];
};

async function get<T>(path: string): Promise<T> {
  const response = await fetch(`/api${path}`);
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }
  return response.json() as Promise<T>;
}

function App() {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [dealers, setDealers] = useState<Dealership[]>([]);
  const [repairs, setRepairs] = useState<Repair[]>([]);
  const [failures, setFailures] = useState<Failure[]>([]);
  const [dealer, setDealer] = useState("");
  const [audioId, setAudioId] = useState("");
  const [transcript, setTranscript] = useState<Transcription | null>(null);
  const [extraction, setExtraction] = useState<Extraction | null>(null);
  const [lookupMessage, setLookupMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      setLoading(true);
      setError("");

      try {
        const filter = dealer
          ? `?dealership_id=${encodeURIComponent(dealer)}`
          : "";

        const [o, d, r, f] = await Promise.all([
          get<Overview>("/monitoring/overview"),
          get<Dealership[]>("/monitoring/dealerships"),
          get<Repair[]>(`/monitoring/repairs${filter}`),
          get<Failure[]>("/monitoring/failures"),
        ]);

        if (!cancelled) {
          setOverview(o);
          setDealers(d);
          setRepairs(r);
          setFailures(f);
        }
      } catch {
        if (!cancelled) setError("Could not load data from the API.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    void load();
    return () => { cancelled = true; };
  }, [dealer]);

  async function inspectAudio() {
    if (!audioId.trim()) return;

    setTranscript(null);
    setExtraction(null);
    setLookupMessage("");

    const id = encodeURIComponent(audioId.trim());

    try {
      const t = await get<Transcription>(
        `/audio/${id}/transcription`
      );
      setTranscript(t);

      try {
        const e = await get<Extraction>(
          `/audio/${id}/extraction`
        );
        setExtraction(e);
      } catch {
        setLookupMessage("No structured extraction saved yet.");
      }
    } catch {
      setLookupMessage("Audio record not found or API unavailable.");
    }
  }

  return (
    <main className="container">
      <header>
        <div>
          <h1>ServiceBay</h1>
          <p>Repair data operations · Local development</p>
        </div>
        <button onClick={() => window.location.reload()}>
          Refresh
        </button>
      </header>

      {error && <p className="error">{error}</p>}
      {loading && <p className="muted">Loading data...</p>}

      <section className="stats">
        <div><small>Total repairs</small><strong>{overview?.total_repairs ?? "—"}</strong></div>
        <div><small>Dealerships</small><strong>{overview?.total_dealerships ?? "—"}</strong></div>
        <div><small>Audio files</small><strong>{overview?.total_audio ?? "—"}</strong></div>
        <div><small>Failed jobs</small><strong>{overview?.transcription_status.failed ?? "—"}</strong></div>
      </section>

      <section>
        <h2>Dealerships</h2>
        <p className="muted">Repair records grouped by dealership.</p>
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>Dealership</th><th>Repairs</th><th>Last record</th></tr>
            </thead>
            <tbody>
              {dealers.map(d => (
                <tr key={d.dealership_id}>
                  <td>{d.dealership_id}</td>
                  <td>{d.repair_count}</td>
                  <td>{d.latest_repair_at
                    ? new Date(d.latest_repair_at).toLocaleString()
                    : "—"}</td>
                </tr>
              ))}
              {dealers.length === 0 && (
                <tr><td colSpan={3}>No dealership data.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <div className="section-heading">
          <h2>Recent repairs</h2>
          <select
            aria-label="Filter by dealership"
            value={dealer}
            onChange={e => setDealer(e.target.value)}
          >
            <option value="">All dealerships</option>
            {dealers.map(d => (
              <option key={d.dealership_id} value={d.dealership_id}>
                {d.dealership_id}
              </option>
            ))}
          </select>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Dealership</th>
                <th>Repair order</th>
                <th>Symptom</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {repairs.map(r => (
                <tr key={r.id}>
                  <td>{r.dealership_id}</td>
                  <td>{r.repair_order_id}</td>
                  <td>{r.symptom}</td>
                  <td>{r.status}</td>
                </tr>
              ))}
              {repairs.length === 0 && (
                <tr><td colSpan={4}>No repair records.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      <section className="two-column">
        <div>
          <h2>Audio processing</h2>
          <p className="muted">Current transcription status.</p>
          <table>
            <tbody>
              {Object.entries(overview?.transcription_status ?? {}).map(
                ([status, count]) => (
                  <tr key={status}>
                    <td>{status.replaceAll("_", " ")}</td>
                    <td>{count}</td>
                  </tr>
                )
              )}
            </tbody>
          </table>
          <p className="muted">
            Incomplete repair records: {overview?.incomplete_repairs ?? "—"}
          </p>
          <p className="muted">
            Currently failed recordings: {failures.length} shown
          </p>
          {failures.map(f => (
            <p className="failure" key={f.audio_id}>
              {f.dealership_id}: {f.error ?? "Unknown error"}
            </p>
          ))}
        </div>

        <div>
          <h2>Audio inspector</h2>
          <p className="muted">Look up a transcript by audio ID.</p>
          <form onSubmit={e => {
            e.preventDefault();
            void inspectAudio();
          }}>
            <div className="lookup">
              <input
                aria-label="Audio ID"
                placeholder="Audio UUID"
                value={audioId}
                onChange={e => setAudioId(e.target.value)}
              />
              <button type="submit">Inspect</button>
            </div>
          </form>

          {lookupMessage && <p className="muted">{lookupMessage}</p>}

          {transcript && (
            <div className="result">
              <strong>Transcription: {transcript.status}</strong>
              <p>{transcript.transcript ?? "No transcript available."}</p>
              {transcript.error && <p className="error">{transcript.error}</p>}
            </div>
          )}

          {extraction && (
            <div className="result">
              <strong>Structured extraction</strong>
              {Object.entries(extraction.data).map(([key, field]) => (
                <div className="field" key={key}>
                  <b>{key}</b>
                  <p>{field.value ?? "Not identified"}</p>
                  {field.evidence && <small>Source: {field.evidence}</small>}
                </div>
              ))}
              <p className="muted">
                Review: {extraction.review_status}
                {extraction.review_flags.length > 0
                  ? ` · ${extraction.review_flags.join(", ")}`
                  : ""}
              </p>
            </div>
          )}
        </div>
      </section>

      <footer>
        ServiceBay · Synthetic dealership data · Engineering prototype
      </footer>
    </main>
  );
}

export default App;
