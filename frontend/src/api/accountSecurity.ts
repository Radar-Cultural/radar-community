import { mutateJson } from './radar'
import { language } from '../i18n'

export const requestPasswordReset = (email: string) =>
  mutateJson<{ detail: string }>('/auth/password-reset/request/', 'POST', {
    email,
    language: language.value,
  })
export const confirmPasswordReset = (token: string, newPassword: string, confirmation: string) =>
  mutateJson<void>('/auth/password-reset/confirm/', 'POST', {
    token,
    new_password: newPassword,
    password_confirmation: confirmation,
  })
export const requestEmailVerification = () =>
  mutateJson<{ detail: string }>('/auth/email-verification/request/', 'POST', {
    language: language.value,
  })
export const confirmEmailVerification = (token: string) =>
  mutateJson<void>('/auth/email-verification/confirm/', 'POST', { token })
