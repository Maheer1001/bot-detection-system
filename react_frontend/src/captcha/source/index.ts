import type { ChallengeSource } from './contract.ts'
import { localSource } from './local.ts'
import { serverSource } from './server.ts'

export const challengeSource: ChallengeSource = import.meta.env.VITE_CAPTCHA_MODE === 'server' ? serverSource : localSource

export type * from './contract.ts'
