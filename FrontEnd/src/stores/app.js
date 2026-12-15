import { defineStore } from "pinia";
import { ref } from "vue";
export const useApp = defineStore("app", () => {
  const token = ref(sessionStorage.getItem("priora-token") || "");
  const isAdmin = ref(false),
    settingsDirty = ref(false);
  const user = ref(""),
    year = ref(2027),
    options = ref({ years: [2027], districts: [], villages: [], opds: [] });
  const notice = ref("");
  let noticeTimer;
  function notify(message) {
    notice.value = message;
    clearTimeout(noticeTimer);
    noticeTimer = setTimeout(() => (notice.value = ""), 6000);
  }
  function logout() {
    token.value = "";
    user.value = "";
    isAdmin.value = false;
    settingsDirty.value = false;
    options.value = {
      years: [year.value],
      districts: [],
      villages: [],
      opds: [],
    };
    sessionStorage.removeItem("priora-token");
  }
  async function api(path, init = {}) {
    const headers = {
      ...(token.value ? { Authorization: `Bearer ${token.value}` } : {}),
      ...(init.body && !(init.body instanceof FormData)
        ? { "Content-Type": "application/json" }
        : {}),
      ...init.headers,
    };
    let response;
    try {
      response = await fetch("/api" + path, { ...init, headers });
    } catch {
      throw new Error(
        "Server tidak dapat dijangkau. Periksa koneksi lalu coba kembali.",
      );
    }
    if (!response.ok) {
      if (response.status === 401 && !path.includes("/auth/login")) logout();
      const body = await response.json().catch(() => ({}));
      throw new Error(
        typeof body.detail === "string"
          ? body.detail
          : response.status === 422
            ? "Periksa nilai pada formulir; ada data yang belum sesuai."
            : response.status >= 500
              ? "Layanan backend tidak tersedia atau mengalami gangguan. Pastikan backend berjalan, lalu coba kembali."
              : "Permintaan gagal. Silakan coba kembali.",
      );
    }
    return init.raw ? response : response.json();
  }
  async function login(email, password) {
    const data = await api("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    token.value = data.token;
    user.value = data.user;
    sessionStorage.setItem("priora-token", data.token);
  }
  async function loadOptions() {
    options.value = await api("/options?year=" + year.value);
  }
  return {
    token,
    isAdmin,
    settingsDirty,
    user,
    year,
    options,
    notice,
    api,
    login,
    logout,
    loadOptions,
    notify,
  };
});
