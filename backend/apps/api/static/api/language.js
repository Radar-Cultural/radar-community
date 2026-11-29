(() => {
  const language = document.documentElement.lang.split('-')[0]
  for (const select of document.querySelectorAll('select[name=language]')) {
    select.value = language
    select.addEventListener('change', () => {
      if (!['es', 'en', 'fr', 'pt'].includes(select.value)) return
      document.cookie = `django_language=${select.value}; Path=/; Max-Age=31536000; SameSite=Lax${location.protocol==='https:'?'; Secure':''}`
      location.reload()
    })
  }
})()
