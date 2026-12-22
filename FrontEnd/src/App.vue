<script setup>
import { computed, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { useApp } from "./stores/app";
import Icon from "./components/Icon.vue";
const app = useApp(),
  route = useRoute();
const menu = ref(false);
const collapsed = ref(false);
const allNav = [
  { to: "/", title: "Dashboard", icon: "dashboard" },
  { to: "/pendapatan", title: "Pendapatan", icon: "pendapatan", soon: true, paguOnly: true },
  { to: "/pagu-opd", title: "Penyusunan Pagu", icon: "pagu", paguOnly: true },
  { to: "/musrenbang", title: "Musrenbang", icon: "musrenbang" },
  { to: "/pokir", title: "Pokir", icon: "pokir", soon: true, paguOnly: true },
];
const nav = computed(() =>
  allNav.filter((item) => !item.paguOnly || app.canManagePagu),
);
const initials = computed(() => {
  const src = (app.name || app.user || "PR").trim();
  const parts = src.split(/[\s@._-]+/).filter(Boolean);
  return ((parts[0]?.[0] || "P") + (parts[1]?.[0] || parts[0]?.[1] || "R")).toUpperCase();
});
watch(
  () => app.token,
  async (token) => {
    if (!token) return;
    try {
      const me = await app.api("/me");
      app.user = me.user;
      app.name = me.name || me.user;
      app.role = me.role;
      app.roleLabel = me.role_label || me.role;
      app.district = me.district || "";
      app.village = me.village || "";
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
    <header class="login-nav">
      <a class="brand" href="#login" aria-label="PRIORA Kota Tegal">
        <span class="brand-mark">P<span></span></span>
        <div>PRIORA<small>KOTA TEGAL</small></div>
      </a>
      <div class="login-nav-caption">BADAN PERENCANAAN PEMBANGUNAN DAERAH</div>
      <a class="login-nav-action" href="#login">Masuk</a>
    </header>
    <main id="login" class="login-form">
      <form @submit.prevent="app.loginWithGoogle()">
        <span class="eyebrow">RUANG KERJA PERENCANAAN</span>
        <h2>Selamat datang</h2>
        <p class="muted">
          Masuk ke PRIORA menggunakan akun Google yang telah terdaftar.
        </p>
        <p v-if="app.authError" role="alert" class="error">
          {{ app.authError }}
        </p>
        <button type="submit" class="btn primary google-btn">
          <svg
            width="18"
            height="18"
            viewBox="0 0 24 24"
            aria-hidden="true"
            style="flex-shrink: 0"
          >
            <path
              fill="#EA4335"
              d="M12 5c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 1.09 14.97 0 12 0 7.31 0 3.25 2.69 1.27 6.61l3.68 2.85C5.83 6.89 8.67 5 12 5z"
            />
            <path
              fill="#4285F4"
              d="M23.49 12.27c0-.79-.07-1.54-.19-2.27H12v4.51h6.47c-.29 1.48-1.14 2.73-2.4 3.58l3.73 2.9c2.18-2.01 3.69-4.97 3.69-8.72z"
            />
            <path
              fill="#FBBC05"
              d="M4.95 14.54c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09L1.27 7.51C.46 9.13 0 10.96 0 12.45s.46 3.32 1.27 4.94l3.68-2.85z"
            />
            <path
              fill="#34A853"
              d="M12 24c3.24 0 5.95-1.07 7.93-2.91l-3.73-2.9c-1.07.72-2.45 1.15-4.2 1.15-3.33 0-6.17-1.89-7.05-4.56l-3.68 2.85C3.25 21.31 7.31 24 12 24z"
            />
          </svg>
          Lanjutkan dengan Google<Icon name="arrow" />
        </button>
        <p class="login-note">
          <Icon name="shield" :size="16" /> Hanya email terdaftar di database yang
          Akses hanya tersedia untuk email yang terdaftar
        </p>
        <div class="login-card-foot">Prioritas dan Optimalisasi Rencana Anggaran</div>
      </form>
      <div class="login-landmark" aria-hidden="true"><span></span><span></span><span></span></div>
    </main>
  </div>
  <div v-else class="app-shell" :class="{ 'sidebar-collapsed': collapsed }">
    <a class="skip-link" href="#main">Langsung ke konten</a>
    <button
      v-if="menu"
      class="mobile-scrim"
      aria-label="Tutup navigasi"
      @click="menu = false"
    ></button>
    <aside id="app-sidebar" class="sidebar" :class="{ open: menu, collapsed }">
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
          :title="collapsed ? n.title : undefined"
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
            to="/pengaturan"
            :class="{ active: route.path.startsWith('/pengaturan') }"
            :title="collapsed ? 'Pengaturan' : undefined"
            ><Icon name="settings" /><span>Pengaturan</span></RouterLink
          >
        </nav>
      </template>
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
          ><button
            class="icon-button desktop-toggle"
            :aria-label="collapsed ? 'Buka sidebar' : 'Ciutkan sidebar'"
            :aria-expanded="!collapsed"
            aria-controls="app-sidebar"
            @click="collapsed = !collapsed"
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
          ><div class="topbar-account">
            <span class="avatar small">{{ initials }}</span>
            <span class="topbar-account-copy">
              <strong>{{ app.name || app.user }}</strong>
              <small>{{ app.roleLabel || "Pengguna" }}</small>
            </span>
            <button
              class="icon-button"
              aria-label="Keluar"
              title="Keluar"
              @click="app.logout()"
            >
              <Icon name="logout" :size="18" />
            </button>
          </div>
        </div>
      </header>
      <main
        id="main"
        class="page-content"
        :class="{ 'dashboard-content': route.path === '/' }"
      >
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
