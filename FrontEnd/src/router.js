import { createRouter, createWebHistory } from "vue-router";
export default createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: "/pengaturan/kriteria",
      component: () => import("./views/Criteria.vue"),
      meta: { title: "Pengaturan / Kriteria" },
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
