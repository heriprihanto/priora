import { defineStore } from "pinia";
import { computed, ref } from "vue";

export const useApp = defineStore("app", () => {
  const token = ref(sessionStorage.getItem("priora-token") || "");
  const role = ref("");
  const roleLabel = ref("");
  const name = ref("");
  const district = ref("");
  const village = ref("");
  const authError = ref("");
  const settingsDirty = ref(false);
  const user = ref("");
  const year = ref(2027);
  const options = ref({ years: [2027], districts: [], villages: [], opds: [] });
  const notice = ref("");
  let noticeTimer;

  const isAdmin = computed(() => role.value === "admin");
  const canVerifyMusrenbang = computed(
    () => role.value === "admin" || role.value === "bidang",
  );
  const canManagePagu = computed(
    () => role.value === "admin" || role.value === "bidang",
  );
  const canInputProposal = computed(
    () =>
      role.value === "admin" ||
      role.value === "kelurahan" ||
      role.value === "kecamatan",
  );
  const canValidateProposal = computed(
    () =>
      role.value === "admin" ||
      role.value === "kelurahan" ||
      role.value === "kecamatan",
  );

  const basePath = (import.meta.env.BASE_URL || "/").replace(/\/+$/, "");
  const apiBase = `${basePath}/api`;

  function consumeAuthRedirect() {
    if (typeof window === "undefined") return;
    if (
      window.location.pathname.endsWith("/oauthcallback") &&
      (window.location.search.includes("code=") ||
        window.location.search.includes("error="))
    ) {
      window.location.replace(
        `${apiBase}/auth/google/callback` + window.location.search,
      );
      return;
    }
    if (window.location.hash.startsWith("#token=")) {
      const nextToken = decodeURIComponent(
        window.location.hash.slice("#token=".length),
      );
      if (nextToken) {
        token.value = nextToken;
        sessionStorage.setItem("priora-token", nextToken);
      }
      window.history.replaceState(
        null,
        "",
        window.location.pathname + window.location.search,
      );
    }
    const params = new URLSearchParams(window.location.search);
    const err = params.get("auth_error");
    if (err) {
      authError.value = err;
      params.delete("auth_error");
      const qs = params.toString();
      window.history.replaceState(
        null,
        "",
        window.location.pathname + (qs ? "?" + qs : ""),
      );
    }
  }

  consumeAuthRedirect();

  function notify(message) {
    notice.value = message;
    clearTimeout(noticeTimer);
    noticeTimer = setTimeout(() => (notice.value = ""), 6000);
  }

  function logout() {
    token.value = "";
    user.value = "";
    name.value = "";
    role.value = "";
    roleLabel.value = "";
    district.value = "";
    village.value = "";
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
      response = await fetch(apiBase + path, { ...init, headers });
    } catch {
      throw new Error(
        "Server tidak dapat dijangkau. Periksa koneksi lalu coba kembali.",
      );
    }
    if (!response.ok) {
      if (response.status === 401) logout();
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

  function loginWithGoogle() {
    authError.value = "";
    window.location.href = `${apiBase}/auth/google/login`;
  }

  async function loadOptions() {
    options.value = await api("/options?year=" + year.value);
  }

  return {
    token,
    role,
    roleLabel,
    name,
    district,
    village,
    authError,
    isAdmin,
    canVerifyMusrenbang,
    canManagePagu,
    canInputProposal,
    canValidateProposal,
    settingsDirty,
    user,
    year,
    options,
    notice,
    api,
    loginWithGoogle,
    logout,
    loadOptions,
    notify,
  };
});
