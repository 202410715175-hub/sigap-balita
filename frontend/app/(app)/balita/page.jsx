"use client";

/** Daftar balita + pendaftaran baru. */

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { apiClient } from "@/lib/api";
import { formatDate, toneFor } from "@/lib/format";

const today = () => new Date().toISOString().slice(0, 10);

export default function BalitaPage() {
  const [children, setChildren] = useState([]);
  const [query, setQuery] = useState("");
  const [error, setError] = useState("");
  const [openForm, setOpenForm] = useState(false);
  const [form, setForm] = useState({
    display_name: "",
    birth_date: "",
    sex: "P",
    birth_weight_kg: "",
    gestational_weeks: "",
    posyandu: "Posyandu Kalimas",
  });

  useEffect(() => {
    load();
  }, []);

  function load() {
    apiClient
      .children()
      .then(setChildren)
      .catch((err) => setError(err.message));
  }

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle) return children;
    return children.filter(
      (c) =>
        c.display_name.toLowerCase().includes(needle) ||
        c.pseudonym.toLowerCase().includes(needle),
    );
  }, [children, query]);

  async function submit(event) {
    event.preventDefault();
    setError("");
    try {
      await apiClient.createChild({
        display_name: form.display_name.trim(),
        birth_date: form.birth_date,
        sex: form.sex,
        birth_weight_kg: form.birth_weight_kg ? Number(form.birth_weight_kg) : null,
        gestational_weeks: form.gestational_weeks
          ? Number(form.gestational_weeks)
          : null,
        posyandu: form.posyandu || null,
        data_source: "asli",
      });
      setOpenForm(false);
      setForm({
        display_name: "",
        birth_date: "",
        sex: "P",
        birth_weight_kg: "",
        gestational_weeks: "",
        posyandu: "Posyandu Kalimas",
      });
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-ink">Data balita</h1>
          <p className="text-sm text-leaf-700">
            Identitas ditampilkan sebagai pseudonim; nama lengkap tidak dipakai di
            tabel analitik.
          </p>
        </div>
        <div className="flex gap-2">
          <input
            className="input w-52"
            placeholder="Cari nama / pseudonim"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <button className="btn-primary" onClick={() => setOpenForm(!openForm)}>
            {openForm ? "Tutup" : "Daftarkan balita"}
          </button>
        </div>
      </div>

      {error && (
        <p className="rounded-lg bg-red-50 px-3 py-2 text-sm text-danger">{error}</p>
      )}

      {openForm && (
        <form onSubmit={submit} className="card grid gap-3 sm:grid-cols-3">
          <div className="sm:col-span-2">
            <label className="label" htmlFor="name">
              Nama anak (untuk layanan Posyandu)
            </label>
            <input
              id="name"
              className="input"
              value={form.display_name}
              onChange={(e) => setForm({ ...form, display_name: e.target.value })}
              required
            />
          </div>
          <div>
            <label className="label" htmlFor="birth">
              Tanggal lahir
            </label>
            <input
              id="birth"
              type="date"
              className="input"
              max={today()}
              value={form.birth_date}
              onChange={(e) => setForm({ ...form, birth_date: e.target.value })}
              required
            />
          </div>
          <div>
            <label className="label" htmlFor="sex">
              Jenis kelamin
            </label>
            <select
              id="sex"
              className="input"
              value={form.sex}
              onChange={(e) => setForm({ ...form, sex: e.target.value })}
            >
              <option value="P">Perempuan</option>
              <option value="L">Laki-laki</option>
            </select>
          </div>
          <div>
            <label className="label" htmlFor="bw">
              Berat lahir (kg)
            </label>
            <input
              id="bw"
              type="number"
              step="0.01"
              min="0.5"
              max="9"
              className="input"
              value={form.birth_weight_kg}
              onChange={(e) => setForm({ ...form, birth_weight_kg: e.target.value })}
            />
          </div>
          <div>
            <label className="label" htmlFor="gw">
              Usia kehamilan (minggu)
            </label>
            <input
              id="gw"
              type="number"
              min="20"
              max="45"
              className="input"
              value={form.gestational_weeks}
              onChange={(e) =>
                setForm({ ...form, gestational_weeks: e.target.value })
              }
            />
          </div>
          <div className="sm:col-span-3">
            <button className="btn-primary" type="submit">
              Simpan
            </button>
          </div>
        </form>
      )}

      <div className="card overflow-x-auto">
        <table className="table-base">
          <thead>
            <tr>
              <th>Pseudonim</th>
              <th>Nama</th>
              <th>L/P</th>
              <th>Lahir</th>
              <th>Umur</th>
              <th>Sumber data</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((child) => (
              <tr key={child.child_id}>
                <td className="font-mono text-xs">{child.pseudonym}</td>
                <td>{child.display_name}</td>
                <td>{child.sex}</td>
                <td>{formatDate(child.birth_date)}</td>
                <td>{child.age_months} bln</td>
                <td>
                  <span
                    className={
                      child.data_source === "asli" ? "badge-ok" : "badge-warn"
                    }
                  >
                    {child.data_source}
                  </span>
                </td>
                <td className="text-right">
                  <Link
                    href={`/balita/${child.child_id}`}
                    className="text-xs font-semibold text-leaf-700 underline"
                  >
                    Riwayat
                  </Link>
                </td>
              </tr>
            ))}
            {!filtered.length && (
              <tr>
                <td colSpan={7} className="py-6 text-center text-sm text-leaf-600">
                  Tidak ada balita yang cocok.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <p className="text-xs text-leaf-600">
        Kolom “sumber data” menandai apakah identitas berasal dari kartu Posyandu
        (asli) atau diisi sebagai asumsi karena tidak tercatat pada rekap Excel.
      </p>
    </div>
  );
}
