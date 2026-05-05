import { createRouter, createWebHistory } from 'vue-router'
import ChatView from '../views/ChatView.vue'
import ProfileView from '../views/ProfileView.vue'
import DoctorsView from '../views/DoctorsView.vue'
import ServicesView from '../views/ServicesView.vue'
import SalePetsView from '../views/SalePetsView.vue'
import AppointmentsView from '../views/AppointmentsView.vue'
import AdminView from '../views/AdminView.vue'

const routes = [
  { path: '/', component: ChatView },
  { path: '/profile', component: ProfileView },
  { path: '/doctors', component: DoctorsView },
  { path: '/services', component: ServicesView },
  { path: '/sale-pets', component: SalePetsView },
  { path: '/appointments', component: AppointmentsView },
  { path: '/admin', component: AdminView },
]

export default createRouter({
  history: createWebHistory(),
  routes,
})