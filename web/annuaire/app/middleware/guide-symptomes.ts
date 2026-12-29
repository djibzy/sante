/** Guide éteint : ses pages répondent comme si elles n'existaient pas. */
export default defineNuxtRouteMiddleware(() => {
  if (!useGuideSymptomes().ouvert) {
    return abortNavigation(createError({ statusCode: 404, statusMessage: 'Page introuvable' }))
  }
})
