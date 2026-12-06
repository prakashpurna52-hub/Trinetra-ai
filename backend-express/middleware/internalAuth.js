/**
 * middleware/internalAuth.js — Server-to-server authentication (X-Internal-Key).
 */

'use strict';

const crypto = require('crypto');
const { INTERNAL_API_KEY } = require('../config/env');

function safeEqual(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string' || !a || !b) return false;
  const bufA = Buffer.from(a, 'utf8');
  const bufB = Buffer.from(b, 'utf8');
  if (bufA.length !== bufB.length) return false;
  return crypto.timingSafeEqual(bufA, bufB);
}

function requireInternalKey(req, res, next) {
  if (!INTERNAL_API_KEY) {
    return res.status(503).json({
      detail: 'Internal CV integration disabled (INTERNAL_API_KEY not configured).',
    });
  }

  const provided = req.get('X-Internal-Key');
  if (!safeEqual(provided, INTERNAL_API_KEY)) {
    return res.status(401).json({ detail: 'Invalid or missing X-Internal-Key.' });
  }

  return next();
}

module.exports = { requireInternalKey, safeEqual };
