<script setup>
import { computed, onMounted, ref, watch } from "vue";
import { onBeforeRouteLeave, useRoute } from "vue-router";
import { useApp } from "../stores/app";
import Icon from "../components/Icon.vue";
const route = useRoute(),
  app = useApp(),
  data = ref(null),
  form = ref(null),
  loading = ref(true),
  saving = ref(false),
  error = ref(""),
  saveError = ref(""),
  tab = ref("review"),
  baseline = ref(""),
  validating = ref(false),
  valError = ref(""),
  valForm = ref(null);
const validationOptions = computed(() => {
  if (app.role === "kelurahan")
    return ["Disetujui Kelurahan", "Perlu perbaikan", "Ditolak"];
  if (app.role === "kecamatan")
    return ["Disetujui Kecamatan", "Perlu perbaikan", "Ditolak"];
  return [
    "Belum divalidasi",
    "Disetujui Kelurahan",
    "Disetujui Kecamatan",
    "Perlu perbaikan",
    "Ditolak",
  ];
});
const fields = computed(() =>
  (data.value?.criteria.items || []).map((c) => [
    c.key,
    c.name,
    Number(c.weight),
    c.description,
  ]),
);
const dirty = computed(
  () => form.value && JSON.stringify(form.value) !== baseline.value,
);
const score = computed(() =>
  !form.value ||
  fields.value.some(
    ([k]) =>
      form.value.scores[k] === null || form.value.scores[k] === undefined,
  )
    ? null
    : fields.value.reduce(
        (s, [k, , w]) => s + (form.value.scores[k] / 5) * w,
        0,
      ),
);
async function load() {
  loading.value = true;
  error.value = "";
  try {
    data.value = await app.api("/proposals/" + route.params.id);
    const p = data.value.proposal;
    form.value = {
      version: p.version,
      criteria_version: data.value.criteria.version,
      opd: p.opd,
      category: p.category,
      completeness: p.completeness,
      feasibility: p.feasibility,
      decision: p.decision,
      notes: p.notes,
      evidence: p.evidence,
      scores: Object.fromEntries(
        fields.value.map(([k]) => [k, p.scores[k] ?? null]),
      ),
      cost: p.cost,
      beneficiaries: p.beneficiaries,
      reason: "",
    };
    baseline.value = JSON.stringify(form.value);
    valForm.value = {
      version: p.version,
      validation_status:
        p.validation_status === "Belum divalidasi" && app.role === "kelurahan"
          ? "Disetujui Kelurahan"
          : p.validation_status === "Belum divalidasi" &&
              app.role === "kecamatan"
            ? "Disetujui Kecamatan"
            : p.validation_status || "Belum divalidasi",
      validation_notes: p.validation_notes || "",
      reason: "",
    };
  } catch (e) {
    error.value = e.message;
  } finally {
    loading.value = false;
  }
}
async function saveValidation() {
  validating.value = true;
  valError.value = "";
  try {
    await app.api("/proposals/" + route.params.id + "/validate", {
      method: "PATCH",
      body: JSON.stringify(valForm.value),
    });
    app.notify("Validasi usulan berhasil disimpan.");
    await load();
  } catch (e) {
    valError.value = e.message;
  } finally {
    validating.value = false;
  }
}
async function save() {
  saving.value = true;
  saveError.value = "";
  try {
    await app.api("/proposals/" + route.params.id, {
      method: "PATCH",
      body: JSON.stringify(form.value),
    });
    baseline.value = JSON.stringify(form.value);
    valForm.value = {
      version: p.version,
      validation_status:
        p.validation_status === "Belum divalidasi" && app.role === "kelurahan"
          ? "Disetujui Kelurahan"
          : p.validation_status === "Belum divalidasi" &&
              app.role === "kecamatan"
            ? "Disetujui Kecamatan"
            : p.validation_status || "Belum divalidasi",
      validation_notes: p.validation_notes || "",
      reason: "",
    };
    app.notify("Verifikasi dan jejak perubahan berhasil disimpan.");
    await load();
    await app.loadOptions();
  } catch (e) {
    saveError.value = e.message;
  } finally {
    saving.value = false;
  }
}
onMounted(load);
onBeforeRouteLeave(
  () =>
    !dirty.value ||
    window.confirm("Ada perubahan belum disimpan. Tinggalkan halaman?"),
);
function beforeUnload(e) {
  if (dirty.value) {
    e.preventDefault();
    e.returnValue = "";
  }
}
import { onBeforeUnmount } from "vue";
window.addEventListener("beforeunload", beforeUnload);
onBeforeUnmount(() => window.removeEventListener("beforeunload", beforeUnload));
const date = (s) =>
  new Date(/[Z+]/.test(s) ? s : s + "Z").toLocaleString("id-ID", {
    timeZone: "Asia/Jakarta",
  });
const sourceTitle = computed(() =>
  data.value?.proposal.dictionary.replace(/^\[+[^\])]+[\])]\s*-?\s*/, ""),
);
</script>
<template>
  <RouterLink to="/musrenbang" class="back-link"
    ><Icon name="back" :size="17" />Kembali ke daftar usulan</RouterLink
  >
  <div v-if="error" class="error-state" role="alert">
    <p>{{ error }}</p>
    <button class="btn" @click="load">Coba kembali</button>
  </div>
  <div v-else-if="loading" class="loading-state" role="status">
    Memuat detail usulan…
  </div>
  <template v-else-if="data && form"
    ><div class="page-heading detail-heading">
      <div>
        <span class="eyebrow"
          >USULAN #{{ data.proposal.source_id }} · TA
          {{ data.proposal.year }}</span
        >
        <h1>{{ sourceTitle }}</h1>
        <p>
          <Icon name="pin" :size="16" />{{ data.proposal.village }} ·
          {{ data.proposal.district }}
        </p>
      </div>
      <span class="badge badge-blue">{{ data.proposal.category }}</span>
    </div>
    <div class="detail-grid">
      <aside class="detail-context">
        <section class="panel context-panel">
          <h2>Informasi usulan</h2>
          <dl>
            <dt>Uraian kebutuhan</dt>
            <dd class="pre-wrap">{{ data.proposal.description }}</dd>
            <dt>Lokasi</dt>
            <dd>{{ data.proposal.address }}</dd>
            <dt>Pengusul</dt>
            <dd>{{ data.proposal.proposer }}</dd>
            <dt>Tanggal usulan</dt>
            <dd>{{ data.proposal.submitted_date }}</dd>
            <dt>OPD tujuan saat ini</dt>
            <dd>{{ data.proposal.opd || "Belum ditetapkan" }}</dd>
          </dl>
        </section>
        <section v-if="data.candidates.length" class="panel related-panel">
          <h2><Icon name="alert" :size="18" />Perlu pemeriksaan hubungan</h2>
          <p>Kesamaan teks dan lokasi bukan keputusan duplikasi.</p>
          <RouterLink
            v-for="c in data.candidates"
            :key="c.id"
            :to="'/musrenbang/' + c.id"
            ><strong>#{{ c.source_id }} · {{ c.relation }}</strong
            ><small>{{ c.dictionary }}</small
            ><Icon name="next" :size="16"
          /></RouterLink>
        </section>
        <div class="info-strip">
          <Icon name="shield" :size="20" /><span
            >Setiap perubahan verifikasi dicatat dalam riwayat usulan.</span
          >
        </div>
      </aside>
      <section class="panel review-panel">
        <div class="tabs">
          <button
            :class="{ selected: tab === 'review' }"
            :aria-pressed="tab === 'review'"
            @click="tab = 'review'"
          >
            Verifikasi & penilaian</button
          ><button
            :class="{ selected: tab === 'history' }"
            :aria-pressed="tab === 'history'"
            @click="tab = 'history'"
          >
            Riwayat <span class="count-pill">{{ data.history.length }}</span>
          </button>
        </div>
        <form
          v-if="tab === 'review' && app.canValidateProposal && valForm"
          @submit.prevent="saveValidation"
          class="review-form"
          style="margin-bottom: 1.5rem; padding-bottom: 1.25rem; border-bottom: 1px solid var(--border)"
        >
          <div class="section-heading">
            <span>VAL</span>
            <div>
              <h2>Validasi Usulan</h2>
              <p>
                Status saat ini:
                <strong>{{ data.proposal.validation_status || "Belum divalidasi" }}</strong>
              </p>
            </div>
          </div>
          <div class="form-grid">
            <label>
              Status validasi
              <select v-model="valForm.validation_status">
                <option v-for="s in validationOptions" :key="s" :value="s">
                  {{ s }}
                </option>
              </select>
            </label>
            <label class="full">
              Catatan validasi
              <textarea
                v-model="valForm.validation_notes"
                rows="2"
                placeholder="Catatan hasil validasi kelurahan/kecamatan"
              ></textarea>
            </label>
            <label class="full">
              Alasan validasi
              <input
                v-model="valForm.reason"
                required
                minlength="5"
                placeholder="Minimal 5 karakter alasan validasi"
              />
            </label>
          </div>
          <p v-if="valError" role="alert" class="error">{{ valError }}</p>
          <div class="form-actions">
            <button type="submit" class="btn primary" :disabled="validating">
              <Icon name="check" :size="16" />
              {{ validating ? "Menyimpan…" : "Simpan validasi" }}
            </button>
          </div>
        </form>
        <div
          v-if="tab === 'review' && !app.canVerifyMusrenbang"
          class="review-hint"
        >
          <Icon name="shield" :size="18" />
          <p>
            Verifikasi teknis dan penilaian skor prioritas Musrenbang dilakukan
            oleh User Bidang atau Administrator.
          </p>
        </div>
        <form
          v-if="tab === 'review' && app.canVerifyMusrenbang"
          @submit.prevent="save"
          class="review-form"
        >
          <div class="section-heading">
            <span>01</span>
            <div>
              <h2>Verifikasi usulan</h2>
              <p>
                Pastikan informasi dan kelayakan sebelum menentukan prioritas.
              </p>
            </div>
          </div>
          <div class="form-grid">
            <label
              >Jenis usulan<select v-model="form.category">
                <option
                  v-for="c in ['Fisik', 'Non Fisik', 'Hibah', 'Lainnya']"
                  :key="c"
                >
                  {{ c }}
                </option>
              </select></label
            ><label
              >Kelengkapan informasi<select v-model="form.completeness">
                <option
                  v-for="s in [
                    'Belum diperiksa',
                    'Perlu dilengkapi',
                    'Lengkap',
                  ]"
                  :key="s"
                >
                  {{ s }}
                </option>
              </select></label
            ><label class="full"
              >OPD tujuan<input
                v-model="form.opd"
                list="opds"
                placeholder="Pilih atau isi OPD penanggung jawab"
                maxlength="250" /><datalist id="opds">
                <option
                  v-for="o in app.options.opds"
                  :value="o"
                  :key="o"
                /></datalist></label
            ><label
              >Kelayakan teknis<select v-model="form.feasibility">
                <option
                  v-for="s in [
                    'Belum diperiksa',
                    'Perlu survei',
                    'Layak',
                    'Tidak layak',
                  ]"
                  :key="s"
                >
                  {{ s }}
                </option>
              </select></label
            ><label
              >Penerima manfaat (orang)<input
                type="number"
                min="0"
                max="100000000"
                :value="form.beneficiaries"
                @input="
                  form.beneficiaries =
                    $event.target.value === ''
                      ? null
                      : Number($event.target.value)
                "
                placeholder="Belum terverifikasi" /></label
            ><label class="full"
              >Perkiraan biaya terverifikasi (Rp)<input
                type="number"
                min="0"
                max="1000000000000000"
                :value="form.cost"
                @input="
                  form.cost =
                    $event.target.value === ''
                      ? null
                      : Number($event.target.value)
                "
                placeholder="Kosongkan jika belum tersedia"
            /></label>
          </div>
          <div class="review-hint">
            <Icon name="alert" :size="18" />
            <p v-if="form.category === 'Fisik'">
              Periksa kondisi lapangan, ukuran, status aset/lahan, dan hubungan
              dengan pekerjaan lain.
            </p>
            <p v-else>
              Periksa sasaran penerima manfaat, kebutuhan, riwayat layanan,
              kesiapan, dan rencana tindak lanjut.
            </p>
          </div>
          <div class="section-heading">
            <span>02</span>
            <div>
              <h2>Penilaian prioritas</h2>
              <p>
                Kriteria tahun {{ data.proposal.year }} · versi
                {{ data.criteria.version }}.
                <RouterLink
                  v-if="app.isAdmin"
                  to="/pengaturan/kriteria"
                  class="text-link"
                  >Atur kriteria</RouterLink
                >
              </p>
            </div>
          </div>
          <div class="scoring">
            <div
              v-for="[key, label, weight, description] in fields"
              :key="key"
              class="score-field"
            >
              <label :for="key"
                >{{ label }}<small>Bobot {{ weight }}%</small
                ><small v-if="description">{{ description }}</small></label
              ><select :id="key" v-model="form.scores[key]">
                <option :value="null">Belum dinilai</option>
                <option v-for="n in [0, 1, 2, 3, 4, 5]" :key="n" :value="n">
                  {{ n }} / 5
                </option>
              </select>
            </div>
            <div class="score-total">
              <div>
                <strong>Skor prioritas</strong
                ><small>Σ (nilai ÷ 5 × bobot)</small>
              </div>
              <strong
                >{{
                  score === null
                    ? "Belum lengkap"
                    : score.toLocaleString("id-ID", {
                        maximumFractionDigits: 2,
                      })
                }}<small v-if="score !== null"> / 100</small></strong
              >
            </div>
          </div>
          <label
            >Bukti / dasar penilaian<textarea
              v-model="form.evidence"
              rows="3"
              maxlength="10000"
              placeholder="Tuliskan hasil survei, referensi dokumen, dan alasan setiap nilai yang diberikan."
            ></textarea>
          </label>
          <div class="section-heading">
            <span>03</span>
            <div>
              <h2>Hasil peninjauan</h2>
              <p>Rekomendasi ini menjadi bahan pembahasan pejabat berwenang.</p>
            </div>
          </div>
          <label
            >Hasil pembahasan<select v-model="form.decision">
              <option
                v-for="s in [
                  'Belum dibahas',
                  'Direkomendasikan',
                  'Cadangan',
                  'Dialihkan',
                  'Tidak dilanjutkan',
                ]"
                :key="s"
              >
                {{ s }}
              </option>
            </select></label
          ><label
            >Catatan verifikasi<textarea
              v-model="form.notes"
              rows="3"
              maxlength="10000"
              placeholder="Kekurangan data, hasil pemeriksaan, atau tindak lanjut yang dibutuhkan."
            ></textarea></label
          ><label
            >Alasan perubahan <span class="required">*</span
            ><textarea
              v-model="form.reason"
              minlength="5"
              maxlength="2000"
              required
              rows="2"
              placeholder="Jelaskan alasan perubahan untuk jejak audit."
            ></textarea>
          </label>
          <p v-if="saveError" class="error" role="alert">{{ saveError }}</p>
          <div class="save-bar">
            <span>{{
              dirty
                ? "Ada perubahan belum disimpan"
                : "Semua perubahan tersimpan"
            }}</span><button class="btn primary" :disabled="saving || !dirty">
              <Icon name="save" :size="17" />{{
                saving ? "Menyimpan…" : "Simpan verifikasi"
              }}
            </button>
          </div>
        </form>
        <div v-else class="history">
          <p v-if="!data.history.length" class="muted">
            Belum ada perubahan verifikasi.
          </p>
          <article v-for="h in data.history" :key="h.id">
            <span class="timeline-dot"><Icon name="check" :size="16" /></span>
            <div>
              <strong>{{ h.action }}</strong><small
                >{{ date(h.created_at) }} WIB · {{ h.actor }}</small
              >
              <p>{{ h.reason }}</p>
              <details v-if="Object.keys(h.changes).length">
                <summary>Rincian perubahan</summary>
                <div
                  v-for="(c, key) in h.changes"
                  :key="key"
                  class="change-row"
                >
                  <strong>{{ key }}</strong><span
                    >{{ c.before ?? "Belum diisi" }} →
                    {{ c.after ?? "Belum diisi" }}</span
                  >
                </div>
              </details>
            </div>
          </article>
        </div>
      </section>
    </div></template
  >
</template>
