import { createRouter, createWebHistory } from 'vue-router'
import TaskList from '../views/TaskList.vue'
import TaskDetail from '../views/TaskDetail.vue'
import Player from '../views/Player.vue'
import Settings from '../views/Settings.vue'

const routes = [
  { path: '/', component: TaskList },
  { path: '/tasks/:id', component: TaskDetail, props: true },
  { path: '/play/:id/:fileIndex', component: Player, props: true },
  { path: '/settings', component: Settings },
]

export default createRouter({
  history: createWebHistory(),
  routes,
})
