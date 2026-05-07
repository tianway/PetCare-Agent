import { defineStore } from 'pinia'

export const useSessionStore = defineStore('session', {
  state: () => ({
    ownerId: null,
    petId: null,
  }),
  actions: {
    setOwner(id) { this.ownerId = id },
    setPet(id) { this.petId = id },
    clear() {
      this.ownerId = null
      this.petId = null
    },
  },
})