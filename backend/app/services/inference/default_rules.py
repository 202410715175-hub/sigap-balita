"""Basis aturan awal SIGAP BALITA (Tabel 9 proposal).

Aturan disimpan sebagai data (JSON) agar pakar dapat menambah/mengubah
tanpa menyentuh kode (FR-12, NFR-09). Setiap aturan wajib punya
``source_ref`` yang menunjuk pedoman, sehingga rekomendasi dapat dilacak.

Kondisi (IF) mendukung:

* ``{"fact": "z_wfa", "op": "lt", "value": -3}``
* ``{"fact": "edema", "op": "eq", "value": true}``
* ``{"fact": "risk_count", "op": "gte", "value": 2}``
* ``{"fact": "age_months", "op": "gte", "value": 6}``
* ``{"all": [...]}``, ``{"any": [...]}``, ``{"not": {...}}``

Aksi (THEN) mendukung ``conclusion``, ``level`` (0-3), ``urgent``,
``band`` (bahaya/klasifikasi/rujukan/risiko), ``assert`` (fakta baru),
dan ``recommendations``.
"""

from __future__ import annotations

PKM = "Permenkes No. 2 Tahun 2020 tentang Standar Antropometri Anak"
WHO = "WHO Child Growth Standards (2006)"
PNPK = "PNPK Tata Laksana Stunting (2022)"
KIA = "Buku Kesehatan Ibu dan Anak (KIA)"

DEFAULT_RULES: list[dict] = [
    {
        "rule_id": "R-01",
        "title": "BB/U sangat kurang (severely underweight)",
        "condition": {"fact": "z_wfa", "op": "lt", "value": -3.0},
        "action": {
            "band": "klasifikasi",
            "conclusion": "Berat badan sangat kurang (severely underweight)",
            "level": 2,
            "assert": {"underweight": True, "severe_underweight": True},
            "recommendations": [
                {
                    "type": "konseling_gizi",
                    "content": "Konseling gizi intensif dan MP-ASI kaya protein hewani.",
                    "urgency": "segera",
                    "guideline_ref": PNPK,
                },
                {
                    "type": "pemeriksaan",
                    "content": "Pemeriksaan dokter/ahli gizi Puskesmas untuk mencari "
                    "penyebab (infeksi, TBC, masalah makan).",
                    "urgency": "segera",
                    "guideline_ref": PNPK,
                },
            ],
        },
        "cf": 0.95,
        "priority": 80,
        "level": 2,
        "source_ref": PKM,
    },
    {
        "rule_id": "R-02",
        "title": "BB/U kurang (underweight)",
        "condition": {
            "all": [
                {"fact": "z_wfa", "op": "gte", "value": -3.0},
                {"fact": "z_wfa", "op": "lt", "value": -2.0},
            ]
        },
        "action": {
            "band": "klasifikasi",
            "conclusion": "Berat badan kurang (underweight)",
            "level": 2,
            "assert": {"underweight": True},
            "recommendations": [
                {
                    "type": "konseling_gizi",
                    "content": "Konseling pemberian makan: tambah porsi dan protein "
                    "hewani setiap hari.",
                    "urgency": "terjadwal",
                    "guideline_ref": PNPK,
                },
                {
                    "type": "pmt",
                    "content": "Pemberian makanan tambahan sesuai program Puskesmas.",
                    "urgency": "terjadwal",
                    "guideline_ref": PNPK,
                },
            ],
        },
        "cf": 0.90,
        "priority": 70,
        "level": 2,
        "source_ref": PKM,
    },
    {
        "rule_id": "R-03",
        "title": "Tanda bahaya: gizi buruk / edema / LiLA sangat rendah",
        "condition": {
            "any": [
                {"fact": "z_wfl", "op": "lt", "value": -3.0},
                {"fact": "edema", "op": "eq", "value": True},
                {
                    "all": [
                        {"fact": "muac_cm", "op": "lt", "value": 11.5},
                        {"fact": "age_months", "op": "gte", "value": 6},
                        {"fact": "age_months", "op": "lte", "value": 59},
                    ]
                },
            ]
        },
        "action": {
            "band": "bahaya",
            "conclusion": "Gizi buruk — tanda bahaya, perlu rujukan segera",
            "level": 3,
            "urgent": True,
            "assert": {"danger_sign": True, "severe_wasting": True},
            "recommendations": [
                {
                    "type": "rujukan",
                    "content": "Rujuk SEGERA ke Puskesmas/rumah sakit untuk "
                    "pemeriksaan tanda bahaya dan tata laksana gizi buruk.",
                    "urgency": "segera",
                    "guideline_ref": PNPK,
                },
                {
                    "type": "edukasi",
                    "content": "Jangan menunda rujukan; beri makan/minum sesuai "
                    "kemampuan anak selama perjalanan.",
                    "urgency": "segera",
                    "guideline_ref": KIA,
                },
            ],
        },
        "cf": 0.97,
        "priority": 100,
        "level": 3,
        "source_ref": PKM,
    },
    {
        "rule_id": "R-04",
        "title": "Gizi buruk dengan komplikasi klinis",
        "condition": {
            "all": [
                {"fact": "danger_sign", "op": "eq", "value": True},
                {
                    "any": [
                        {"fact": "tidak_mau_makan", "op": "eq", "value": True},
                        {"fact": "muntah", "op": "eq", "value": True},
                        {"fact": "dehidrasi", "op": "eq", "value": True},
                        {"fact": "demam_tinggi", "op": "eq", "value": True},
                        {"fact": "kejang", "op": "eq", "value": True},
                        {"fact": "letargi", "op": "eq", "value": True},
                    ]
                },
            ]
        },
        "action": {
            "band": "bahaya",
            "conclusion": "Gizi buruk dengan komplikasi — rujukan darurat",
            "level": 3,
            "urgent": True,
            "assert": {"complicated_malnutrition": True},
            "recommendations": [
                {
                    "type": "rujukan",
                    "content": "Rujuk darurat ke rumah sakit (layanan rawat inap anak). "
                    "Gizi buruk dengan komplikasi memerlukan penanganan medis segera.",
                    "urgency": "segera",
                    "guideline_ref": PNPK,
                },
                {
                    "type": "edukasi",
                    "content": "Jaga kehangatan anak dan terus beri minum sedikit-sedikit "
                    "selama perjalanan ke fasilitas kesehatan.",
                    "urgency": "segera",
                    "guideline_ref": KIA,
                },
            ],
        },
        "cf": 0.98,
        "priority": 100,
        "level": 3,
        "source_ref": PNPK,
    },
    {
        "rule_id": "R-05",
        "title": "Risiko stunting: growth faltering atau BB tidak naik",
        "condition": {
            "any": [
                {"fact": "faltering", "op": "eq", "value": True},
                {
                    "all": [
                        {"fact": "z_wfa", "op": "gte", "value": -2.0},
                        {"fact": "z_wfa", "op": "lt", "value": -1.0},
                        {"fact": "faltering", "op": "eq", "value": True},
                    ]
                },
                {"fact": "z_lhfa", "op": "lt", "value": -2.0},
            ]
        },
        "action": {
            "band": "risiko",
            "conclusion": "Berisiko stunting (growth faltering)",
            "level": 1,
            "assert": {"stunting_risk": True},
            "recommendations": [
                {
                    "type": "konseling_gizi",
                    "content": "Konseling pemberian makan dan pemantauan pertumbuhan "
                    "lebih rapat (setiap bulan).",
                    "urgency": "terjadwal",
                    "guideline_ref": PNPK,
                },
                {
                    "type": "pemantauan",
                    "content": "Timbang ulang 2 minggu lagi untuk memastikan kenaikan BB.",
                    "urgency": "terjadwal",
                    "guideline_ref": KIA,
                },
            ],
        },
        "cf": 0.85,
        "priority": 60,
        "level": 1,
        "source_ref": PNPK,
    },
    {
        "rule_id": "R-06",
        "title": "Faktor risiko ≥ 2 (BBLR, prematur, imunisasi, sanitasi, dll.)",
        "condition": {"fact": "risk_count", "op": "gte", "value": 2},
        "action": {
            "band": "risiko",
            "conclusion": "Berisiko stunting (faktor risiko berganda)",
            "level": 1,
            "assert": {"stunting_risk": True},
            "recommendations": [
                {
                    "type": "edukasi",
                    "content": "Edukasi faktor risiko yang ditemukan: lengkapi imunisasi, "
                    "perbaiki sanitasi dan air bersih, serta lanjutkan ASI/MP-ASI adekuat.",
                    "urgency": "terjadwal",
                    "guideline_ref": PNPK,
                },
                {
                    "type": "pemantauan",
                    "content": "Pemantauan tumbuh kembang bulanan dan rujuk bila tidak naik.",
                    "urgency": "terjadwal",
                    "guideline_ref": KIA,
                },
            ],
        },
        "cf": 0.75,
        "priority": 40,
        "level": 1,
        "source_ref": PNPK,
    },
    {
        "rule_id": "R-07",
        "title": "Kontak TBC / infeksi kronis",
        "condition": {
            "any": [
                {"fact": "kontak_tbc", "op": "eq", "value": True},
                {
                    "all": [
                        {"fact": "batuk_lama", "op": "eq", "value": True},
                        {"fact": "bb_turun", "op": "eq", "value": True},
                    ]
                },
            ]
        },
        "action": {
            "band": "rujukan",
            "conclusion": "Curiga infeksi kronis (TBC) — perlu pemeriksaan",
            "level": 2,
            "assert": {"tb_suspect": True},
            "recommendations": [
                {
                    "type": "pemeriksaan",
                    "content": "Rujuk ke Puskesmas untuk skrining TBC anak dan "
                    "pemeriksaan penunjang.",
                    "urgency": "terjadwal",
                    "guideline_ref": PNPK,
                },
            ],
        },
        "cf": 0.80,
        "priority": 90,
        "level": 2,
        "source_ref": PNPK,
    },
    {
        "rule_id": "R-08",
        "title": "Diare/ISPA berulang pada anak berisiko atau stunting",
        "condition": {
            "all": [
                {"fact": "infeksi_berulang", "op": "eq", "value": True},
                {
                    "any": [
                        {"fact": "stunting_risk", "op": "eq", "value": True},
                        {"fact": "stunting", "op": "eq", "value": True},
                        {"fact": "underweight", "op": "eq", "value": True},
                    ]
                },
            ]
        },
        "action": {
            "band": "rujukan",
            "conclusion": "Infeksi berulang memperberat risiko gizi",
            "level": 2,
            "assert": {"infection_risk": True},
            "recommendations": [
                {
                    "type": "pemeriksaan",
                    "content": "Tata laksana infeksi penyerta dan edukasi sanitasi, "
                    "cuci tangan, serta air minum aman.",
                    "urgency": "terjadwal",
                    "guideline_ref": PNPK,
                },
            ],
        },
        "cf": 0.78,
        "priority": 85,
        "level": 2,
        "source_ref": PNPK,
    },
    {
        "rule_id": "R-09",
        "title": "Pertumbuhan normal tanpa faktor risiko",
        "condition": {
            "all": [
                {"fact": "z_wfa", "op": "gte", "value": -2.0},
                {"fact": "z_wfa", "op": "lte", "value": 1.0},
                {"fact": "z_lhfa", "op": "gte", "value": -2.0},
                {"fact": "risk_count", "op": "lt", "value": 2},
            ]
        },
        "action": {
            "band": "klasifikasi",
            "conclusion": "Pertumbuhan normal",
            "level": 0,
            "assert": {"normal_growth": True},
            "recommendations": [
                {
                    "type": "edukasi",
                    "content": "Pertahankan pemberian makan bergizi seimbang dan "
                    "datang ke Posyandu setiap bulan.",
                    "urgency": "rutin",
                    "guideline_ref": KIA,
                },
                {
                    "type": "imunisasi",
                    "content": "Lengkapi imunisasi sesuai jadwal dan beri vitamin A "
                    "sesuai usia.",
                    "urgency": "rutin",
                    "guideline_ref": KIA,
                },
            ],
        },
        "cf": 0.92,
        "priority": 50,
        "level": 0,
        "source_ref": PKM,
    },
    {
        "rule_id": "R-10",
        "title": "Data kritis tidak lengkap / tidak masuk akal",
        "condition": {
            "any": [
                {"fact": "data_valid", "op": "eq", "value": False},
                {"fact": "data_complete", "op": "eq", "value": False},
            ]
        },
        "action": {
            "band": "rujukan",
            "conclusion": "Data belum lengkap — perlu pengukuran/data tambahan",
            "level": 1,
            "assert": {},
            "recommendations": [
                {
                    "type": "ukur_ulang",
                    "content": "Lengkapi data yang kosong atau ukur ulang berat/panjang "
                    "badan sebelum klasifikasi dipakai.",
                    "urgency": "segera",
                    "guideline_ref": KIA,
                },
            ],
        },
        "cf": 0.60,
        "priority": 95,
        "level": 1,
        "source_ref": "RB-04 & R-10 (proposal)",
    },
]
