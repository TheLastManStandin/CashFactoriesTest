import { test as base, expect } from '@playwright/test'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

export { expect }
export const test = base.extend<{ restart: () => Promise<void> }>({
  restart: async ({ page }, use) => {
    const data = mkdtempSync(join(tmpdir(), 'profile-'))
    const url = 'http://127.0.0.1:18732'
    const start = () =>
      spawn('.venv/bin/uvicorn', ['app.main:app', '--port', '18732', '--no-access-log'], {
        cwd: '../backend',
        env: {
          ...process.env,
          DATA_DIR: data,
          NEWS_MODE: 'demo',
          RECOMMENDER: process.env.TEST_RECOMMENDER ?? 'lexical',
          MODEL_DIR: 'models',
          HF_HUB_OFFLINE: '1',
          NOW_UTC: '2026-05-01T07:30:00Z',
        },
      })
    let server = start()
    async function stop() {
      if (server.exitCode !== null) return
      const stopped = once(server, 'exit')
      server.kill()
      await stopped
    }
    async function open() {
      await expect
        .poll(async () =>
          fetch(url)
            .then((r) => r.status)
            .catch(() => 0),
        )
        .toBe(200)
      await page.goto(url)
    }
    try {
      await page.clock.setFixedTime(new Date('2026-05-01T07:30:00Z'))
      await open()
      await use(async () => {
        await stop()
        server = start()
        await open()
      })
    } finally {
      await stop()
      rmSync(data, { recursive: true, force: true })
    }
  },
})
