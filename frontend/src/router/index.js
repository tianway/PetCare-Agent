import { createRouter, createWebHistory } from 'vue-router'
import UserLayout from '../layouts/UserLayout.vue'
import AdminLayout from '../layouts/AdminLayout.vue'
import ChatView from '../views/ChatView.vue'
import ProfileView from '../views/ProfileView.vue'
import DoctorsView from '../views/DoctorsView.vue'
import ServicesView from '../views/ServicesView.vue'
import SalePetsView from '../views/SalePetsView.vue'
import AppointmentsView from '../views/AppointmentsView.vue'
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
      { path: 'dashboard', component: AdminDashboardView },
      { path: 'pets', component: AdminPetsView },
      { path: 'pets/new', component: AdminPetCreateView },
      { path: 'consultations', component: AdminConsultationsView },
      { path: 'appointments', component: AdminAppointmentsView },
      { path: 'doctors', component: AdminDoctorsView },
      { path: 'services', component: AdminServicesView },
      { path: 'sale-pets', component: AdminSalePetsView },
    ],
  },
]

export default createRouter({
  history: createWebHistory(),
  routes,
})
