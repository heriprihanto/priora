import { createRouter, createWebHistory } from "vue-router";
export default createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: "/pengaturan",
      component: () => import("./views/Settings.vue"),
      meta: { title: "Pengaturan" },
    },
    {
      path: "/pengaturan/pengguna",
      redirect: { path: "/pengaturan", query: { tab: "users" } },
    },
    {
      path: "/pengaturan/kriteria",
      redirect: { path: "/pengaturan", query: { tab: "criteria" } },
    },
    {
      path: "/",
      component: () => import("./views/Dashboard.vue"),
      meta: { title: "Dashboard" },
    },
    {
      path: "/musrenbang",
      component: () => import("./views/Proposals.vue"),
      meta: { title: "Musrenbang" },
    },
    {
      path: "/musrenbang/:id",
      component: () => import("./views/Detail.vue"),
      meta: { title: "Detail usulan" },
    },
    {
      path: "/pagu-opd",
      component: () => import("./views/PaguOPD.vue"),
      meta: { title: "Penyusunan Pagu" },
    },
    {
      path: "/pagu-opd/:id",
      component: () => import("./views/PaguOPDDetail.vue"),
      meta: { title: "Rincian Pagu OPD" },
    },
    ...["pendapatan", "pokir"].map((name, i) => ({
      path: "/" + name,
      component: () => import("./views/Placeholder.vue"),
      meta: { title: ["Pendapatan", "Pagu OPD", "Pokir"][i] },
    })),
    { path: "/:pathMatch(.*)*", redirect: "/" },
  ],
});
