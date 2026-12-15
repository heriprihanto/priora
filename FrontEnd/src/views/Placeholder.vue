<script setup>
import { useRoute } from "vue-router";
import Icon from "../components/Icon.vue";
const route = useRoute();
</script>
<template>
  <div class="page-heading">
    <div>
      <span class="eyebrow">PERENCANAAN ANGGARAN</span>
      <h1>{{ route.meta.title }}</h1>
      <p>Bagian dari ruang kerja perencanaan PRIORA.</p>
    </div>
  </div>
  <section class="panel placeholder">
    <span class="placeholder-icon"><Icon name="layers" :size="38" /></span
    ><span class="badge badge-gray">TAHAP PENGEMBANGAN BERIKUTNYA</span>
    <h2>Ruang untuk perencanaan yang lebih lengkap.</h2>
    <p>
      Modul {{ route.meta.title }} belum diaktifkan.<br />Saat ini, pengelolaan
      usulan masyarakat tersedia melalui Musrenbang.
    </p>
    <RouterLink to="/musrenbang" class="btn primary"
      >Buka Musrenbang<Icon name="arrow" :size="17"
    /></RouterLink>
  </section>
</template>
