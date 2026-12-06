/**
 * config/env.js — Centralized environment loading & validation.
 *
 * Must be required before other app modules so process.env is populated and
 * weak/missing secrets fail fast at startup.
 */

'use strict';

require('dotenv').config();

const IS_PROD = process.env.NODE_ENV === 'production';

const JWT_SECRET = (process.env.JWT_SECRET || '').trim();
if (JWT_SECRET.length < 32) {
  console.error('[Env] FATAL: JWT_SECRET must be at least 32 characters. Run `npm run init-env` in backend-express/.');
  process.exit(1);
}

const JWT_EXPIRES_IN = (process.env.JWT_EXPIRES_IN || '7d').trim();
const INTERNAL_API_KEY = (process.env.INTERNAL_API_KEY || '').trim();
const CV_ENGINE_URL = (process.env.CV_ENGINE_URL || 'http://127.0.0.1:8001').trim().replace(/\/+$/, '');

function parseClampedInt(raw, fallback, min, max) {
  const n = parseInt(raw || '', 10);
  if (Number.isNaN(n)) return fallback;
  return Math.min(Math.max(n, min), max);
}

const ALERT_TIMEOUT_SECONDS = parseClampedInt(process.env.ALERT_TIMEOUT_SECONDS, 10, 3, 120);
const ALERT_COOLDOWN_SECONDS = parseClampedInt(process.env.ALERT_COOLDOWN_SECONDS, 60, 0, 3600);

module.exports = {
  IS_PROD,
  JWT_SECRET,
  JWT_EXPIRES_IN,
  INTERNAL_API_KEY,
  CV_ENGINE_URL,
  ALERT_TIMEOUT_SECONDS,
  ALERT_COOLDOWN_SECONDS,
};
