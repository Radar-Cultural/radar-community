import { onMounted, onUnmounted, ref } from 'vue'
import {
  githubIssues,
  githubRepo,
  githubReleases,
  githubChecks,
  GithubReadError,
  type GithubIssue,
  type GithubRepo,
  type GithubRelease,
  type GithubRun,
} from '../api/github'
export function useGithub() {
  const issues = ref<GithubIssue[]>([]),
    repo = ref<GithubRepo | null>(null),
    releases = ref<GithubRelease[]>([]),
    check = ref<GithubRun | null>(null)
  const issuesState = ref<'loading' | 'ready' | 'error'>('loading'),
    repoState = ref<'loading' | 'ready' | 'error'>('loading'),
    releaseState = ref<'loading' | 'ready' | 'error'>('loading'),
    checkState = ref<'loading' | 'ready' | 'error'>('loading')
  const message = ref(''),
    page = ref(1),
    hasNext = ref(false),
    state = ref<'open' | 'closed' | 'all'>('open'),
    auto = ref(true),
    issuesAt = ref<number | null>(null),
    repoAt = ref<number | null>(null),
    resetAt = ref<number | null>(null)
  const controllers = new Set<AbortController>()
  let alive = true
  let timer: ReturnType<typeof setInterval> | undefined
  let issueRequest: AbortController | null = null
  let issueAttempt = 0
  let repositoryAttempt = 0
  async function request<T>(loader: (signal: AbortSignal) => Promise<T>) {
    const controller = new AbortController()
    controllers.add(controller)
    const timeout = setTimeout(() => controller.abort(), 12000)
    try {
      return await loader(controller.signal)
    } finally {
      clearTimeout(timeout)
      controllers.delete(controller)
    }
  }
  function errorText(cause: unknown) {
    if (cause instanceof GithubReadError) {
      resetAt.value = cause.resetAt
      return cause.message
    }
    return 'No se pudo consultar GitHub. Revisa la conexión e inténtalo de nuevo.'
  }
  async function loadIssues(next = page.value) {
    if (resetAt.value && Date.now() < resetAt.value) return
    issueAttempt = Date.now()
    issueRequest?.abort()
    const controller = new AbortController()
    issueRequest = controller
    controllers.add(controller)
    const timeout = setTimeout(() => controller.abort(), 12000)
    issuesState.value = 'loading'
    try {
      const result = await githubIssues(state.value, next, controller.signal)
      if (!alive || controller.signal.aborted) return
      issues.value = result.data
      hasNext.value = result.hasNext
      page.value = next
      issuesAt.value = Date.now()
      issuesState.value = 'ready'
      message.value = ''
    } catch (cause) {
      if (alive && issueRequest === controller) {
        issuesState.value = 'error'
        message.value = errorText(cause)
      }
    } finally {
      clearTimeout(timeout)
      controllers.delete(controller)
    }
  }
  async function loadRepository() {
    if (resetAt.value && Date.now() < resetAt.value) return
    repositoryAttempt = Date.now()
    repoState.value = 'loading'
    releaseState.value = 'loading'
    checkState.value = 'loading'
    const results = await Promise.allSettled([
      request(githubRepo),
      request(githubReleases),
      request(githubChecks),
    ])
    if (!alive) return
    if (results[0].status === 'fulfilled') {
      repo.value = results[0].value
      repoState.value = 'ready'
      repoAt.value = Date.now()
    } else {
      repoState.value = 'error'
      message.value = errorText(results[0].reason)
    }
    if (results[1].status === 'fulfilled') {
      releases.value = results[1].value
      releaseState.value = 'ready'
    } else {
      releaseState.value = 'error'
      message.value = errorText(results[1].reason)
    }
    if (results[2].status === 'fulfilled') {
      check.value = results[2].value
      checkState.value = 'ready'
    } else checkState.value = 'error'
  }
  function refresh() {
    void loadIssues()
    void loadRepository()
  }
  function tick() {
    if (!auto.value || document.hidden || !navigator.onLine) return
    if (document.activeElement?.closest('.github-issues')) return
    if (issuesState.value !== 'loading' && Date.now() - issueAttempt >= 120000) void loadIssues()
    if (repoState.value !== 'loading' && Date.now() - repositoryAttempt >= 600000)
      void loadRepository()
  }
  onMounted(() => {
    refresh()
    timer = setInterval(tick, 60000)
    document.addEventListener('visibilitychange', tick)
  })
  onUnmounted(() => {
    alive = false
    controllers.forEach((controller) => controller.abort())
    clearInterval(timer)
    document.removeEventListener('visibilitychange', tick)
  })
  return {
    issues,
    repo,
    releases,
    check,
    issuesState,
    repoState,
    releaseState,
    checkState,
    message,
    page,
    hasNext,
    state,
    auto,
    issuesAt,
    repoAt,
    resetAt,
    loadIssues,
    loadRepository,
    refresh,
  }
}
