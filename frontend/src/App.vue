<script setup>
import { computed, onMounted, reactive, ref } from 'vue'

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

const activeTab = ref('consult')
const pendingAction = ref('')
const message = ref('')
const triageResult = ref(null)
const saved = reactive({
  owner: null,
  pet: null,
  consultation: null,
  appointment: null,
})

const form = reactive({
  ownerName: '张女士',
  phone: '13800000000',
  petName: '雪球',
  species: '猫',
  breed: '英短',
  age: '2岁',
  gender: '雌性',
  weightKg: 4.2,
  symptom: '猫咪腹泻 3 天，食欲下降，精神不好，没有便血。',
  duration: '3天',
  mentalStatus: '精神较差',
  appetite: '食欲下降',
  excretion: '腹泻，无便血',
  vomiting: '无呕吐',
  medicalHistory: '暂无已知病史',
  appointmentTime: nextAppointmentTime(),
})

const admin = reactive({
  pets: [],
  consultations: [],
  appointments: [],
})

const loading = computed(() => Boolean(pendingAction.value))

const latestStatus = computed(() => {
  if (saved.appointment) return `预约已创建，预约编号：${saved.appointment.id}`
  if (saved.consultation) return `问诊记录已保存，记录编号：${saved.consultation.id}`
  if (triageResult.value) return `预问诊完成，风险等级：${riskLevelLabel(triageResult.value.risk_level)}`
  return '等待开始预问诊'
})

function summaryLines(summary) {
  return String(summary || '')
    .split(/[；;]/)
    .map((item) => item.trim())
    .filter(Boolean)
}

function appointmentStatusLabel(status) {
  const labels = {
    pending: '待确认',
    confirmed: '已确认',
    completed: '已完成',
    cancelled: '已取消',
  }
  return labels[status] || status || '-'
}

function riskLevelLabel(riskLevel) {
  const labels = {
    high: '高风险',
    medium: '中风险',
    low: '低风险',
    高风险: '高风险',
    中风险: '中风险',
    低风险: '低风险',
  }
  return labels[riskLevel] || riskLevel || '-'
}

function triageSourceLabel(source) {
  const labels = {
    rule_based: '规则分诊',
    dify: 'Dify workflow',
    dify_fallback: 'Dify 回退到规则分诊',
  }
  return labels[source] || source || '-'
}

function formatApiError(payload, fallback) {
  const detail = payload?.detail
  if (Array.isArray(detail)) {
    return detail.map((item) => item.msg || item.message || String(item)).join('；')
  }
  if (detail) return String(detail)
  return fallback
}

function nextAppointmentTime() {
  const date = new Date()
  date.setDate(date.getDate() + 1)
  date.setHours(10, 0, 0, 0)
  return date.toISOString().slice(0, 16)
}

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!response.ok) {
    const text = await response.text()
    let payload = null
    try {
      payload = text ? JSON.parse(text) : null
    } catch {
      payload = null
    }
    throw new Error(formatApiError(payload, text || `HTTP ${response.status}`))
  }
  return response.json()
}

async function submitTriage() {
  triageResult.value = await request('/api/agent/triage', {
    method: 'POST',
    body: JSON.stringify({
      text: form.symptom,
      pet_name: form.petName,
      species: form.species,
      breed: form.breed,
      age: form.age,
      gender: form.gender,
      weight_kg: Number(form.weightKg) || null,
      duration: form.duration,
      mental_status: form.mentalStatus,
      appetite: form.appetite,
      excretion: form.excretion,
      vomiting: form.vomiting,
      medical_history: form.medicalHistory,
    }),
  })
}

async function runTriage() {
  pendingAction.value = 'triage'
  message.value = ''
  try {
    await submitTriage()
  } catch (error) {
    message.value = `预问诊失败：${error.message}`
  } finally {
    pendingAction.value = ''
  }
}

async function saveCase() {
  pendingAction.value = 'save'
  message.value = ''
  try {
    await saveCaseData()
    message.value = '建档和问诊记录已保存。'
    await refreshAdmin()
  } catch (error) {
    message.value = `保存失败：${error.message}`
  } finally {
    pendingAction.value = ''
  }
}

async function createAppointment() {
  pendingAction.value = 'appointment'
  message.value = ''
  try {
    if (!saved.consultation) {
      await saveCaseData()
    }
    saved.appointment = await request('/api/appointments', {
      method: 'POST',
      body: JSON.stringify({
        owner_id: saved.owner.id,
        pet_id: saved.pet.id,
        consultation_id: saved.consultation.id,
        appointment_time: new Date(form.appointmentTime).toISOString(),
        remark: `${form.petName} 预问诊后预约内科检查`,
      }),
    })
    message.value = '预约已创建，前台后台可查看。'
    await refreshAdmin()
    activeTab.value = 'admin'
  } catch (error) {
    message.value = `预约失败：${error.message}`
  } finally {
    pendingAction.value = ''
  }
}

async function saveCaseData() {
  if (!triageResult.value) {
    await submitTriage()
  }
  saved.owner = await request('/api/owners', {
    method: 'POST',
    body: JSON.stringify({
      name: form.ownerName,
      phone: form.phone,
    }),
  })
  saved.pet = await request('/api/pets', {
    method: 'POST',
    body: JSON.stringify({
      owner_id: saved.owner.id,
      name: form.petName,
      species: form.species,
      breed: form.breed,
      age: form.age,
      gender: form.gender,
      weight_kg: Number(form.weightKg) || null,
    }),
  })
  saved.consultation = await request('/api/consultations', {
    method: 'POST',
    body: JSON.stringify({
      pet_id: saved.pet.id,
      main_symptom: form.symptom,
      duration: form.duration,
      mental_status: form.mentalStatus,
      appetite: form.appetite,
      excretion: form.excretion,
      vomiting: form.vomiting,
      medical_history: form.medicalHistory,
      risk_level: triageResult.value?.risk_level,
      summary: triageResult.value?.summary,
      suggestion: triageResult.value?.suggestion,
      source: triageResult.value?.source,
    }),
  })
}

async function refreshAdmin(showLoading = false) {
  if (showLoading) {
    pendingAction.value = 'refresh'
    message.value = ''
  }
  try {
    const [pets, consultations, appointments] = await Promise.all([
      request('/api/pets'),
      request('/api/consultations'),
      request('/api/appointments'),
    ])
    admin.pets = pets
    admin.consultations = consultations
    admin.appointments = appointments
  } catch (error) {
    message.value = `刷新失败：${error.message}`
  } finally {
    if (showLoading) {
      pendingAction.value = ''
    }
  }
}

onMounted(() => {
  refreshAdmin()
})
</script>

<template>
  <main class="shell">
    <header class="topbar">
      <div>
        <p class="eyebrow">PetCare-Agent MVP</p>
        <h1>宠物医院智能分诊建档系统</h1>
      </div>
      <div class="status">{{ latestStatus }}</div>
    </header>

    <nav class="tabs" aria-label="页面切换">
      <button :class="{ active: activeTab === 'consult' }" @click="activeTab = 'consult'">
        用户问诊
      </button>
      <button :class="{ active: activeTab === 'admin' }" @click="activeTab = 'admin'; refreshAdmin(true)">
        后台查看
      </button>
    </nav>

    <section v-if="message" class="notice">{{ message }}</section>

    <section v-if="activeTab === 'consult'" class="workspace">
      <form class="panel form-grid" @submit.prevent="runTriage">
        <label>
          主人姓名
          <input v-model="form.ownerName" required />
        </label>
        <label>
          手机号
          <input v-model="form.phone" required />
        </label>
        <label>
          宠物名称
          <input v-model="form.petName" required />
        </label>
        <label>
          种类
          <input v-model="form.species" required />
        </label>
        <label>
          品种
          <input v-model="form.breed" />
        </label>
        <label>
          年龄
          <input v-model="form.age" />
        </label>
        <label>
          性别
          <input v-model="form.gender" />
        </label>
        <label>
          体重 kg
          <input v-model="form.weightKg" type="number" min="0" step="0.1" />
        </label>
        <label class="wide">
          症状描述
          <textarea v-model="form.symptom" rows="4" required />
        </label>
        <label>
          持续时间
          <input v-model="form.duration" />
        </label>
        <label>
          精神状态
          <input v-model="form.mentalStatus" />
        </label>
        <label>
          食欲情况
          <input v-model="form.appetite" />
        </label>
        <label>
          排便/排尿
          <input v-model="form.excretion" />
        </label>
        <label>
          呕吐情况
          <input v-model="form.vomiting" />
        </label>
        <label>
          既往病史
          <input v-model="form.medicalHistory" />
        </label>
        <label>
          预约时间
          <input v-model="form.appointmentTime" type="datetime-local" />
        </label>
        <div class="actions wide">
          <button type="submit" :disabled="loading">
            {{ pendingAction === 'triage' ? '预问诊中' : '预问诊' }}
          </button>
          <button type="button" :disabled="loading" @click="saveCase">
            {{ pendingAction === 'save' ? '保存中' : '建档入库' }}
          </button>
          <button type="button" :disabled="loading" @click="createAppointment">
            {{ pendingAction === 'appointment' ? '创建中' : '创建预约' }}
          </button>
        </div>
      </form>

      <aside class="panel result">
        <h2>Agent 预问诊结果</h2>
        <template v-if="triageResult">
          <dl>
            <dt>风险等级</dt>
            <dd><span class="badge">{{ riskLevelLabel(triageResult.risk_level) }}</span></dd>
            <dt>分诊来源</dt>
            <dd><span class="source-pill">{{ triageSourceLabel(triageResult.source) }}</span></dd>
            <dt>缺失字段</dt>
            <dd>{{ triageResult.missing_fields.length ? triageResult.missing_fields.join('、') : '无' }}</dd>
            <dt>摘要</dt>
            <dd>
              <ul class="summary-list">
                <li v-for="line in summaryLines(triageResult.summary)" :key="line">{{ line }}</li>
              </ul>
            </dd>
            <dt>建议</dt>
            <dd>{{ triageResult.suggestion }}</dd>
            <dt>安全提示</dt>
            <dd>{{ triageResult.safety_notice }}</dd>
          </dl>
        </template>
        <p v-else class="empty">点击“预问诊”后，这里会显示结构化摘要、风险等级和建议。</p>
      </aside>
    </section>

    <section v-else class="admin-view">
      <div class="toolbar">
        <h2>后台数据看板</h2>
        <button :disabled="loading" @click="refreshAdmin(true)">
          {{ pendingAction === 'refresh' ? '刷新中' : '刷新' }}
        </button>
      </div>

      <div class="tables">
        <section class="panel">
          <h3>宠物档案</h3>
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>名称</th>
                <th>种类</th>
                <th>品种</th>
                <th>年龄</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="!admin.pets.length">
                <td class="empty-row" colspan="5">暂无宠物档案</td>
              </tr>
              <tr v-for="pet in admin.pets" :key="pet.id">
                <td>{{ pet.id }}</td>
                <td>{{ pet.name }}</td>
                <td>{{ pet.species }}</td>
                <td>{{ pet.breed || '-' }}</td>
                <td>{{ pet.age || '-' }}</td>
              </tr>
            </tbody>
          </table>
        </section>

        <section class="panel">
          <h3>问诊记录</h3>
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>宠物ID</th>
                <th>风险</th>
                <th>来源</th>
                <th>摘要</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="!admin.consultations.length">
                <td class="empty-row" colspan="5">暂无问诊记录</td>
              </tr>
              <tr v-for="item in admin.consultations" :key="item.id">
                <td>{{ item.id }}</td>
                <td>{{ item.pet_id }}</td>
                <td>{{ riskLevelLabel(item.risk_level) }}</td>
                <td><span class="source-pill">{{ triageSourceLabel(item.source) }}</span></td>
                <td>
                  <ul class="summary-list compact">
                    <li v-for="line in summaryLines(item.summary)" :key="line">{{ line }}</li>
                  </ul>
                </td>
              </tr>
            </tbody>
          </table>
        </section>

        <section class="panel">
          <h3>预约列表</h3>
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>宠物ID</th>
                <th>状态</th>
                <th>时间</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="!admin.appointments.length">
                <td class="empty-row" colspan="4">暂无预约</td>
              </tr>
              <tr v-for="item in admin.appointments" :key="item.id">
                <td>{{ item.id }}</td>
                <td>{{ item.pet_id }}</td>
                <td>{{ appointmentStatusLabel(item.status) }}</td>
                <td>{{ new Date(item.appointment_time).toLocaleString() }}</td>
              </tr>
            </tbody>
          </table>
        </section>
      </div>
    </section>
  </main>
</template>
