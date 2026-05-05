const RISK_LABEL_MAP = {
  high: '高风险', medium: '中风险', low: '低风险',
  '高风险': '高风险', '中风险': '中风险', '低风险': '低风险',
}
export const riskLabel = (v) => RISK_LABEL_MAP[v] || v || '-'

const SOURCE_LABEL_MAP = {
  dify: 'Dify',
  dify_chat: 'Dify 对话',
  rule_based: '规则回退',
  dify_fallback: 'Dify 兜底',
  rag: 'RAG',
  rag_only: 'RAG (无 LLM)',
  web_search: '联网搜索',
  safety_only: '安全提示',
}
const SOURCE_TYPE_MAP = {
  dify: 'success',
  dify_chat: 'success',
  rule_based: 'info',
  dify_fallback: 'info',
  rag: 'warning',
  rag_only: 'warning',
  web_search: 'info',
  safety_only: 'danger',
}
export const sourceLabel = (v) => SOURCE_LABEL_MAP[v] || v || '-'
export const sourceBadgeType = (v) => SOURCE_TYPE_MAP[v] || 'info'

const APPOINTMENT_STATUS_MAP = {
  pending: '待确认',
  confirmed: '已确认',
  completed: '已完成',
  cancelled: '已取消',
}
export const appointmentStatusLabel = (v) => APPOINTMENT_STATUS_MAP[v] || v || '-'

const APPOINTMENT_STATUS_TAG_TYPE = {
  pending: 'warning',
  confirmed: 'primary',
  completed: 'success',
  cancelled: 'info',
}
export const appointmentStatusTagType = (v) => APPOINTMENT_STATUS_TAG_TYPE[v] || 'info'

const SALE_PET_STATUS_MAP = {
  available: '在售',
  reserved: '已预订',
  sold: '已售',
  withdrawn: '已下架',
}
export const salePetStatusLabel = (v) => SALE_PET_STATUS_MAP[v] || v || '-'

const INTENT_LABEL_MAP = {
  triage: '预问诊',
  knowledge: '知识问答',
  profile: '档案查询',
  price: '价格咨询',
  sale_pet: '在售宠物',
  appointment: '预约辅助',
  chat: '闲聊',
}
export const intentLabel = (v) => INTENT_LABEL_MAP[v] || v || null
