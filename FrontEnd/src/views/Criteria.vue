<script setup>
import {
  computed,
  ref,
  onMounted,
  onBeforeUnmount,
  nextTick,
  watch,
} from "vue";
import { onBeforeRouteLeave } from "vue-router";
import { useApp } from "../stores/app";
import Icon from "../components/Icon.vue";
const app = useApp();
const items = ref([]),
  version = ref(1),
  history = ref([]),
  canEdit = ref(false);
const loading = ref(true),
  saving = ref(false),
  error = ref(""),
  reason = ref(""),
  baseline = ref("");
const errorBox = ref(null),
  savedKeys = ref(new Set());
const total = computed(
  () =>
    items.value.reduce(
      (sum, c) => sum + Math.round(Number(c.weight || 0) * 100),
      0,
    ) / 100,
);
const duplicate = computed(() => {
  const names = items.value.map((c) => c.name.trim().toLocaleLowerCase());
  return new Set(names).size !== names.length;
});
const valid = computed(
  () =>
    total.value === 100 &&
    items.value.length > 0 &&
    !duplicate.value &&
    items.value.every(
      (c) => c.name.trim() && Number(c.weight) > 0 && Number(c.weight) <= 100,
    ),
);
const dirty = computed(
  () =>
    baseline.value !== "" &&
    (JSON.stringify(items.value) !== baseline.value || reason.value !== ""),
);
watch(dirty, (value) => (app.settingsDirty = value));
async function load() {
  loading.value = true;
  error.value = "";
  try {
    const d = await app.api("/settings/criteria?year=" + app.year);
    items.value = d.config.items.map((c) => ({
      ...c,
      weight: Number(c.weight),
    }));
    version.value = d.config.version;
    history.value = d.history;
    canEdit.value = d.can_edit;
    savedKeys.value = new Set(items.value.map((c) => c.key));
    reason.value = "";
    baseline.value = JSON.stringify(items.value);
  } catch (e) {
    error.value = e.message;
  } finally {
    loading.value = false;
  }
}
async function add() {
  const key = "criterion_" + crypto.randomUUID().replaceAll("-", "_");
  items.value.push({ key, name: "", description: "", weight: 0 });
  await nextTick();
  document.getElementById("name-" + key)?.focus();
}
async function save() {
  saving.value = true;
  error.value = "";
  try {
    const d = await app.api("/settings/criteria?year=" + app.year, {
      method: "PATCH",
      body: JSON.stringify({
        version: version.value,
        items: items.value,
        reason: reason.value,
      }),
    });
    app.notify(
      `Kriteria disimpan. ${d.affected} penilaian usulan dan ${d.pagu_affected || 0} rincian pagu dihitung ulang; ${d.reset_recommendations} rekomendasi perlu dibahas kembali.`,
    );
    await load();
    await app.loadOptions();
  } catch (e) {
    error.value = e.message;
    await nextTick();
    errorBox.value?.focus();
  } finally {
    saving.value = false;
  }
}
function reload() {
  if (
    !dirty.value ||
    window.confirm("Buang perubahan yang belum disimpan dan muat ulang?")
  )
    load();
}
function beforeUnload(e) {
  if (dirty.value) {
    e.preventDefault();
    e.returnValue = "";
  }
}
onMounted(load);
window.addEventListener("beforeunload", beforeUnload);
onBeforeUnmount(() => {
  window.removeEventListener("beforeunload", beforeUnload);
  app.settingsDirty = false;
});
onBeforeRouteLeave(
  () =>
    !dirty.value ||
    window.confirm(
      "Ada perubahan kriteria belum disimpan. Tinggalkan halaman?",
    ),
);
const date = (s) =>
  new Date(/[Z+]/.test(s) ? s : s + "Z").toLocaleString("id-ID", {
    timeZone: "Asia/Jakarta",
  });
</script>
<template>
  <div class="page-heading">
    <div>
      <span class="eyebrow">PENGATURAN PENILAIAN</span>
      <h1>Kriteria prioritas</h1>
      <p>
        Atur dasar penilaian dan bobot usulan Musrenbang tahun {{ app.year }}.
      </p>
    </div>
    <span class="badge badge-teal"
      ><Icon name="shield" :size="14" />Khusus admin</span
    >
  </div>
  <div v-if="loading" class="loading-state" role="status">
    Memuat pengaturan kriteria…
  </div>
  <template v-else>
    <div
      v-if="error"
      ref="errorBox"
      role="alert"
      tabindex="-1"
      class="error criteria-error"
    >
      {{ error }}
      <button type="button" class="btn" @click="reload">Muat ulang</button>
    </div>
    <div v-if="!canEdit && !error" class="error-state">
      Hanya admin yang dapat mengubah kriteria penilaian.
    </div>
    <form v-if="canEdit" class="criteria-layout" @submit.prevent="save">
      <section class="panel criteria-editor">
        <div class="panel-heading">
          <div>
            <h2>Kriteria & bobot</h2>
            <p>
              {{ items.length }} kriteria · versi {{ version }} · nilai setiap
              kriteria 0–5
            </p>
          </div>
          <button
            type="button"
            class="btn"
            :disabled="saving || items.length >= 50"
            @click="add"
          >
            <Icon name="plus" :size="16" />Tambah kriteria
          </button>
        </div>
        <fieldset :disabled="saving" class="criteria-fields">
          <article
            v-for="(c, index) in items"
            :key="c.key"
            class="criterion-card"
          >
            <div class="criterion-number">
              {{ String(index + 1).padStart(2, "0") }}
            </div>
            <div class="criterion-inputs">
              <div class="criterion-top">
                <label :for="'name-' + c.key"
                  >Nama kriteria<input
                    :id="'name-' + c.key"
                    v-model="c.name"
                    required
                    maxlength="120"
                    placeholder="Contoh: Kesiapan pelaksanaan" /></label
                ><label :for="'weight-' + c.key"
                  >Bobot (%)<input
                    :id="'weight-' + c.key"
                    v-model.number="c.weight"
                    type="number"
                    required
                    min="0.01"
                    max="100"
                    step="0.01"
                /></label>
              </div>
              <label :for="'description-' + c.key"
                >Panduan penilaian <span class="muted">(opsional)</span
                ><textarea
                  :id="'description-' + c.key"
                  v-model="c.description"
                  rows="2"
                  maxlength="1000"
                  placeholder="Jelaskan indikator atau bukti untuk menilai kriteria ini."
                ></textarea></label
              ><button
                v-if="!savedKeys.has(c.key)"
                type="button"
                class="text-link"
                @click="items.splice(index, 1)"
              >
                <Icon name="close" :size="14" />Batalkan kriteria baru
              </button>
            </div>
          </article>
        </fieldset>
      </section>
      <aside class="criteria-summary">
        <section class="panel criteria-summary-panel">
          <span class="eyebrow">KOMPOSISI BOBOT</span>
          <div class="criteria-total" :class="{ invalid: total !== 100 }">
            <strong
              >{{ total.toLocaleString("id-ID", { maximumFractionDigits: 2 })
              }}<small>%</small></strong
            ><Icon :name="total === 100 ? 'checks' : 'alert'" :size="25" />
          </div>
          <p role="status" class="weight-status">
            {{
              total === 100
                ? "Total bobot sudah 100%."
                : `Total harus 100%. ${total < 100 ? "Tambahkan" : "Kurangi"} ${Math.abs(100 - total).toLocaleString("id-ID", { maximumFractionDigits: 2 })}%.`
            }}
          </p>
          <p v-if="duplicate" role="alert" class="error">
            Nama kriteria tidak boleh berulang.
          </p>
          <div class="criteria-bars">
            <div v-for="c in items" :key="c.key">
              <span>{{ c.name || "Kriteria baru" }}</span><strong
                >{{ c.weight || 0 }}%</strong
              >
              <div class="bar-track">
                <i
                  :style="{ width: Math.min(Number(c.weight) || 0, 100) + '%' }"
                ></i>
              </div>
            </div>
          </div>
          <label for="criteria-reason"
            >Alasan perubahan<textarea
              id="criteria-reason"
              v-model="reason"
              required
              minlength="5"
              maxlength="2000"
              rows="3"
              placeholder="Jelaskan dasar perubahan kriteria atau bobot."
              :disabled="saving"
            ></textarea></label
          ><button
            class="btn primary criteria-save"
            :disabled="saving || !dirty || !valid || reason.trim().length < 5"
          >
            <Icon name="save" :size="17" />{{
              saving ? "Menyimpan…" : "Simpan kriteria"
            }}</button
          ><button
            type="button"
            class="btn criteria-save"
            :disabled="saving"
            @click="reload"
          >
            <Icon name="reset" :size="16" />Muat ulang pengaturan
          </button>
        </section>
        <div class="review-hint">
          <Icon name="alert" :size="18" />
          <p>
            Perubahan berlaku untuk tahun {{ app.year }}. Skor dihitung ulang.
            Kriteria baru yang belum dinilai membuat skor belum lengkap dan
            rekomendasi kembali ke “Belum dibahas”.
          </p>
        </div>
      </aside>
    </form>
    <section v-if="canEdit" class="panel criteria-history">
      <div class="panel-heading">
        <div>
          <h2>Riwayat pengaturan</h2>
          <p>20 perubahan terakhir pada tahun {{ app.year }}</p>
        </div>
        <Icon name="clock" />
      </div>
      <div v-if="!history.length" class="empty-small">
        Belum ada perubahan kriteria.
      </div>
      <div v-else class="history">
        <article v-for="h in history" :key="h.id">
          <span class="timeline-dot"><Icon name="settings" :size="16" /></span>
          <div>
            <strong>Versi {{ h.version }}</strong
            ><small>{{ date(h.created_at) }} WIB · {{ h.actor }}</small>
            <p>{{ h.reason }}</p>
            <details>
              <summary>Lihat kriteria sebelum dan sesudah</summary>
              <div class="criteria-audit">
                <div>
                  <strong>Sebelum</strong>
                  <p v-for="c in h.before" :key="c.key">
                    {{ c.name }} · {{ c.weight }}%<br /><small
                      v-if="c.description"
                      >{{ c.description }}</small
                    >
                  </p>
                </div>
                <div>
                  <strong>Sesudah</strong>
                  <p v-for="c in h.after" :key="c.key">
                    {{ c.name }} · {{ c.weight }}%<br /><small
                      v-if="c.description"
                      >{{ c.description }}</small
                    >
                  </p>
                </div>
              </div>
            </details>
          </div>
        </article>
      </div>
    </section>
  </template>
</template>
