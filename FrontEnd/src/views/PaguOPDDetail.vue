<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { useApp } from "../stores/app";
import Icon from "../components/Icon.vue";

const app = useApp();
const route = useRoute();
const opd = ref(null);
const categories = ref([]);
const rows = ref([]);
const criteria = ref([]);
const criteriaVersion = ref(1);
const total = ref(0);
const page = ref(1);
const pageSize = 20;
const loading = ref(true);
const error = ref("");
const modal = ref(false);
const saving = ref(false);
const editingId = ref(null);
const filters = reactive({ kategori_id: String(route.query.kategori_id || ""), q: "" });
const form = reactive({ opd_id: "", kategori_belanja_id: "", uraian: "", uraian_belanja: "", nilai: 0, tags: "", scores: {}, criteria_version: 1 });
const pageCount = computed(() => Math.max(1, Math.ceil(total.value / pageSize)));
const pageTotal = computed(() => rows.value.reduce((sum, item) => sum + Number(item.nilai || 0), 0));
const draftScore = computed(() => {
  if (!criteria.value.length || criteria.value.some((item) => form.scores[item.key] == null)) return null;
  return criteria.value.reduce((sum, item) => sum + (Number(form.scores[item.key]) / 5) * Number(item.weight), 0);
});
const money = (value) => new Intl.NumberFormat("id-ID", { style: "currency", currency: "IDR", maximumFractionDigits: 0 }).format(value || 0);

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const overview = await app.api(`/pagu-opd?year=${app.year}`);
    opd.value = overview.opds.find((item) => item.id === Number(route.params.id));
    if (!opd.value) throw new Error("Perangkat daerah tidak ditemukan.");
    categories.value = overview.all_categories;
    criteria.value = overview.criteria.items;
    criteriaVersion.value = overview.criteria.version;
    const params = new URLSearchParams({ year: app.year, opd_id: route.params.id, page: page.value, size: pageSize });
    if (filters.kategori_id) params.set("kategori_id", filters.kategori_id);
    if (filters.q) params.set("q", filters.q);
    const detail = await app.api(`/rincian-anggaran?${params}`);
    rows.value = detail.items;
    total.value = detail.total;
  } catch (e) { error.value = e.message; }
  finally { loading.value = false; }
}
let searchTimer;
watch(() => filters.kategori_id, () => { page.value = 1; load(); });
watch(() => filters.q, () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(() => { page.value = 1; load(); }, 250);
});
watch(() => route.query.kategori_id, (value) => { filters.kategori_id = String(value || ""); });
watch(() => app.year, load);
onMounted(load);
onBeforeUnmount(() => clearTimeout(searchTimer));

function openCreate() {
  editingId.value = null;
  Object.assign(form, { opd_id: opd.value.id, kategori_belanja_id: filters.kategori_id || "", uraian: "", uraian_belanja: "", nilai: 0, tags: "", scores: Object.fromEntries(criteria.value.map((item) => [item.key, null])), criteria_version: criteriaVersion.value });
  modal.value = true;
}
function openEdit(row) {
  editingId.value = row.id;
  Object.assign(form, { opd_id: row.opd_id, kategori_belanja_id: row.kategori_belanja_id, uraian: row.uraian, uraian_belanja: row.uraian_belanja || "", nilai: row.nilai, tags: row.tags || "", scores: Object.fromEntries(criteria.value.map((item) => [item.key, row.scores?.[item.key] ?? null])), criteria_version: criteriaVersion.value });
  modal.value = true;
}
async function save() {
  saving.value = true;
  try {
    const body = { ...form, opd_id: Number(form.opd_id), kategori_belanja_id: Number(form.kategori_belanja_id), nilai: Number(form.nilai), tahun: app.year, criteria_version: criteriaVersion.value };
    await app.api(editingId.value ? `/rincian-anggaran/${editingId.value}` : "/rincian-anggaran", { method: editingId.value ? "PUT" : "POST", body: JSON.stringify(body) });
    modal.value = false;
    app.notify(editingId.value ? "Rincian anggaran diperbarui." : "Rincian anggaran ditambahkan.");
    await load();
  } catch (e) { app.notify(e.message); }
  finally { saving.value = false; }
}
async function remove(row) {
  if (!window.confirm(`Hapus rincian “${row.uraian}” senilai ${money(row.nilai)}?`)) return;
  try {
    await app.api(`/rincian-anggaran/${row.id}`, { method: "DELETE" });
    app.notify("Rincian anggaran dihapus.");
    if (rows.value.length === 1 && page.value > 1) page.value--;
    await load();
  } catch (e) { app.notify(e.message); }
}
function changePage(delta) { page.value += delta; load(); }
</script>

<template>
  <div class="pagu-back-link"><RouterLink to="/pagu-opd"><Icon name="back" :size="16" />Kembali ke matriks Pagu OPD</RouterLink><button class="btn primary" @click="openCreate"><Icon name="plus" :size="16" />Tambah rincian anggaran</button></div>
  <div v-if="error" role="alert" class="error-state panel"><p>{{ error }}</p><button class="btn" @click="load">Coba kembali</button></div>
  <template v-else-if="opd">
    <section class="panel pagu-opd-identity"><div class="opd-identity-icon"><Icon name="building" :size="24" /></div><div class="opd-identity-copy"><span class="badge badge-teal">Perangkat Daerah</span><h1>{{ opd.nama }}</h1></div><div class="opd-identity-total"><span>Total pagu belanja</span><strong>{{ money(opd.subtotal) }}</strong></div></section>
    <div class="pagu-detail-metrics"><section class="panel"><span>Total pagu belanja OPD</span><strong>{{ money(opd.subtotal) }}</strong></section><section class="panel"><span>Total item rincian belanja</span><strong>{{ opd.item_count }} <small>rincian</small></strong></section><section class="panel"><span>Kategori belanja terisi</span><strong>{{ opd.kategori_count }} <small>kategori</small></strong></section></div>
    <section class="panel pagu-details">
      <div class="list-heading"><div><h2>Rincian belanja</h2><p>Daftar alokasi untuk {{ opd.nama }} · TA {{ app.year }}</p></div></div>
      <div class="table-tools pagu-detail-tools"><label class="search-input"><Icon name="search" :size="18" /><span class="sr-only">Cari kegiatan atau belanja</span><input v-model="filters.q" placeholder="Cari uraian, keterangan, atau tag…" /></label><label><span class="sr-only">Filter kategori</span><select v-model="filters.kategori_id"><option value="">Semua kategori belanja</option><option v-for="category in categories" :key="category.id" :value="category.id">[{{ category.kelompok }}] {{ category.kategori }}</option></select></label><button v-if="filters.q || filters.kategori_id" class="btn" @click="filters.q = ''; filters.kategori_id = ''"><Icon name="reset" :size="16" />Reset</button></div>
      <div v-if="loading" role="status" class="loading-state">Memuat rincian belanja…</div>
      <div v-else-if="!rows.length" class="empty-state"><h3>Belum ada rincian belanja</h3><p>Tambahkan rincian anggaran untuk perangkat daerah ini.</p><button class="btn primary" @click="openCreate"><Icon name="plus" :size="16" />Tambah rincian</button></div>
      <div v-else class="table-wrap"><table class="pagu-detail-table"><thead><tr><th>No</th><th>Kategori belanja</th><th>Uraian kegiatan/program</th><th>Rincian belanja</th><th class="number-cell">Pagu anggaran</th><th>Skor prioritas</th><th>Tags/label</th><th class="actions-cell">Aksi</th></tr></thead><tbody>
        <tr v-for="(row, index) in rows" :key="row.id"><td>{{ (page - 1) * pageSize + index + 1 }}</td><td><span class="category-type-badge">{{ categories.find((item) => item.id === row.kategori_belanja_id)?.kelompok || 'UMUM' }}</span><strong class="detail-category-name">{{ row.kategori }}</strong></td><td class="description-cell">{{ row.uraian || '–' }}</td><td class="description-cell">{{ row.uraian_belanja || '–' }}</td><td class="number-cell">{{ money(row.nilai) }}</td><td class="number-cell"><span v-if="row.score != null" class="priority-score">{{ Number(row.score).toLocaleString('id-ID', { maximumFractionDigits: 2 }) }}<small>/100</small></span><span v-else class="muted">Belum dinilai</span></td><td><div class="pagu-tags"><span v-for="tag in (row.tags || '').split(/\s+/).filter(Boolean)" :key="tag">{{ tag }}</span><span v-if="!row.tags">–</span></div></td><td class="actions-cell"><button class="icon-button" :aria-label="`Edit ${row.uraian}`" title="Edit rincian" @click="openEdit(row)"><Icon name="settings" :size="17" /></button><button class="icon-button danger-icon" :aria-label="`Hapus ${row.uraian}`" title="Hapus rincian" @click="remove(row)"><Icon name="close" :size="17" /></button></td></tr>
      </tbody><tfoot><tr><td colspan="4" class="number-cell">Total pagu belanja (halaman ini)</td><td class="number-cell">{{ money(pageTotal) }}</td><td colspan="3"></td></tr></tfoot></table></div>
      <div v-if="!loading && total" class="pagination"><span>Halaman {{ page }} dari {{ pageCount }} · {{ total }} item</span><div><button class="icon-button" aria-label="Halaman sebelumnya" :disabled="page <= 1" @click="changePage(-1)"><Icon name="prev" /></button><button class="icon-button" aria-label="Halaman berikutnya" :disabled="page >= pageCount" @click="changePage(1)"><Icon name="next" /></button></div></div>
    </section>
  </template>

  <div v-if="modal && opd" class="modal-backdrop" @click.self="modal = false"><section class="modal-card" role="dialog" aria-modal="true" aria-labelledby="rincian-title"><div class="modal-heading"><div><span class="eyebrow">TA {{ app.year }} · {{ opd.nama }}</span><h2 id="rincian-title">{{ editingId ? 'Edit rincian anggaran' : 'Tambah rincian anggaran' }}</h2></div><button class="icon-button" aria-label="Tutup" @click="modal = false"><Icon name="close" /></button></div><form class="pagu-form" @submit.prevent="save"><label class="full-field">Kategori belanja<select v-model="form.kategori_belanja_id" required><option value="" disabled>Pilih kategori</option><option v-for="category in categories" :key="category.id" :value="category.id">[{{ category.kelompok }}] {{ category.kategori }}</option></select></label><label class="full-field">Uraian program/kegiatan<input v-model.trim="form.uraian" required maxlength="500" /></label><label class="full-field">Uraian belanja/keterangan<textarea v-model.trim="form.uraian_belanja" rows="2" maxlength="1000" /></label><label class="full-field">Pagu anggaran (rupiah)<input v-model.number="form.nilai" required type="number" min="0" step="1000" /></label><label class="full-field">Tags/label<input v-model.trim="form.tags" maxlength="1000" placeholder="#PrioritasDaerah #MandatorySpending" /></label>
      <fieldset class="priority-scoring full-field"><legend>Penilaian kriteria prioritas</legend><p class="muted">Beri nilai 0–5 pada setiap kriteria. Skor akhir dihitung berdasarkan bobot.</p><label v-for="criterion in criteria" :key="criterion.key" class="priority-criterion"><strong>{{ criterion.name }}</strong><span class="criterion-weight">Bobot {{ Number(criterion.weight).toLocaleString('id-ID') }}%</span><small v-if="criterion.description">{{ criterion.description }}</small><select v-model="form.scores[criterion.key]"><option :value="null">Belum dinilai</option><option v-for="value in 6" :key="value - 1" :value="value - 1">{{ value - 1 }} dari 5</option></select></label><div class="priority-preview">Skor prioritas sementara <strong>{{ draftScore == null ? 'Belum lengkap' : `${draftScore.toLocaleString('id-ID', { maximumFractionDigits: 2 })} / 100` }}</strong></div></fieldset>
      <div class="modal-actions"><button type="button" class="btn" @click="modal = false">Batal</button><button class="btn primary" :disabled="saving"><Icon name="save" :size="16" />{{ saving ? 'Menyimpan…' : 'Simpan rincian' }}</button></div></form></section></div>
</template>
