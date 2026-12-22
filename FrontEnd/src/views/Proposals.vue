<script setup>
import {
  ref,
  reactive,
  watch,
  onMounted,
  onBeforeUnmount,
  computed,
} from "vue";
import { useRoute, useRouter } from "vue-router";
import { useApp } from "../stores/app";
import Icon from "../components/Icon.vue";
const app = useApp(),
  route = useRoute(),
  router = useRouter();
const filters = reactive({
  q: "",
  category: "",
  district: "",
  village: "",
  opd: "",
  status: "",
  missing_opd: false,
  sort: "id",
});
const rows = ref([]),
  total = ref(0),
  page = ref(1),
  loading = ref(true),
  error = ref(""),
  exporting = ref(false),
  showFilters = ref(false),
  showCreate = ref(false),
  creating = ref(false),
  createError = ref("");
const newProposal = reactive({
  proposer: "",
  dictionary: "",
  description: "",
  address: "",
  district: app.district || "",
  village: app.village || "",
  category: "Fisik",
  cost: null,
  beneficiaries: null,
  notes: "",
});
async function createProposal() {
  creating.value = true;
  createError.value = "";
  try {
    await app.api("/proposals", {
      method: "POST",
      body: JSON.stringify({
        ...newProposal,
        year: app.year,
        cost: newProposal.cost === "" ? null : newProposal.cost,
        beneficiaries:
          newProposal.beneficiaries === "" ? null : newProposal.beneficiaries,
      }),
    });
    app.notify("Usulan baru berhasil ditambahkan.");
    showCreate.value = false;
    Object.assign(newProposal, {
      proposer: "",
      dictionary: "",
      description: "",
      address: "",
      district: app.district || "",
      village: app.village || "",
      category: "Fisik",
      cost: null,
      beneficiaries: null,
      notes: "",
    });
    await load();
    await app.loadOptions();
  } catch (e) {
    createError.value = e.message;
  } finally {
    creating.value = false;
  }
}
const pages = computed(() => Math.max(1, Math.ceil(total.value / 15)));
const filterCount = computed(
  () =>
    Object.entries(filters).filter(([k, v]) => k !== "sort" && k !== "q" && v)
      .length,
);
let timer,
  sequence = 0,
  disposed = false;
function params() {
  return new URLSearchParams(
    Object.fromEntries(
      Object.entries({ ...filters, year: app.year }).filter(
        ([, v]) => v !== "" && v !== false,
      ),
    ),
  );
}
async function load() {
  const request = ++sequence;
  loading.value = true;
  error.value = "";
  try {
    const p = params();
    p.set("page", page.value);
    const d = await app.api("/proposals?" + p);
    if (request === sequence && !disposed) {
      rows.value = d.items;
      total.value = d.total;
    }
  } catch (e) {
    if (request === sequence && !disposed) error.value = e.message;
  } finally {
    if (request === sequence && !disposed) loading.value = false;
  }
}
function applyRoute() {
  for (const k in filters)
    filters[k] =
      k === "missing_opd"
        ? route.query[k] === "true"
        : String(route.query[k] || (k === "sort" ? "id" : ""));
  page.value = 1;
  load();
}
function update() {
  clearTimeout(timer);
  timer = setTimeout(() => {
    const q = Object.fromEntries(
      Object.entries(filters).filter(
        ([k, v]) => v !== "" && v !== false && !(k === "sort" && v === "id"),
      ),
    );
    router.replace({ query: q });
  }, 250);
}
watch(filters, update);
watch(() => route.query, applyRoute);
onMounted(applyRoute);
onBeforeUnmount(() => {
  disposed = true;
  clearTimeout(timer);
});
function reset() {
  Object.assign(filters, {
    q: "",
    category: "",
    district: "",
    village: "",
    opd: "",
    status: "",
    missing_opd: false,
    sort: "id",
  });
}
async function download() {
  exporting.value = true;
  try {
    const r = await app.api("/proposals/export?" + params(), { raw: true });
    const url = URL.createObjectURL(await r.blob());
    const a = document.createElement("a");
    a.href = url;
    a.download = `priora-musrenbang-${app.year}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  } catch (e) {
    app.notify(e.message);
  } finally {
    exporting.value = false;
  }
}
function changePage(delta) {
  page.value += delta;
  load();
}
const title = (p) => p.dictionary.replace(/^\[+[^\])]+[\])]\s*-?\s*/, "");
const status = (p) =>
  p.decision !== "Belum dibahas"
    ? p.decision
    : p.completeness === "Belum diperiksa" &&
        p.feasibility === "Belum diperiksa"
      ? "Belum diverifikasi"
      : "Dalam verifikasi";
</script>
<template>
  <div class="page-heading">
    <div>
      <span class="eyebrow">ASPIRASI MASYARAKAT</span>
      <h1>Musrenbang</h1>
      <p>Kelola, verifikasi, dan tentukan prioritas usulan pembangunan.</p>
    </div>
    <div class="actions">
      <button
        v-if="app.canInputProposal"
        class="btn primary"
        @click="showCreate = !showCreate"
      >
        <Icon name="plus" :size="17" />{{
          app.role === "kecamatan" ? "Input Usulan Kecamatan" : "Input Usulan"
        }}
      </button>
      <button class="btn" @click="download" :disabled="exporting || loading">
        <Icon name="download" :size="17" />{{
          exporting ? "Mengekspor…" : "Ekspor CSV"
        }}
      </button>
    </div>
  </div>
  <section v-if="showCreate && app.canInputProposal" class="panel" style="margin-bottom: 1rem">
    <div class="list-heading">
      <div>
        <h2>
          {{ app.role === "kecamatan" ? "Input Usulan Kecamatan" : "Input Usulan Musrenbang" }}
        </h2>
        <p>Tambahkan usulan pembangunan baru untuk tahun anggaran {{ app.year }}.</p>
      </div>
    </div>
    <form
      @submit.prevent="createProposal"
      style="display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 0.9rem; margin-top: 0.85rem"
    >
      <label>
        Pengusul
        <input v-model="newProposal.proposer" required placeholder="Nama pengusul / RT / RW" />
      </label>
      <label>
        Kamus Usulan
        <input v-model="newProposal.dictionary" required placeholder="Judul kamus usulan" />
      </label>
      <label>
        Jenis Usulan
        <select v-model="newProposal.category">
          <option v-for="c in ['Fisik', 'Non Fisik', 'Hibah', 'Lainnya']" :key="c" :value="c">
            {{ c }}
          </option>
        </select>
      </label>
      <label>
        Kecamatan
        <input
          v-model="newProposal.district"
          required
          :readonly="Boolean(app.district && (app.role === 'kecamatan' || app.role === 'kelurahan'))"
          placeholder="Nama kecamatan"
        />
      </label>
      <label>
        Kelurahan
        <input
          v-model="newProposal.village"
          :required="app.role === 'kelurahan'"
          :readonly="Boolean(app.village && app.role === 'kelurahan')"
          placeholder="Nama kelurahan"
        />
      </label>
      <label>
        Alamat / Lokasi
        <input v-model="newProposal.address" required placeholder="Jalan, RT/RW" />
      </label>
      <label>
        Perkiraan Biaya (Rp)
        <input v-model.number="newProposal.cost" type="number" min="0" placeholder="Opsional" />
      </label>
      <label>
        Penerima Manfaat
        <input v-model.number="newProposal.beneficiaries" type="number" min="0" placeholder="Opsional" />
      </label>
      <label style="grid-column: 1 / -1">
        Uraian Usulan
        <textarea v-model="newProposal.description" required rows="2" placeholder="Jelaskan kebutuhan dan lokasi usulan"></textarea>
      </label>
      <div style="grid-column: 1 / -1; display: flex; gap: 0.75rem; align-items: center">
        <button type="submit" class="btn primary" :disabled="creating">
          {{ creating ? "Menyimpan…" : "Simpan Usulan" }}
        </button>
        <button type="button" class="btn" @click="showCreate = false">Batal</button>
        <p v-if="createError" role="alert" class="error" style="margin: 0">{{ createError }}</p>
      </div>
    </form>
  </section>
  <section class="panel proposals-panel">
    <div class="list-heading">
      <div>
        <h2>
          Daftar usulan <span class="count-pill">{{ total }}</span>
        </h2>
        <p>Tahun anggaran {{ app.year }} · Data usulan masyarakat</p>
      </div>
      <span class="source-tag"
        ><Icon name="shield" :size="15" /> Jejak perubahan tersimpan</span
      >
    </div>
    <div class="tabs" aria-label="Jenis usulan">
      <button
        v-for="type in ['', 'Fisik', 'Non Fisik', 'Hibah']"
        :key="type"
        :class="{ selected: filters.category === type }"
        :aria-pressed="filters.category === type"
        @click="filters.category = type"
      >
        {{ type || "Semua usulan" }}
      </button>
    </div>
    <div class="table-tools">
      <label class="search-input"
        ><Icon name="search" :size="18" /><span class="sr-only"
          >Cari usulan</span
        ><input
          v-model="filters.q"
          placeholder="Cari ID, usulan, atau lokasi…" /></label
      ><label
        ><span class="sr-only">Kecamatan</span
        ><select v-model="filters.district">
          <option value="">Semua kecamatan</option>
          <option v-for="d in app.options.districts" :key="d">{{ d }}</option>
        </select></label
      ><button
        class="btn"
        @click="showFilters = !showFilters"
        :aria-expanded="showFilters"
      >
        <Icon name="filter" :size="17" />Filter<span
          v-if="filterCount"
          class="count-pill"
          >{{ filterCount }}</span
        >
      </button>
    </div>
    <div v-if="showFilters" class="advanced-filters">
      <label
        >Kelurahan<select v-model="filters.village">
          <option value="">Semua kelurahan</option>
          <option v-for="v in app.options.villages" :key="v">{{ v }}</option>
        </select></label
      ><label
        >OPD tujuan<select v-model="filters.opd">
          <option value="">Semua OPD</option>
          <option v-for="o in app.options.opds" :key="o">{{ o }}</option>
        </select></label
      ><label
        >Status<select v-model="filters.status">
          <option value="">Semua status</option>
          <option
            v-for="s in [
              'Belum diverifikasi',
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
      ><label class="checkbox-label"
        ><input type="checkbox" v-model="filters.missing_opd" /> OPD belum
        ditetapkan</label
      ><button class="btn" @click="reset">
        <Icon name="reset" :size="16" />Reset filter
      </button>
    </div>
    <div v-if="error" class="error-state" role="alert">
      <p>{{ error }}</p>
      <button class="btn" @click="load">Coba kembali</button>
    </div>
    <div v-else-if="loading" class="loading-state" role="status">
      Memuat daftar usulan…
    </div>
    <div v-else-if="!rows.length" class="empty-state">
      <Icon name="folder" :size="40" />
      <h2>Tidak ada usulan ditemukan</h2>
      <p>Sesuaikan filter untuk menemukan usulan yang Anda cari.</p>
      <button class="btn" @click="reset">Reset filter</button>
    </div>
    <div v-else class="table-wrap">
      <table>
        <caption class="sr-only">
          Daftar usulan Musrenbang tahun
          {{
            app.year
          }}
        </caption>
        <thead>
          <tr>
            <th>USULAN</th>
            <th>WILAYAH</th>
            <th>JENIS</th>
            <th>STATUS</th>
            <th :aria-sort="filters.sort === 'score' ? 'descending' : 'none'">
              <button
                class="sort-button"
                @click="
                  filters.sort = filters.sort === 'score' ? 'id' : 'score'
                "
              >
                SKOR <span aria-hidden="true">↓</span>
              </button>
            </th>
            <th><span class="sr-only">Detail</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="p in rows" :key="p.id">
            <td class="proposal-cell">
              <span class="record-id">#{{ p.source_id }}</span
              ><RouterLink :to="'/musrenbang/' + p.id" class="proposal-title">{{
                title(p)
              }}</RouterLink
              ><span class="table-subtext">{{
                p.opd || "OPD belum ditetapkan"
              }}</span>
            </td>
            <td>
              <strong class="location-name">{{ p.village }}</strong><span
                class="table-subtext"
                >{{ p.district }}</span
              >
            </td>
            <td>
              <span
                class="badge"
                :class="
                  p.category === 'Fisik'
                    ? 'badge-blue'
                    : p.category === 'Non Fisik'
                      ? 'badge-teal'
                      : 'badge-purple'
                "
                >{{ p.category }}</span
              >
            </td>
            <td>
              <span
                class="badge"
                :class="
                  status(p) === 'Direkomendasikan' ? 'badge-teal' : 'badge-gray'
                "
                ><span class="status-dot"></span>{{ status(p) }}</span
              >
            </td>
            <td>
              <span class="score" :class="{ scored: p.score !== null }">{{
                p.score ?? "—"
              }}</span>
            </td>
            <td>
              <RouterLink
                :to="'/musrenbang/' + p.id"
                class="icon-button"
                :aria-label="'Buka usulan ' + p.source_id"
                ><Icon name="next" :size="18"
              /></RouterLink>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="pagination">
      <span
        >{{ total ? (page - 1) * 15 + 1 : 0 }}–{{
          Math.min(page * 15, total)
        }}
        dari {{ total }} usulan</span
      >
      <div>
        <button
          class="icon-button"
          aria-label="Halaman sebelumnya"
          :disabled="page <= 1 || loading"
          @click="changePage(-1)"
        >
          <Icon name="prev" :size="17" /></button
        ><span>Halaman {{ page }} dari {{ pages }}</span
        ><button
          class="icon-button"
          aria-label="Halaman berikutnya"
          :disabled="page >= pages || loading"
          @click="changePage(1)"
        >
          <Icon name="next" :size="17" />
        </button>
      </div>
    </div>
  </section>
</template>
