/**
 * controllers/internalController.js — Handlers for CV engine callbacks.
 */

'use strict';

const { pool } = require('../config/db');
const { ALERT_COOLDOWN_SECONDS } = require('../config/env');
const { raiseIncident, hasRecentIncident } = require('../services/incidentService');

/**
 * POST /api/internal/alerts
 * Called by the Python CV engine when a hazard detection exceeds threshold.
 */
async function raiseAlert(req, res) {
  const { camera_id, hazard, confidence } = req.body;

  try {
    const [[camera]] = await pool.query(
      `SELECT id, user_id, device_name, location_tag, status
         FROM cameras
        WHERE id = ?
        LIMIT 1`,
      [camera_id]
    );

    if (!camera) {
      return res.status(404).json({ detail: `Camera #${camera_id} not found.` });
    }

    if (camera.status !== 'active') {
      return res.status(202).json({
        suppressed: 'inactive',
        detail: `Camera #${camera_id} is inactive.`,
      });
    }

    if (await hasRecentIncident(camera.id, ALERT_COOLDOWN_SECONDS)) {
      return res.status(202).json({
        suppressed: 'cooldown',
        detail: `Camera #${camera_id} is within its ${ALERT_COOLDOWN_SECONDS}s alert cooldown.`,
      });
    }

    const alert = await raiseIncident({
      camera,
      hazardType: hazard,
      confidence,
    });

    return res.status(201).json({
      status: 'incident_created',
      incident_id: alert.incident_id,
      alert,
    });
  } catch (err) {
    console.error('[Internal] raiseAlert error:', err);
    return res.status(500).json({ detail: 'Failed to record CV alert.' });
  }
}

module.exports = { raiseAlert };
