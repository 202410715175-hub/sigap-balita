"use client";

/** Basis aturan: lihat, ubah, dan setujui aturan (FR-12, UC-05). */

import { useEffect, useState } from "react";

import { apiClient } from "@/lib/api";

export default function AturanPage() {
  const [rules, setRules] = useState([]);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState(null);
  const [draft, setDraft] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    load();
  }, []);

  function load() {
    apiClient
      .rules()
      .then(setRules)
      .catch((err) => setError(err.message));
  }

  function openRule(rule) {
    setSelected(rule);
    setDraft(
      JSON.stringify(
        { condition: rule.condition, action: rule.action, cf: rule.cf },
        null,
        2,
      ),
    );
    setMessage("");
  }

  async function save() {
    setMessage("");
    let parsed;
    try {
      parsed = JSON.parse(draft);
    } catch {
      setMessage("JSON tidak valid. Periksa tanda kutip dan koma.");
      return;
    }
    try {
      await apiClient.updateRule(selected.rule_id, {
        condition: parsed.condition,
        action: parsed.action,
        cf: parsed.cf,
      });
      setMessage(
        "Aturan tersimpan sebagai draft dengan versi baru. Setujui agar aktif kembali.",
      );
      load();
    } catch (err) {
      setMessage(err.message);
    }
  }

  async function approve(ruleId) {
    try {
      await apiClient.approveRule(ruleId);
      setMessage(`Aturan ${ruleId} disetujui dan aktif.`);
      load();
    } catch (err) {
      setMessage(err.message);
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold text-ink">Basis aturan</h1>
        <p className="text-sm text-leaf-700">
          Aturan IF–THEN disimpan sebagai data sehingga pakar dapat memperbarui
          tanpa mengubah kode. Setiap perubahan menaikkan versi dan wajib
          disetujui ulang (RB-05).
        </p>
      </div>

      {error && <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-danger">{error}</p>}
      {message && (
        <p className="rounded-lg bg-leaf-50 px-3 py-2 text-sm text-leaf-800">{message}</p>
      )}

      <div className="grid gap-4 lg:grid-cols-[1fr_1fr]">
        <div className="card overflow-x-auto">
          <table className="table-base">
            <thead>
              <tr>
                <th>ID</th>
                <th>Judul</th>
                <th>CF</th>
                <th>Prioritas</th>
                <th>Status</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {rules.map((rule) => (
                <tr key={rule.rule_id}>
                  <td className="font-mono text-xs">{rule.rule_id}</td>
                  <td className="text-xs">
                    {rule.title}
                    <span className="block text-[11px] text-leaf-500">
                      v{rule.version} · level {rule.level}
                    </span>
                  </td>
                  <td>{rule.cf}</td>
                  <td>{rule.priority}</td>
                  <td>
                    <span
                      className={
                        rule.status === "aktif" ? "badge-ok" : "badge-warn"
                      }
                    >
                      {rule.status}
                    </span>
                  </td>
                  <td className="text-right">
                    <button
                      className="text-xs font-semibold text-leaf-700 underline"
                      onClick={() => openRule(rule)}
                    >
                      Ubah
                    </button>
                    {rule.status !== "aktif" && (
                      <button
                        className="ml-2 text-xs font-semibold text-emerald-700 underline"
                        onClick={() => approve(rule.rule_id)}
                      >
                        Setujui
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="card">
          {!selected && (
            <p className="text-sm text-leaf-600">
              Pilih salah satu aturan di kiri untuk melihat dan mengubah definisi
              kondisinya.
            </p>
          )}
          {selected && (
            <div className="space-y-3">
              <div>
                <h2 className="text-sm font-bold text-ink">
                  {selected.rule_id} — {selected.title}
                </h2>
                <p className="text-xs text-leaf-600">
                  Sumber: {selected.source_ref || "-"}
                  {selected.approved_by ? ` · disetujui ${selected.approved_by}` : ""}
                </p>
              </div>
              <textarea
                className="input h-80 font-mono text-xs"
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
              />
              <div className="flex gap-2">
                <button className="btn-primary" onClick={save}>
                  Simpan sebagai versi baru
                </button>
                <button className="btn-ghost" onClick={() => setSelected(null)}>
                  Tutup
                </button>
              </div>
              <p className="text-[11px] leading-relaxed text-leaf-600">
                Kondisi mendukung <code>all</code>, <code>any</code>, <code>not</code>,
                serta operator <code>lt</code>, <code>lte</code>, <code>gt</code>,{" "}
                <code>gte</code>, <code>eq</code>, <code>in</code>, <code>exists</code>.
                Sistem menolak aturan dengan struktur tidak valid.
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
