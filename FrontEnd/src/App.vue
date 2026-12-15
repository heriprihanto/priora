<script setup>
import { ref, watch } from "vue";
import { useRoute } from "vue-router";
import { useApp } from "./stores/app";
import Icon from "./components/Icon.vue";
const app = useApp(),
  route = useRoute();
const email = ref(""),
  password = ref(""),
  error = ref(""),
  busy = ref(false),
  menu = ref(false);
const nav = [
  { to: "/", title: "Dashboard", icon: "dashboard" },
  { to: "/pendapatan", title: "Pendapatan", icon: "pendapatan", soon: true },
  { to: "/pagu-opd", title: "Penyusunan Pagu", icon: "pagu" },
  { to: "/musrenbang", title: "Musrenbang", icon: "musrenbang" },
  { to: "/pokir", title: "Pokir", icon: "pokir", soon: true },
];
async function login() {
  busy.value = true;
  error.value = "";
  try {
    await app.login(email.value, password.value);
    password.value = "";
  } catch (e) {
    error.value = e.message;
  } finally {
    busy.value = false;
  }
}
watch(
  () => app.token,
  async (token) => {
    if (!token) return;
    try {
      const me = await app.api("/me");
      app.user = me.user;
      app.isAdmin = me.is_admin;
      app.year = me.year;
      await app.loadOptions();
    } catch (e) {
      app.notify(e.message);
    }
  },
  { immediate: true },
);
watch(
  () => app.year,
  () => {
    if (app.token) app.loadOptions().catch((e) => app.notify(e.message));
  },
);
watch(
  () => route.path,
  () => {
    menu.value = false;
    document.title = `${route.meta.title} · PRIORA`;
  },
);
</script>
<template>
  <div v-if="!app.token" class="login-page">
    <div class="login-story">
      <div class="brand">
        <span class="brand-mark">P<span></span></span>
        <div>PRIORA<small>KOTA TEGAL</small></div>
      </div>
      <div>
        <span class="eyebrow">PERENCANAAN YANG BERDAMPAK</span>
        <h1>Setiap aspirasi.<br />Prioritas yang berarti.</h1>
        <p>
          Menghubungkan kebutuhan masyarakat dengan perencanaan pembangunan yang
          terarah dan transparan.
        </p>
        <div class="login-line"></div>
        <small>Prioritas dan Optimalisasi Rencana Anggaran</small>
      </div>
      <span class="login-footer"
        >Badan Perencanaan Pembangunan Daerah · Kota Tegal</span
      >
    </div>
    <main class="login-form">
      <form @submit.prevent="login">
        <span class="eyebrow">RUANG KERJA PERENCANAAN</span>
        <h2>Selamat datang kembali</h2>
        <p class="muted">
          Masuk untuk mengelola dan meninjau usulan masyarakat.
        </p>
        <label
          >Email<input
            v-model="email"
            type="email"
            autocomplete="username"
            required
            placeholder="Email akun Anda" /></label
        ><label
          >Kata sandi<input
            v-model="password"
            type="password"
            autocomplete="current-password"
            required
            placeholder="Masukkan kata sandi"
        /></label>
        <p v-if="error" role="alert" class="error">{{ error }}</p>
        <button class="btn primary" :disabled="busy">
          {{ busy ? "Memproses…" : "Masuk ke PRIORA" }}<Icon name="arrow" />
        </button>
        <p class="login-note">
          <Icon name="shield" :size="16" /> Akses khusus petugas perencanaan
        </p>
      </form>
    </main>
  </div>
  <div v-else class="app-shell">
    <a class="skip-link" href="#main">Langsung ke konten</a>
    <button
      v-if="menu"
      class="mobile-scrim"
      aria-label="Tutup navigasi"
      @click="menu = false"
    ></button>
    <aside class="sidebar" :class="{ open: menu }">
      <RouterLink to="/" class="brand"
        ><span class="brand-mark">P<span></span></span>
        <div>PRIORA<small>PERENCANAAN KOTA TEGAL</small></div></RouterLink
      >
      <div class="workspace">
        <span class="workspace-icon"><Icon name="building" /></span>
        <div>Pemerintah Kota Tegal<small>Ruang kerja Bappeda</small></div>
      </div>
      <p class="nav-caption">MENU UTAMA</p>
      <nav aria-label="Navigasi utama">
        <RouterLink
          v-for="n in nav"
          :key="n.to"
          :to="n.to"
          :class="{
            active:
              n.to === '/' ? route.path === '/' : route.path.startsWith(n.to),
          }"
          ><Icon :name="n.icon" /><span>{{ n.title }}</span
          ><span
            v-if="n.soon"
            class="soon-dot"
            aria-hidden="true"
            title="Belum dikembangkan"
          ></span
          ><Icon v-else-if="route.path === n.to" name="next" :size="16"
        /></RouterLink>
      </nav>
      <template v-if="app.isAdmin">
        <p class="nav-caption settings-caption">PENGATURAN</p>
        <nav aria-label="Pengaturan">
          <RouterLink
            to="/pengaturan/kriteria"
            :class="{ active: route.path === '/pengaturan/kriteria' }"
            ><Icon name="settings" /><span>Kriteria</span></RouterLink
          >
        </nav>
      </template>
      <div class="sidebar-bottom">
        <div class="planning-year">
          <Icon name="calendar" />
          <div>
            Siklus perencanaan<strong>RKPD {{ app.year }}</strong>
          </div>
          <span class="live-dot"></span>
        </div>
        <div class="sidebar-user">
          <span class="avatar">BP</span>
          <div>
            Petugas Bappeda<small :title="app.user">{{ app.user }}</small>
          </div>
          <button class="icon-button" aria-label="Keluar" @click="app.logout()">
            <Icon name="logout" :size="18" />
          </button>
        </div>
      </div>
    </aside>
    <div class="main-shell">
      <header class="topbar">
        <div class="breadcrumb">
          <button
            class="icon-button mobile-toggle"
            aria-label="Buka navigasi"
            @click="menu = true"
          >
            <Icon name="menu" /></button
          ><span>Ruang kerja</span><Icon name="next" :size="14" /><strong>{{
            route.meta.title
          }}</strong>
        </div>
        <div class="topbar-right">
          <span class="city-label"
            ><span class="live-dot"></span>Kota Tegal</span
          ><label class="year-select"
            ><Icon name="calendar" :size="16" /><span class="sr-only"
              >Tahun anggaran</span
            ><select
              v-model.number="app.year"
              :disabled="Boolean(route.params.id) || app.settingsDirty"
            >
              <option v-for="y in app.options.years" :key="y" :value="y">
                TA {{ y }}
              </option>
            </select></label
          ><span class="avatar small">BP</span>
        </div>
      </header>
      <main id="main" class="page-content">
        <RouterView :key="route.path + app.year" />
      </main>
      <footer class="app-footer">
        <span>PRIORA · Prioritas dan Optimalisasi Rencana Anggaran</span
        ><span>Kota Tegal · {{ app.year }}</span>
      </footer>
    </div>
  </div>
  <div v-if="app.notice" class="toast" role="status">
    <Icon name="alert" :size="18" />{{ app.notice
    }}<button
      class="icon-button"
      aria-label="Tutup pemberitahuan"
      @click="app.notice = ''"
    >
      <Icon name="close" :size="16" />
    </button>
  </div>
</template>
