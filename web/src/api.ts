// Typed client for the ModelGuard gateway API.

const BASE = import.meta.env.VITE_API_BASE ?? "";

export type Severity = "critical" | "warning";

export interface Finding {
  severity: Severity;
  opcode: string;
  detail: string;
  position: number;
}

export type Verdict = "clean" | "malicious" | "error";

export interface Scan {
  id: string;
  filename: string;
  size_bytes: number;
  status: "pending" | "done";
  verdict?: Verdict;
  findings?: Finding[];
  opcode_count?: number;
  scan_ms?: number;
  created_at: string;
  scanned_at?: string;
}

export async function uploadModel(file: File): Promise<Scan> {
  const form = new FormData();
  form.append("model", file);
  const res = await fetch(`${BASE}/scans`, { method: "POST", body: form });
  if (!res.ok) {
    const body = await res.json().catch(() => ({ error: res.statusText }));
    throw new Error(body.error ?? "upload failed");
  }
  return res.json();
}

export async function listScans(): Promise<Scan[]> {
  const res = await fetch(`${BASE}/scans`);
  if (!res.ok) throw new Error("failed to load scans");
  return res.json();
}
