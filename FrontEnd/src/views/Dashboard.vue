<script setup>
import { ref, onMounted, computed } from "vue";
import { useApp } from "../stores/app";
import Icon from "../components/Icon.vue";
const app = useApp(),
  data = ref(null),
  error = ref(""),
  loading = ref(true);
const number = (n) => new Intl.NumberFormat("id-ID").format(n || 0);
const progress = computed(() =>
  data.value?.total
    ? Math.round((data.value.reviewed / data.value.total) * 1000) / 10
    : 0,
);
const colors = ["#177e81", "#3b789e", "#7b8fa6", "#b98d51"];
const categories = computed(() =>
  Object.entries(data.value?.categories || {}).map(([name, count], i) => ({
    name,
    count,
    color: colors[i],
  })),
);
const donut = computed(() => {
  let start = 0;
  return `conic-gradient(${
    categories.value
      .map((c) => {
        const end = start + (c.count / data.value.total) * 100;
        const part = `${c.color} ${start}% ${end}%`;
        start = end;
        return part;
      })
      .join(",") || "#e8edf1 0% 100%"
  })`;
});
async function load() {
  loading.value = true;
  error.value = "";
  try {
    data.value = await app.api("/dashboard?year=" + app.year);
  } catch (e) {
    error.value = e.message;
  } finally {
    loading.value = false;
  }
}
onMounted(load);
</script>
<template>
  <div class="page-heading">
    <div>
      <span class="eyebrow">IKHTISAR PERENCANAAN</span>
      <h1>Dashboard</h1>
      <p>Aspirasi masyarakat, dalam satu pandangan.</p>
    </div>
    <RouterLink to="/musrenbang" class="btn primary"
      >Kelola usulan<Icon name="arrow" :size="17"
    /></RouterLink>
  </div>
  <div v-if="error" class="error-state">
    <Icon name="alert" />
    <p>{{ error }}</p>
    <button class="btn" @click="load">Coba kembali</button>
  </div>
  <div v-else-if="loading" class="loading-state" role="status">
    Memuat ringkasan perencanaan…
  </div>
  <template v-else-if="data">
    <section class="overview-banner">
      <div class="banner-copy">
        <span class="banner-kicker"
          ><span class="live-dot"></span>MUSRENBANG {{ app.year }}</span
        >
        <h2>Dari aspirasi menuju aksi.</h2>
        <p>
          Pantau usulan dan pastikan setiap kebutuhan masyarakat<br
            class="desktop-break"
          />
          mendapat peninjauan yang terukur.
        </p>
        <RouterLink to="/musrenbang"
          >Tinjau usulan masyarakat<Icon name="arrow" :size="17"
        /></RouterLink>
      </div>
      <div class="banner-art" aria-hidden="true">
        <div class="art-orbit"></div>
        <div class="art-bars"><i></i><i></i><i></i><i></i><i></i></div>
        <span class="art-label">PRIORITAS · DAMPAK · TRANSPARANSI</span>
      </div>
      <div class="banner-year">
        RKPD<strong>{{ app.year }}</strong
        ><span>Kota Tegal</span>
      </div>
    </section>
    <div class="metrics">
      <article class="metric">
        <div class="metric-top">
          <span>Total usulan</span
          ><span class="metric-icon blue"><Icon name="file" /></span>
        </div>
        <strong>{{ number(data.total) }}</strong>
        <p>
          <span class="subtle-tag"
            >{{ Object.keys(data.districts).length }} kecamatan</span
          >{{ data.villages }} kelurahan
        </p>
      </article>
      <article class="metric">
        <div class="metric-top">
          <span>Usulan fisik</span
          ><span class="metric-icon teal"><Icon name="physical" /></span>
        </div>
        <strong>{{ number(data.categories.Fisik) }}</strong>
        <p>Infrastruktur & sarana masyarakat</p>
      </article>
      <article class="metric">
        <div class="metric-top">
          <span>Usulan nonfisik</span
          ><span class="metric-icon purple"><Icon name="training" /></span>
        </div>
        <strong>{{ number(data.categories["Non Fisik"]) }}</strong>
        <p>Pemberdayaan & layanan masyarakat</p>
      </article>
      <article class="metric">
        <div class="metric-top">
          <span>Sudah ditinjau</span
          ><span class="metric-icon gold"><Icon name="checks" /></span>
        </div>
        <strong
          >{{ number(data.reviewed)
          }}<small>/ {{ number(data.total) }}</small></strong
        >
        <p>
          <span class="progress-inline"
            ><i :style="{ width: progress + '%' }"></i></span
          >{{ progress }}% dari seluruh usulan
        </p>
      </article>
    </div>
    <div class="dashboard-grid">
      <section class="panel district-panel">
        <div class="panel-heading">
          <div>
            <h2>Sebaran usulan</h2>
            <p>Jumlah usulan menurut kecamatan</p>
          </div>
          <span class="subtle-tag"
            >{{ Object.keys(data.districts).length }} wilayah</span
          >
        </div>
        <div v-if="!data.total" class="empty-small">
          Belum ada usulan pada tahun anggaran ini.
        </div>
        <RouterLink
          v-for="([name, count], i) in Object.entries(data.districts).sort(
            (a, b) => b[1] - a[1],
          )"
          :key="name"
          :to="{ path: '/musrenbang', query: { district: name } }"
          class="district-row"
          ><span class="district-icon"
            ><Icon name="building" :size="18"
          /></span>
          <div class="district-bar">
            <div>
              <span>{{ name }}</span><strong
                >{{ number(count) }} <small>usulan</small></strong
              >
            </div>
            <div class="bar-track">
              <i
                :style="{
                  width:
                    (count / Math.max(...Object.values(data.districts))) * 100 +
                    '%',
                  background: colors[i],
                }"
              ></i>
            </div>
          </div>
          <Icon name="next" :size="16"
        /></RouterLink>
        <div class="panel-foot">
          <Icon name="pin" :size="15" /> Mencakup {{ data.villages }} kelurahan
          di Kota Tegal
        </div>
      </section>
      <section class="panel">
        <div class="panel-heading">
          <div>
            <h2>Komposisi usulan</h2>
            <p>Berdasarkan jenis usulan</p>
          </div>
          <Icon name="layers" :size="20" />
        </div>
        <div class="composition">
          <div
            class="donut"
            :style="{ background: donut }"
            role="img"
            :aria-label="
              categories.map((c) => c.name + ': ' + c.count).join(', ')
            "
          >
            <div>
              <strong>{{ number(data.total) }}</strong><span>Total usulan</span>
            </div>
          </div>
          <div class="legend">
            <RouterLink
              v-for="c in categories"
              :key="c.name"
              :to="{ path: '/musrenbang', query: { category: c.name } }"
              ><span class="legend-dot" :style="{ background: c.color }"></span
              ><span>{{ c.name }}</span
              ><strong>{{ c.count }}</strong
              ><small
                >{{
                  ((c.count / data.total) * 100).toLocaleString("id-ID", {
                    maximumFractionDigits: 1,
                  })
                }}%</small
              ></RouterLink
            >
          </div>
        </div>
      </section>
    </div>
    <div class="dashboard-grid lower">
      <section class="panel">
        <div class="panel-heading">
          <div>
            <h2>Perlu perhatian</h2>
            <p>Langkah berikutnya dalam verifikasi</p>
          </div>
          <span class="metric-icon gold compact"
            ><Icon name="alert" :size="18"
          /></span>
        </div>
        <RouterLink
          :to="{ path: '/musrenbang', query: { missing_opd: 'true' } }"
          class="attention-item"
          ><span class="attention-number">{{ data.missing_opd }}</span>
          <div>
            <strong>OPD tujuan belum ditetapkan</strong>
            <p>Konfirmasi penanggung jawab teknis usulan.</p>
          </div>
          <Icon name="arrow" :size="18" /></RouterLink
        ><RouterLink
          :to="{ path: '/musrenbang', query: { status: 'Belum diverifikasi' } }"
          class="attention-item"
          ><span class="attention-number neutral">{{
            data.total - data.reviewed
          }}</span>
          <div>
            <strong>Menunggu verifikasi awal</strong>
            <p>Periksa kelengkapan dan kelayakan usulan.</p>
          </div>
          <Icon name="arrow" :size="18"
        /></RouterLink>
      </section>
      <section class="panel">
        <div class="panel-heading">
          <div>
            <h2>Aktivitas verifikasi</h2>
            <p>Perubahan terbaru pada usulan</p>
          </div>
          <Icon name="clock" />
        </div>
        <div v-if="!data.recent.length" class="activity-empty">
          <span class="empty-icon"><Icon name="folder" :size="26" /></span
          ><strong>Belum ada aktivitas verifikasi</strong>
          <p>Mulai tinjau usulan. Setiap perubahan akan tercatat di sini.</p>
          <RouterLink to="/musrenbang" class="text-link"
            >Mulai verifikasi<Icon name="arrow" :size="15"
          /></RouterLink>
        </div>
        <RouterLink
          v-for="a in data.recent"
          :key="a.id"
          :to="'/musrenbang/' + a.proposal_id"
          class="activity-row"
          ><Icon name="check" />
          <div>
            <strong>{{ a.action }}</strong>
            <p>{{ a.reason }}</p>
            <small>{{
              new Date(
                a.created_at +
                  "Z".repeat(
                    !a.created_at.endsWith("Z") && !a.created_at.includes("+"),
                  ),
              ).toLocaleString("id-ID", { timeZone: "Asia/Jakarta" })
            }}</small>
          </div></RouterLink
        >
      </section>
    </div>
    <div class="info-strip">
      <Icon name="shield" :size="18" /><span
        >PRIORA mendukung analisis dan rekomendasi. Keputusan resmi tetap pada
        pejabat yang berwenang.</span
      >
    </div>
  </template>
</template>
