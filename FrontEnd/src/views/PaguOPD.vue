<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { useApp } from "../stores/app";
import Icon from "../components/Icon.vue";

const app = useApp();
const summary = ref({ opds: [], categories: [], all_jenis: [], grand_total: 0, grand_count: 0, total_all_records: 0 });
const loading = ref(true);
const error = ref("");
const modal = ref(false);
const saving = ref(false);
const editingId = ref(null);
const filters = reactive({ jenis: "ALL", q_opd: "" });
const form = reactive({ opd_id: "", kategori_belanja_id: "", uraian: "", uraian_belanja: "", nilai: 0, tags: "", scores: {}, criteria_version: 1 });
const categoryGroups = computed(() => {
  const groups = [];
  for (const category of summary.value.categories) {
    const previous = groups.at(-1);
    if (previous?.name === category.kelompok) previous.categories.push(category);
    else groups.push({ name: category.kelompok, categories: [category] });
  }
  return groups;
});
const money = (value) => new Intl.NumberFormat("id-ID", { style: "currency", currency: "IDR", maximumFractionDigits: 0 }).format(value || 0);
const cellMoney = (value) => value ? money(value) : "–";

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const params = new URLSearchParams({ year: app.year, jenis: filters.jenis });
    if (filters.q_opd) params.set("q_opd", filters.q_opd);
    summary.value = await app.api(`/pagu-opd?${params}`);
  } catch (e) { error.value = e.message; }
  finally { loading.value = false; }
}
let searchTimer;
watch(() => filters.jenis, load);
watch(() => filters.q_opd, () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(load, 250);
});
watch(() => app.year, load);
onMounted(load);
onBeforeUnmount(() => clearTimeout(searchTimer));

function openCreate(opdId = "", categoryId = "") {
  editingId.value = null;
  Object.assign(form, { opd_id: opdId, kategori_belanja_id: categoryId, uraian: "", uraian_belanja: "", nilai: 0, tags: "", scores: Object.fromEntries((summary.value.criteria?.items || []).map((item) => [item.key, null])), criteria_version: summary.value.criteria?.version || 1 });
  modal.value = true;
}
function openEdit(row) {
  editingId.value = row.id;
  Object.assign(form, { opd_id: row.opd_id, kategori_belanja_id: row.kategori_belanja_id, uraian: row.uraian, uraian_belanja: row.uraian_belanja || "", nilai: row.nilai, tags: row.tags || "", scores: { ...(row.scores || {}) }, criteria_version: summary.value.criteria?.version || 1 });
  modal.value = true;
}
async function save() {
  saving.value = true;
  try {
    const body = { ...form, opd_id: Number(form.opd_id), kategori_belanja_id: Number(form.kategori_belanja_id), nilai: Number(form.nilai), tahun: app.year };
    await app.api(editingId.value ? `/rincian-anggaran/${editingId.value}` : "/rincian-anggaran", {
      method: editingId.value ? "PUT" : "POST", body: JSON.stringify(body),
    });
    modal.value = false;
    app.notify(editingId.value ? "Rincian anggaran diperbarui." : "Rincian anggaran ditambahkan.");
    await load();
  } catch (e) { app.notify(e.message); }
  finally { saving.value = false; }
}
</script>

<template>
  <div class="page-heading">
    <div><span class="eyebrow">RUANG KERJA / PAGU</span><h1>Penyusunan Pagu</h1><p>Matriks rekapitulasi pagu belanja Perangkat Daerah. Pilih nama OPD untuk melihat dan mengelola rincian anggarannya.</p></div>
    <button class="btn primary" @click="openCreate" :disabled="!summary.all_opds?.length || !summary.all_categories?.length"><Icon name="plus" :size="17" />Tambah rincian anggaran</button>
  </div>

  <div class="pagu-metrics">
    <section class="panel pagu-metric"><span>Total pagu rekapitulasi</span><strong>{{ money(summary.grand_total) }}</strong><small>{{ summary.grand_count }} alokasi dalam tampilan ini</small></section>
    <section class="panel pagu-metric"><span>Perangkat daerah</span><strong>{{ summary.opds.length }} <small>OPD</small></strong><small>Sumber master OPD</small></section>
    <section class="panel pagu-metric"><span>Kategori belanja</span><strong>{{ summary.categories.length }} <small>kolom</small></strong><small>Kolom matriks dinamis</small></section>
    <section class="panel pagu-metric"><span>Total rincian anggaran</span><strong>{{ summary.total_all_records }}</strong><small>Item data TA {{ app.year }}</small></section>
  </div>

  <div class="pagu-toolbar panel">
    <div class="pagu-kind-filters"><span class="filter-caption"><Icon name="filter" :size="15" />Jenis:</span>
      <button :class="{ selected: filters.jenis === 'ALL' }" @click="filters.jenis = 'ALL'">Semua ({{ summary.all_jenis.length }})</button>
      <button v-for="jenis in summary.all_jenis" :key="jenis" :class="{ selected: filters.jenis === jenis }" @click="filters.jenis = jenis">{{ jenis }}</button>
    </div>
    <label class="search-input pagu-search"><Icon name="search" :size="18" /><span class="sr-only">Cari perangkat daerah</span><input v-model="filters.q_opd" placeholder="Cari nama atau kode OPD…" /><button v-if="filters.q_opd" class="icon-button" aria-label="Hapus pencarian" @click="filters.q_opd = ''"><Icon name="close" :size="15" /></button></label>
  </div>

  <div v-if="error" class="error-state panel" role="alert"><p>{{ error }}</p><button class="btn" @click="load">Coba kembali</button></div>
  <div v-else-if="loading" class="loading-state panel" role="status">Memuat matriks pagu…</div>
  <section v-else class="panel pagu-matrix">
    <div v-if="!summary.opds.length || !summary.categories.length" class="empty-state"><h3>Data OPD atau kategori belum tersedia</h3><p>Isi tabel master OPD dan kategori belanja terlebih dahulu untuk menampilkan matriks.</p></div>
    <div v-else class="table-wrap pagu-matrix-wrap"><table class="spreadsheet-table">
      <thead><tr class="spreadsheet-groups"><th rowspan="2" class="sticky-no">No</th><th rowspan="2" class="sticky-opd">Perangkat Daerah</th><th v-for="(group, index) in categoryGroups" :key="`${group.name}-${index}`" :colspan="group.categories.length" class="group-header">{{ group.name }}</th><th rowspan="2" class="number-cell total-header">Total Pagu OPD</th></tr>
        <tr class="spreadsheet-categories"><th v-for="c in summary.categories" :key="c.id" class="number-cell category-header">{{ c.kategori }}</th></tr></thead>
      <tbody>
        <template v-for="(opd, index) in summary.opds" :key="opd.id">
          <tr class="opd-main-row"><td class="sticky-no">{{ index + 1 }}</td><th scope="row" class="sticky-opd"><div class="opd-name-cell"><RouterLink :to="`/pagu-opd/${opd.id}`" :title="`Lihat rincian ${opd.nama}`">{{ opd.nama }}<Icon name="next" :size="14" /></RouterLink><button class="opd-add-button" :aria-label="`Tambah rincian untuk ${opd.nama}`" @click="openCreate(opd.id)"><Icon name="plus" :size="15" /></button></div></th>
            <td v-for="c in summary.categories" :key="c.id" class="number-cell spreadsheet-value"><RouterLink v-if="opd.values[c.id]" :to="`/pagu-opd/${opd.id}?kategori_id=${c.id}`" :title="`Lihat rincian ${c.kategori}`">{{ cellMoney(opd.values[c.id]) }}</RouterLink><button v-else class="empty-cell-button" :aria-label="`Tambah ${c.kategori} untuk ${opd.nama}`" :title="`Tambah alokasi ${c.kategori}`" @click="openCreate(opd.id, c.id)">–</button></td>
            <td class="number-cell subtotal-cell"><RouterLink :to="`/pagu-opd/${opd.id}`">{{ money(opd.subtotal) }}</RouterLink></td></tr>
        </template>
      </tbody>
      <tfoot><tr class="category-total"><td class="sticky-no">Σ</td><th scope="row" class="sticky-opd">Total per kategori</th><td v-for="c in summary.categories" :key="c.id" class="number-cell">{{ cellMoney(c.subtotal) }}</td><td class="number-cell grand-total-cell">{{ money(summary.grand_total) }}</td></tr></tfoot>
    </table></div>
  </section>

  <div v-if="modal" class="modal-backdrop" @click.self="modal = false">
    <section class="modal-card" role="dialog" aria-modal="true" aria-labelledby="rincian-title">
      <div class="modal-heading"><div><span class="eyebrow">TA {{ app.year }}</span><h2 id="rincian-title">{{ editingId ? 'Edit rincian anggaran' : 'Tambah rincian anggaran' }}</h2></div><button class="icon-button" aria-label="Tutup" @click="modal = false"><Icon name="close" /></button></div>
      <form class="pagu-form" @submit.prevent="save">
        <label>Perangkat daerah<select v-model="form.opd_id" required><option value="" disabled>Pilih OPD</option><option v-for="o in summary.all_opds" :key="o.id" :value="o.id">{{ o.nama }}</option></select></label>
        <label>Kategori belanja<select v-model="form.kategori_belanja_id" required><option value="" disabled>Pilih kategori</option><option v-for="c in summary.all_categories" :key="c.id" :value="c.id">[{{ c.kelompok }}] {{ c.kategori }}</option></select></label>
        <label class="full-field">Uraian program/kegiatan<input v-model.trim="form.uraian" required maxlength="500" placeholder="Contoh: Penyediaan gaji dan tunjangan ASN" /></label>
        <label class="full-field">Uraian belanja/keterangan<textarea v-model.trim="form.uraian_belanja" rows="2" maxlength="1000" placeholder="Keterangan alokasi atau rincian kegiatan" /></label>
        <label class="full-field">Pagu anggaran (rupiah)<input v-model.number="form.nilai" required type="number" min="0" step="1000" /></label>
        <label class="full-field">Tags/label<input v-model.trim="form.tags" maxlength="1000" placeholder="#PrioritasDaerah #MandatorySpending" /></label>
        <div class="modal-actions"><button type="button" class="btn" @click="modal = false">Batal</button><button class="btn primary" :disabled="saving"><Icon name="save" :size="16" />{{ saving ? 'Menyimpan…' : 'Simpan rincian' }}</button></div>
      </form>
    </section>
  </div>
</template>
