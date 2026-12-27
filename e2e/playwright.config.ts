import { defineConfig } from '@playwright/test'
import { mkdtempSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

const baseURL = 'http://127.0.0.1:18731'
const data = (process.env.TEST_DATA_DIR ??= mkdtempSync(join(tmpdir(), 'calendar-')))
export default defineConfig({
  workers: 1,
  projects: [360, 1440].map((width) => ({
    name: String(width),
    use: { viewport: { width, height: 900 } },
  })),
  use: { baseURL, timezoneId: 'Europe/Moscow' },
  webServer: {
    cwd: '../backend',
    command: '.venv/bin/uvicorn app.main:app --port 18731',
    env: {
      DATA_DIR: data,
      NEWS_MODE: 'demo',
      RECOMMENDER: 'lexical',
      NOW_UTC: '2026-05-01T07:30:00Z',
    },
    url: baseURL,
  },
})
