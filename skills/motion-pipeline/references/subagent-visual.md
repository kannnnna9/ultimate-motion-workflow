# Jalur 3 (Opsi A) — Sub-Agent Visual Illustrator & Visual Critic

Arsitektur **1 Profil, 2 Model** memisahkan orkestrasi pipeline dari penulisan HTML/SVG dan audit visual tanpa mengganti model induk pengguna:

- **Orkestrator Utama (model induk aktif):** mengurus riset, brief, naskah, TTS/word timings, manifest audio, dan approval.
- **Sub-Agent Visual Illustrator & Visual Critic (`delegate_task`):** memakai **1 model frontier multimodal (coding + vision)** yang dipilih **secara eksplisit oleh user** melalui `delegation.provider` + `delegation.model` di `<HERMES_HOME>/config.yaml`.

## Aturan Pemilihan Model (Zero Hardcode)

UMP **dilarang keras** men-hardcode nama model/provider, menebak kemampuan frontier/vision dari nama string, menulis ke `config.yaml`, atau fallback diam-diam ke model induk.

User menetapkan sendiri 1 model multimodal pilihannya sekali lewat CLI Hermes:

```bash
hermes config get providers
hermes config set delegation.provider <provider-pilihan-user>
hermes config set delegation.model <model-frontier-multimodal-pilihan-user>
```

> Bila `delegation.provider` atau `delegation.model` kosong/placeholder (`auto`, `inherit`, `default`, `none`) atau provider tidak cocok dengan daftar aktif, UMP langsung berhenti (`SUBAGENT_MODEL_UNSET` / `SUBAGENT_PROVIDER_UNKNOWN`).

## Alur Handoff Ringkas (Loop Maksimal 2×)

1. **Cek konfigurasi delegasi (`check_subagent_config`)**
   - Panggil `ump_job(action='check_subagent_config')` sebelum memulai delegasi visual.
2. **Siapkan paket Illustrator (`prepare_illustrator_handoff`)**
   - Panggil `ump_job(action='prepare_illustrator_handoff', payload={job_id, rev, beats, ...})`.
   - Orkestrator hanya mengirim data terkunci (`beats[]`, `word_timings[]`, ringkasan audio, preset `style`, `safe_zones`, `camera-rig`).
   - Panggil `delegate_task` memakai payload siap pakai dari `result.delegate_task`. **DILARANG** menyisipkan field `provider` atau `model` ke argumen `delegate_task` (ditolak schema `additionalProperties`), dan **DILARANG** memberi Illustrator tool `web_search` atau `session_search`.
3. **Terapkan output Illustrator & render preview (`apply_illustrator_output` -> `ump_render`)**
   - Panggil `ump_job(action='apply_illustrator_output', payload={job_id, rev, output})` untuk memvalidasi schema (`html`, `beats`, `holds`, `shots`, `camera`) serta menyimpan komposisi + sidecar rencana visual.
   - Jalankan `ump_render(job_id, rev, target='preview')`.
4. **Siapkan audit Visual Critic (`prepare_critic_handoff`)**
   - Panggil `ump_job(action='prepare_critic_handoff', payload={job_id, rev, artifact_id})`.
   - UMP menghasilkan 1 contact sheet + maksimal 4 keyframe kritis (`<= 8` gambar) serta `static_audit` (`raw` + `hold_aware` termasuk **`camera_only_seconds`** dan **`suspect_dead_zones`** yang mendeteksi pan/zoom atas isi statis).
   - Panggil `delegate_task` dengan `result.delegate_task` (`images` + `context`). **Visual Critic dilarang menulis HTML/patch/kode** (`CRITIC_CODE_FORBIDDEN`).
5. **Evaluasi & Guard Vision (`evaluate_critic_report`)**
   - Panggil `ump_job(action='evaluate_critic_report', payload={job_id, rev, artifact_id, report})`.
   - **Vision Guard (`CRITIC_VISION_UNAVAILABLE`):** jika `vision_mode != "multimodal_pixels"` atau `frame_observations` mengandung penolakan/path-hint alih-alih bukti piksel nyata, UMP langsung menolak dan meminta user mengganti `delegation.model` ke model vision yang sebenarnya.
   - Bila `verdict == "reject"` dan `revision_round < 2`, `next_action == "revise_with_illustrator"` mengembalikan `revision_feedback` untuk diulang dari langkah 2. Pada putaran ke-2 yang masih gagal, `next_action == "escalate_to_operator"`.
