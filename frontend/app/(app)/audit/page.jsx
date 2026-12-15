"use client";

/** Audit log (FR-14). */

import { useEffect, useState } from "react";

import { apiClient } from "@/lib/api";
import { formatDateTime } from "@/lib/format";

export default function AuditPage() {
  const [rows, setRows] = useState([]);
  const [filter, setFilter] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    const query = filter ? `?event_type=${encodeURIComponent(filter)}` : "";
    apiClient
      .audit(query)
      .then(setRows)
      .catch((err) => setError(err.message));
  }, [filter]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-ink">Audit log</h1>
          <p className="text-sm text-leaf-700">
            Setiap penilaian, perubahan aturan, dan koreksi tenaga kesehatan
            tercatat dengan waktu dan pelaku.
          </p>
        </div>
        <select
          className="input w-56"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
        >
          <option value="">Semua peristiwa</option>
          <option value="assessment.created">Penilaian dibuat</option>
          <option value="assessment.overridden">Koreksi tenaga kesehatan</option>
          <option value="rule.updated">Aturan diubah</option>
          <option value="rule.approved">Aturan disetujui</option>
          <option value="auth.login">Login</option>
          <option value="auth.failed">Login gagal</option>
          <option value="child.created">Balita didaftarkan</option>
        </select>
      </div>

      {error && <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-danger">{error}</p>}

      <div className="card overflow-x-auto">
        <table className="table-base">
          <thead>
            <tr>
              <th>Waktu</th>
              <th>Peristiwa</th>
              <th>Pelaku</th>
              <th>Entitas</th>
              <th>Rincian</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.event_id}>
                <td className="whitespace-nowrap text-xs">
                  {formatDateTime(row.timestamp)}
                </td>
                <td className="font-mono text-xs">{row.event_type}</td>
                <td className="text-xs">
                  {row.actor}
                  <span className="block text-[11px] text-leaf-500">
                    {row.actor_role}
                  </span>
                </td>
                <td className="text-xs">{row.entity_type || "-"}</td>
                <td className="max-w-md break-words font-mono text-[11px] text-leaf-700">
                  {JSON.stringify(row.metadata)}
                </td>
              </tr>
            ))}
            {!rows.length && (
              <tr>
                <td colSpan={5} className="py-6 text-center text-sm text-leaf-600">
                  Belum ada catatan audit.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
