<script setup>
import { onMounted, reactive, ref } from "vue";
import { useApp } from "../stores/app";
import Icon from "../components/Icon.vue";

const app = useApp();
const users = ref([]);
const loading = ref(true);
const error = ref("");
const saving = ref(false);
const formError = ref("");
const editingId = ref(null);

const roles = [
  { value: "admin", label: "Administrator (Full Akses)" },
  { value: "bidang", label: "User Bidang (Verifikasi Musrenbang & Rincian Anggaran)" },
  { value: "kelurahan", label: "User Kelurahan (Input & Validasi Usulan)" },
  { value: "kecamatan", label: "User Kecamatan (Input Usulan & Validasi Kelurahan)" },
];

const form = reactive({
  email: "",
  name: "",
  role: "bidang",
  district: "",
  village: "",
  is_active: true,
});

function resetForm() {
  editingId.value = null;
  form.email = "";
  form.name = "";
  form.role = "bidang";
  form.district = "";
  form.village = "";
  form.is_active = true;
  formError.value = "";
}

function startEdit(u) {
  editingId.value = u.id;
  form.email = u.email;
  form.name = u.name;
  form.role = u.role;
  form.district = u.district || "";
  form.village = u.village || "";
  form.is_active = u.is_active;
  formError.value = "";
}

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const res = await app.api("/users");
    users.value = res.items;
  } catch (e) {
    error.value = e.message;
  } finally {
    loading.value = false;
  }
}

async function submit() {
  saving.value = true;
  formError.value = "";
  try {
    if (editingId.value) {
      await app.api(`/users/${editingId.value}`, {
        method: "PATCH",
        body: JSON.stringify(form),
      });
      app.notify("Data pengguna berhasil diperbarui.");
    } else {
      await app.api("/users", {
        method: "POST",
        body: JSON.stringify(form),
      });
      app.notify("Pengguna baru berhasil ditambahkan.");
    }
    resetForm();
    await load();
  } catch (e) {
    formError.value = e.message;
  } finally {
    saving.value = false;
  }
}

async function removeUser(u) {
  if (!window.confirm(`Hapus akses pengguna ${u.email}?`)) return;
  try {
    await app.api(`/users/${u.id}`, { method: "DELETE" });
    app.notify("Pengguna berhasil dihapus.");
    if (editingId.value === u.id) resetForm();
    await load();
  } catch (e) {
    app.notify(e.message);
  }
}

onMounted(load);
</script>

<template>
  <section class="page-head">
    <div>
      <span class="eyebrow">PENGATURAN AKSES</span>
      <h1>Manajemen Pengguna Google</h1>
      <p class="muted">
        Hanya email Google yang terdaftar dan aktif di sini yang dapat masuk ke
        PRIORA.
      </p>
    </div>
  </section>

  <div v-if="!app.isAdmin" class="error-state" role="alert">
    <p>Halaman ini hanya dapat diakses oleh Administrator.</p>
  </div>

  <template v-else>
    <div class="card" style="margin-bottom: 1.25rem">
      <div class="section-heading" style="margin-top: 0">
        <span>{{ editingId ? "EDIT" : "BARU" }}</span>
        <div>
          <h2>{{ editingId ? "Perbarui Pengguna" : "Tambah Pengguna Terdaftar" }}</h2>
          <p>Tentukan email akun Google, peran, dan cakupan wilayah (opsional).</p>
        </div>
      </div>

      <form @submit.prevent="submit" class="grid-form" style="display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 0.9rem; margin-top: 1rem">
        <label>
          Email Google
          <input
            v-model="form.email"
            type="email"
            required
            placeholder="nama@gmail.com"
          />
        </label>
        <label>
          Nama Lengkap
          <input
            v-model="form.name"
            type="text"
            placeholder="Nama petugas"
          />
        </label>
        <label>
          Peran (Role)
          <select v-model="form.role">
            <option v-for="r in roles" :key="r.value" :value="r.value">
              {{ r.label }}
            </option>
          </select>
        </label>
        <label v-if="form.role === 'kecamatan' || form.role === 'kelurahan'">
          Kecamatan (opsional)
          <input
            v-model="form.district"
            type="text"
            placeholder="Mis. Tegal Selatan"
          />
        </label>
        <label v-if="form.role === 'kelurahan'">
          Kelurahan (opsional)
          <input
            v-model="form.village"
            type="text"
            placeholder="Mis. Debong Tengah"
          />
        </label>
        <label style="display: flex; align-items: center; gap: 0.5rem; padding-top: 1.4rem">
          <input v-model="form.is_active" type="checkbox" style="width: auto" />
          Akun Aktif
        </label>

        <div style="grid-column: 1 / -1; display: flex; gap: 0.75rem; align-items: center; flex-wrap: wrap">
          <button type="submit" class="btn primary" :disabled="saving">
            <Icon name="save" :size="16" />
            {{ saving ? "Menyimpan…" : editingId ? "Simpan Perubahan" : "Tambah Pengguna" }}
          </button>
          <button v-if="editingId" type="button" class="btn" @click="resetForm">
            Batal
          </button>
          <p v-if="formError" role="alert" class="error" style="margin: 0">
            {{ formError }}
          </p>
        </div>
      </form>
    </div>

    <div v-if="error" class="error-state" role="alert">
      <p>{{ error }}</p>
      <button class="btn" @click="load">Coba kembali</button>
    </div>
    <div v-else-if="loading" class="loading-state" role="status">
      Memuat daftar pengguna…
    </div>
    <div v-else class="card table-wrap">
      <table>
        <thead>
          <tr>
            <th>Email Google</th>
            <th>Nama</th>
            <th>Peran</th>
            <th>Wilayah</th>
            <th>Status</th>
            <th>Aksi</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="u in users" :key="u.id">
            <td><strong>{{ u.email }}</strong></td>
            <td>{{ u.name || "—" }}</td>
            <td><span class="badge">{{ u.role_label }}</span></td>
            <td>
              <span v-if="u.village || u.district">
                {{ [u.village, u.district].filter(Boolean).join(", ") }}
              </span>
              <span v-else class="muted">Semua wilayah</span>
            </td>
            <td>
              <span class="badge" :class="u.is_active ? 'ok' : 'warn'">
                {{ u.is_active ? "Aktif" : "Nonaktif" }}
              </span>
            </td>
            <td>
              <div style="display: flex; gap: 0.4rem">
                <button type="button" class="btn" @click="startEdit(u)">
                  Ubah
                </button>
                <button
                  v-if="u.email !== app.user"
                  type="button"
                  class="btn"
                  @click="removeUser(u)"
                >
                  Hapus
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </template>
</template>
