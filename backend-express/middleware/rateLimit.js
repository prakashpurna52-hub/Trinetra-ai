/**
 * middleware/rateLimit.js — Simple in-memory fixed-window rate limiter.
 */

'use strict';

/**
 * Create an Express rate-limiting middleware.
 * @param {object} opts
 * @param {number} opts.windowMs Window duration in milliseconds
 * @param {number} opts.max      Max requests allowed per IP within windowMs
 * @param {string} [opts.message] Error message returned on 429
 */
function rateLimit({ windowMs = 60_000, max = 20, message = 'Too many requests. Try again later.' } = {}) {
  const hits = new Map();

  return function rateLimitMiddleware(req, res, next) {
    const key = req.ip || req.socket?.remoteAddress || 'unknown';
    const now = Date.now();

    let entry = hits.get(key);
    if (!entry || now >= entry.resetAt) {
      entry = { count: 0, resetAt: now + windowMs };
      hits.set(key, entry);
    }

    entry.count += 1;

    // Periodically prune expired entries to prevent unbounded memory growth.
    if (hits.size > 1000) {
      for (const [k, v] of hits.entries()) {
        if (now >= v.resetAt) hits.delete(k);
      }
    }

    if (entry.count > max) {
      const retryAfter = Math.max(1, Math.ceil((entry.resetAt - now) / 1000));
      res.set('Retry-After', String(retryAfter));
      return res.status(429).json({ detail: message });
    }

    return next();
  };
}

module.exports = rateLimit;
