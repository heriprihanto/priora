<script setup>
import { computed } from "vue";
import { useRoute } from "vue-router";
import Criteria from "./Criteria.vue";
import Users from "./Users.vue";
import Icon from "../components/Icon.vue";

const route = useRoute();
const currentTab = computed(() => route.query.tab === "users" ? "users" : "criteria");
</script>

<template>
  <nav class="settings-tabs" aria-label="Bagian pengaturan">
    <RouterLink
      :to="{ path: '/pengaturan', query: { tab: 'criteria' } }"
      :class="{ active: currentTab === 'criteria' }"
      ><Icon name="settings" :size="16" />Kriteria</RouterLink
    >
    <RouterLink
      :to="{ path: '/pengaturan', query: { tab: 'users' } }"
      :class="{ active: currentTab === 'users' }"
      ><Icon name="users" :size="16" />Pengguna</RouterLink
    >
  </nav>
  <Criteria v-if="currentTab === 'criteria'" />
  <Users v-else />
</template>
