"use client";

/** Halaman input pengukuran + hasil penilaian (UC-01, UC-02). */

import { useEffect, useMemo, useState } from "react";

import ResultView from "@/components/ResultView";
import { useSession } from "@/components/SessionProvider";
import { apiClient } from "@/lib/api";
import { RISK_FACTORS, formatDate } from "@/lib/format";

const today = () => new Date().toISOString().slice(0, 10);

function ageMonths(birthDate) {
  if (!birthDate) return null;
  const birth = new Date(birthDate);
  const now = new Date();
  let months = (now.getFullYear() - birth.getFullYear()) * 12;
  months += now.getMonth() - birth.getMonth();
  if (now.getDate() < birth.getDate()) months -= 1;
  return months;
}

export default function UkurPage() {
  const { session } = useSession();
  const [children, setChildren] = useState([]);
  const [childId, setChildId] = useState("");
  const [form, setForm] = useState({
    visit_date: today(),
    weight_kg: "",
    length_cm: "",
    muac_cm: "",
    head_circ_cm: "",
    measure_mode: "length",
    edema: false,
    vit_a: false,
    notes: "",
  });
  const [risks, setRisks] = useState({});
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [autofillNote, setAutofillNote] = useState("");
  const [autofillLoading, setAutofillLoading] = useState(false);
  const [overrideOpen, setOverrideOpen] = useState(false);
  const [overrideReason, setOverrideReason] = useState("");
  const [overrideLevel, setOverrideLevel] = useState("");

  useEffect(() => {
    apiClient
      .children()
      .then((rows) => {
        setChildren(rows);
        if (rows.length) {
          // Pilih otomatis balita pertama yang masih dalam cakupan 0-59 bulan.
          const inScope = rows.find((c) => ageMonths(c.birth_date) <= 59);
          setChildId((inScope || rows[0]).child_id);
        }
      })
      .catch((err) => setError(err.message));
  }, []);

  const child = useMemo(
    () => children.find((c) => c.child_id === childId) || null,
    [children, childId],
  );
  const months = child ? ageMonths(child.birth_date) : null;

  // Isi otomatis formulir dari pengukuran terakhir anak terpilih.
  // Petugas tinggal mengubah angka yang berbeda hari ini.
  useEffect(() => {
    if (!childId) return undefined;
    let cancelled = false;
    setAutofillLoading(true);
    setAutofillNote("");
    apiClient
      .assessmentsByChild(childId)
      .then((list) => {
        if (cancelled) return null;
        const last = list && list.length ? list[0] : null;
        if (last) {
          const m = last.measures || {};
          setForm((prev) => ({
            ...prev,
            weight_kg: m.weight_kg ?? "",
            length_cm: m.length_cm ?? "",
            muac_cm: m.muac_cm ?? "",
            head_circ_cm: m.head_circ_cm ?? "",
            edema: Boolean(m.edema),
            vit_a: Boolean(m.vit_a),
          }));
          const next = {};
          (last.risk_flags || []).forEach((code) => {
            next[code] = true;
          });
          setRisks(next);
          setAutofillNote(
            `Terisi otomatis dari pengukuran terakhir (${formatDate(last.visit_date)}). Ubah angkanya bila ada hasil baru.`,
          );
          return null;
        }
        // Belum ada penilaian: ambil titik ukur terakhir dari riwayat.
        return apiClient.growth(childId).then((g) => {
          if (cancelled) return;
          const pts = g.points || [];
          const lastPoint = pts.length ? pts[pts.length - 1] : null;
          if (lastPoint) {
            setForm((prev) => ({
              ...prev,
              weight_kg: lastPoint.weight_kg ?? "",
              length_cm: lastPoint.length_cm ?? "",
            }));
            setAutofillNote(
              `Terisi otomatis dari pengukuran terakhir (${formatDate(lastPoint.visit_date)}).`,
            );
          } else {
            setAutofillNote("");
          }
        });
      })
      .catch(() => {
        if (!cancelled) setAutofillNote("");
      })
      .finally(() => {
        if (!cancelled) setAutofillLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [childId]);

  function clearForm() {
    setForm((prev) => ({
      ...prev,
      weight_kg: "",
      length_cm: "",
      muac_cm: "",
      head_circ_cm: "",
      edema: false,
      vit_a: false,
    }));
    setRisks({});
    setAutofillNote("");
  }

  const canOverride = ["bidan", "ahli_gizi", "dokter"].includes(
    session?.user?.role,
  );

  useEffect(() => {
    // Mode ukur mengikuti usia: < 24 bulan berbaring (PB), >= 24 bulan berdiri (TB).
    if (months !== null) {
      setForm((prev) => ({
        ...prev,
        measure_mode: months < 24 ? "length" : "height",
      }));
    }
  }, [months]);

  function update(name, value) {
    setForm((prev) => ({ ...prev, [name]: value }));
  }

  async function submit(event) {
    event.preventDefault();
    setError("");
    setResult(null);
    if (!childId) {
      setError("Pilih balita terlebih dahulu.");
      return;
    }
    setLoading(true);
    try {
      const payload = {
        child_id: childId,
        visit_date: form.visit_date,
        weight_kg: form.weight_kg ? Number(form.weight_kg) : null,
        length_cm: form.length_cm ? Number(form.length_cm) : null,
        muac_cm: form.muac_cm ? Number(form.muac_cm) : null,
        head_circ_cm: form.head_circ_cm ? Number(form.head_circ_cm) : null,
        measure_mode: form.measure_mode,
        edema: form.edema,
        vit_a: form.vit_a,
        notes: form.notes || null,
        risk_factors: Object.entries(risks)
          .filter(([, value]) => value)
          .map(([code]) => ({ factor_code: code, value: "ya", source: "asli" })),
      };
      const response = await apiClient.assess(payload);
      setResult(response);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function submitOverride() {
    if (!result) return;
    if (overrideReason.trim().length < 10) {
      setError("Alasan koreksi minimal 10 karakter agar dapat diaudit.");
      return;
    }
    try {
      await apiClient.override(result.visit_id, {
        reason: overrideReason.trim(),
        new_level: overrideLevel === "" ? null : Number(overrideLevel),
      });
      const refreshed = await apiClient.assessment(result.visit_id);
      setResult(refreshed);
      setOverrideOpen(false);
      setOverrideReason("");
      setOverrideLevel("");
      setError("");
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-ink">Ukur & nilai</h1>
          <p className="text-sm text-leaf-700">
            Masukkan hasil penimbangan Posyandu. Sistem menghitung z-score,
            menjalankan aturan, lalu menampilkan rekomendasi beserta alasannya.
          </p>
        </div>
        <span className="badge-neutral">
          {children.length} balita terdaftar
        </span>
      </div>

      <div className="grid gap-5 lg:grid-cols-[380px_1fr]">
        <form onSubmit={submit} className="card space-y-4 self-start">
          <div>
            <label className="label" htmlFor="child">
              Balita
            </label>
            <select
              id="child"
              className="input"
              value={childId}
              onChange={(e) => setChildId(e.target.value)}
              required
            >
              <option value="">— pilih balita —</option>
              {children.map((item) => (
                <option key={item.child_id} value={item.child_id}>
                  {item.pseudonym} · {item.display_name}
                </option>
              ))}
            </select>
            {child && (
              <p className="mt-1 text-xs text-leaf-600">
                {child.sex === "L" ? "Laki-laki" : "Perempuan"} · lahir{" "}
                {formatDate(child.birth_date)} · {months} bulan
                {child.data_source !== "asli" && (
                  <span className="ml-1 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">
                    data {child.data_source}
                  </span>
                )}
              </p>
            )}
          </div>

          <div>
            <label className="label" htmlFor="visit_date">
              Tanggal pengukuran
            </label>
            <input
              id="visit_date"
              type="date"
              className="input"
              value={form.visit_date}
              max={today()}
              onChange={(e) => update("visit_date", e.target.value)}
              required
            />
          </div>

          {(autofillNote || autofillLoading) && (
            <div className="rounded-lg border border-leaf-200 bg-leaf-50 px-3 py-2 text-xs text-leaf-800">
              <p>
                {autofillLoading
                  ? "Memuat pengukuran terakhir…"
                  : autofillNote}
              </p>
              {!autofillLoading && (
                <button
                  type="button"
                  onClick={clearForm}
                  className="mt-1 font-semibold underline"
                >
                  Kosongkan isian
                </button>
              )}
            </div>
          )}

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label" htmlFor="weight">
                Berat (kg) <span className="text-danger">*</span>
              </label>
              <input
                id="weight"
                type="number"
                step="0.01"
                min="0.5"
                max="60"
                className="input"
                value={form.weight_kg}
                onChange={(e) => update("weight_kg", e.target.value)}
                required
              />
            </div>
            <div>
              <label className="label" htmlFor="length">
                {form.measure_mode === "length" ? "Panjang (cm)" : "Tinggi (cm)"}{" "}
                <span className="text-danger">*</span>
              </label>
              <input
                id="length"
                type="number"
                step="0.1"
                min="20"
                max="130"
                className="input"
                value={form.length_cm}
                onChange={(e) => update("length_cm", e.target.value)}
                required
              />
            </div>
            <div>
              <label className="label" htmlFor="muac">
                LiLA (cm)
              </label>
              <input
                id="muac"
                type="number"
                step="0.1"
                min="5"
                max="30"
                className="input"
                value={form.muac_cm}
                onChange={(e) => update("muac_cm", e.target.value)}
              />
            </div>
            <div>
              <label className="label" htmlFor="hc">
                Lingkar kepala (cm)
              </label>
              <input
                id="hc"
                type="number"
                step="0.1"
                min="20"
                max="70"
                className="input"
                value={form.head_circ_cm}
                onChange={(e) => update("head_circ_cm", e.target.value)}
              />
            </div>
          </div>

          <div>
            <span className="label">Cara ukur</span>
            <div className="flex gap-2">
              {[
                ["length", "Berbaring (PB)"],
                ["height", "Berdiri (TB)"],
              ].map(([value, label]) => (
                <button
                  key={value}
                  type="button"
                  onClick={() => update("measure_mode", value)}
                  className={`flex-1 rounded-lg border px-3 py-2 text-xs font-semibold transition ${
                    form.measure_mode === value
                      ? "border-leaf-500 bg-leaf-50 text-leaf-800"
                      : "border-leaf-200 text-leaf-600"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
            <p className="mt-1 text-[11px] text-leaf-600">
              Anak &lt; 24 bulan diukur berbaring (PB/PB), ≥ 24 bulan berdiri (TB).
            </p>
          </div>

          <div className="flex gap-4 text-sm">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={form.edema}
                onChange={(e) => update("edema", e.target.checked)}
              />
              Ada edema
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={form.vit_a}
                onChange={(e) => update("vit_a", e.target.checked)}
              />
              Sudah vitamin A
            </label>
          </div>

          <div>
            <span className="label">Faktor risiko (centang bila ada)</span>
            <div className="max-h-44 space-y-1 overflow-y-auto rounded-lg border border-leaf-100 p-2">
              {RISK_FACTORS.map((item) => (
                <label
                  key={item.code}
                  className="flex items-start gap-2 text-xs text-leaf-800"
                >
                  <input
                    type="checkbox"
                    className="mt-0.5"
                    checked={Boolean(risks[item.code])}
                    onChange={(e) =>
                      setRisks((prev) => ({ ...prev, [item.code]: e.target.checked }))
                    }
                  />
                  {item.label}
                </label>
              ))}
            </div>
          </div>

          <div>
            <label className="label" htmlFor="notes">
              Catatan kader (opsional)
            </label>
            <textarea
              id="notes"
              rows={2}
              className="input"
              value={form.notes}
              onChange={(e) => update("notes", e.target.value)}
            />
          </div>

          {error && (
            <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-danger">{error}</p>
          )}

          <button type="submit" className="btn-primary w-full" disabled={loading}>
            {loading ? "Menghitung…" : "Hitung status & rekomendasi"}
          </button>
        </form>

        <div>
          {!result && (
            <div className="card grid min-h-[300px] place-items-center text-center">
              <div>
                <p className="text-sm font-semibold text-leaf-800">
                  Hasil akan tampil di sini
                </p>
                <p className="mx-auto mt-1 max-w-sm text-sm text-leaf-600">
                  Isi berat dan panjang/tinggi badan minimal. LiLA membantu
                  skrining gizi buruk untuk anak 6–59 bulan.
                </p>
              </div>
            </div>
          )}

          {result && (
            <>
              <ResultView
                result={result}
                canOverride={canOverride}
                onOverride={() => setOverrideOpen(true)}
              />

              {overrideOpen && (
                <div className="card mt-4 border-amber-300 bg-amber-50">
                  <h3 className="text-sm font-bold text-amber-900">
                    Koreksi hasil sistem (RB-07)
                  </h3>
                  <p className="mt-1 text-xs text-amber-800">
                    Alasan wajib diisi dan akan tercatat di audit log. Keputusan
                    tenaga kesehatan berlaku di atas rekomendasi sistem.
                  </p>
                  <div className="mt-3 space-y-3">
                    <div>
                      <label className="label" htmlFor="reason">
                        Alasan koreksi
                      </label>
                      <textarea
                        id="reason"
                        rows={2}
                        className="input"
                        value={overrideReason}
                        onChange={(e) => setOverrideReason(e.target.value)}
                        placeholder="Contoh: pengukuran diulang, anak sudah kooperatif"
                      />
                    </div>
                    <div>
                      <label className="label" htmlFor="level">
                        Level rujukan baru (opsional)
                      </label>
                      <select
                        id="level"
                        className="input"
                        value={overrideLevel}
                        onChange={(e) => setOverrideLevel(e.target.value)}
                      >
                        <option value="">— tidak diubah —</option>
                        <option value="0">0 · Pemantauan rutin</option>
                        <option value="1">1 · Konseling Posyandu</option>
                        <option value="2">2 · Puskesmas</option>
                        <option value="3">3 · Rumah sakit</option>
                      </select>
                    </div>
                    <div className="flex gap-2">
                      <button className="btn-primary" onClick={submitOverride}>
                        Simpan koreksi
                      </button>
                      <button
                        className="btn-ghost"
                        onClick={() => setOverrideOpen(false)}
                      >
                        Batal
                      </button>
                    </div>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
