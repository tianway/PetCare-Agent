import { createRouter, createWebHistory } from 'vue-router'
import UserLayout from '../layouts/UserLayout.vue'
import AdminLayout from '../layouts/AdminLayout.vue'
import ChatView from '../views/ChatView.vue'
import ProfileView from '../views/ProfileView.vue'
import DoctorsView from '../views/DoctorsView.vue'
import ServicesView from '../views/ServicesView.vue'
import SalePetsView from '../views/SalePetsView.vue'
import AppointmentsView from '../views/AppointmentsView.vue'
import AdminLoginView from '../views/admin/AdminLoginView.vue'
import AdminDashboardView from '../views/admin/AdminDashboardView.vue'
import AdminPetsView from '../views/admin/AdminPetsView.vue'
import AdminConsultationsView from '../views/admin/AdminConsultationsView.vue'
import AdminAppointmentsView from '../views/admin/AdminAppointmentsView.vue'
import AdminDoctorsView from '../views/admin/AdminDoctorsView.vue'
import AdminServicesView from '../views/admin/AdminServicesView.vue'
import AdminSalePetsView from '../views/admin/AdminSalePetsView.vue'
import AdminPetCreateView from '../views/admin/AdminPetCreateView.vue'

const routes = [
  {
    path: '/',
    component: UserLayout,
    children: [
      { path: '', component: ChatView },
      { path: 'profile', component: ProfileView },
      { path: 'doctors', component: DoctorsView },
      { path: 'services', component: ServicesView },
      { path: 'sale-pets', component: SalePetsView },
      { path: 'appointments', component: AppointmentsView },
    ],
  },
  {
    path: '/admin',
    component: AdminLayout,
    children: [
      { path: '', redirect: '/admin/dashboard' },
      { path: 'login', component: AdminLoginView, meta: { public: true } },
      { path: 'dashboard', component: AdminDashboardView, meta: { roles: ['admin', 'doctor', 'reception'] } },
      { path: 'pets', component: AdminPetsView, meta: { roles: ['admin', 'doctor', 'reception'] } },
      { path: 'pets/new', component: AdminPetCreateView, meta: { roles: ['admin', 'doctor', 'reception'] } },
      { path: 'consultations', component: AdminConsultationsView, meta: { roles: ['admin', 'doctor', 'reception'] } },
      { path: 'appointments', component: AdminAppointmentsView, meta: { roles: ['admin', 'doctor', 'reception'] } },
      { path: 'doctors', component: AdminDoctorsView, meta: { roles: ['admin'] } },
      { path: 'services', component: AdminServicesView, meta: { roles: ['admin'] } },
      { path: 'sale-pets', component: AdminSalePetsView, meta: { roles: ['admin'] } },
    ],
  },
]

import { useAuthStore } from '../stores/auth'

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach((to) => {
  if (to.meta.public) return true
  if (!to.path.startsWith('/admin')) return true

  const auth = useAuthStore()
  if (!auth.isAuthenticated) {
    return { path: '/admin/login', query: { redirect: to.fullPath } }
  }
  if (to.meta.roles && !to.meta.roles.includes(auth.role)) {
    return { path: '/admin/dashboard' }
  }
  return true
})

export default router
