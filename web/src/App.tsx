import { Fragment, useCallback, useEffect, useRef, useState } from "react";
import { listScans, uploadModel, type Scan } from "./api";

function verdictLabel(scan: Scan): { text: string; cls: string } {
  if (scan.status === "pending") return { text: "scanning…", cls: "badge pending" };
  switch (scan.verdict) {
    case "clean":
      return { text: "✓ clean", cls: "badge clean" };
    case "malicious":
      return { text: "⚠ malicious", cls: "badge malicious" };
    default:
      return { text: "error", cls: "badge error" };
  }
}

function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

export default function App() {
  const [scans, setScans] = useState<Scan[]>([]);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);

  const refresh = useCallback(async () => {
    try {
      setScans(await listScans());
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);

  // Poll so "scanning…" rows flip to their verdict without a manual reload.
  useEffect(() => {
    refresh();
    const t = setInterval(refresh, 1500);
    return () => clearInterval(t);
  }, [refresh]);

  const handleFiles = useCallback(
    async (files: FileList | null) => {
      if (!files || files.length === 0) return;
      setBusy(true);
      setError(null);
      try {
        for (const file of Array.from(files)) {
          await uploadModel(file);
        }
        await refresh();
      } catch (e) {
        setError((e as Error).message);
      } finally {
        setBusy(false);
      }
    },
    [refresh]
  );

  return (
    <div className="app">
      <header>
        <h1>
          <span className="logo">🛡</span> ModelGuard
        </h1>
        <p className="tagline">
          Static scanner for malicious ML model files. Detects code-execution payloads
          hidden in Python pickles — without ever loading them.
        </p>
      </header>

      <div
        className={`dropzone${dragging ? " dragging" : ""}`}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          handleFiles(e.dataTransfer.files);
        }}
        onClick={() => fileInput.current?.click()}
      >
        <input
          ref={fileInput}
          type="file"
          hidden
          multiple
          onChange={(e) => handleFiles(e.target.files)}
        />
        <p>{busy ? "Uploading…" : "Drop a model file here, or click to choose"}</p>
        <p className="hint">.pkl, .pt, .bin — try the generated samples/ files</p>
      </div>

      {error && <div className="error-banner">⚠ {error}</div>}

      <table className="scans">
        <thead>
          <tr>
            <th>Model</th>
            <th>Verdict</th>
            <th>Size</th>
            <th>Opcodes</th>
            <th>Scan</th>
            <th>When</th>
          </tr>
        </thead>
        <tbody>
          {scans.length === 0 && (
            <tr>
              <td colSpan={6} className="empty">
                No scans yet. Upload a model above.
              </td>
            </tr>
          )}
          {scans.map((scan) => {
            const v = verdictLabel(scan);
            const open = expanded === scan.id;
            const hasFindings = (scan.findings?.length ?? 0) > 0;
            return (
              <Fragment key={scan.id}>
                <tr
                  className={hasFindings ? "clickable" : ""}
                  onClick={() => hasFindings && setExpanded(open ? null : scan.id)}
                >
                  <td className="mono">{scan.filename}</td>
                  <td>
                    <span className={v.cls}>{v.text}</span>
                  </td>
                  <td>{formatBytes(scan.size_bytes)}</td>
                  <td>{scan.opcode_count ?? "—"}</td>
                  <td>{scan.scan_ms != null ? `${scan.scan_ms} ms` : "—"}</td>
                  <td className="when">
                    {new Date(scan.created_at).toLocaleTimeString()}
                  </td>
                </tr>
                {open && hasFindings && (
                  <tr className="detail-row">
                    <td colSpan={6}>
                      <ul className="findings">
                        {scan.findings!.map((f, i) => (
                          <li key={i} className={`finding ${f.severity}`}>
                            <span className="sev">{f.severity}</span>
                            <span className="opcode mono">{f.opcode}</span>
                            <span className="detail">{f.detail}</span>
                            <span className="pos">@{f.position}</span>
                          </li>
                        ))}
                      </ul>
                    </td>
                  </tr>
                )}
              </Fragment>
            );
          })}
        </tbody>
      </table>

      <footer>
        Gateway (Go) · Scanner (Python) · Redis · Postgres — running on Kubernetes
      </footer>
    </div>
  );
}
