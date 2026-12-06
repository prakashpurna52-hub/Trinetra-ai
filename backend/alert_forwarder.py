"""
alert_forwarder.py — Non-blocking alert queue from CV threads to Express.

Inference threads call `submit(result)` synchronously. Per-camera cooldown
prevents flooding, and a single background worker thread POSTs alerts to
Express (`POST /api/internal/alerts`) with `X-Internal-Key`.
"""

from __future__ import annotations

import json
import logging
import queue
import threading
import time
import urllib.error
import urllib.request
from typing import Optional

from cv_inference import InferenceResult

logger = logging.getLogger("trinetra.alert_forwarder")


class AlertForwarder:
    """Thread-safe, cooldown-gated HTTP forwarder for CV hazard alerts."""

    def __init__(
        self,
        express_url: str,
        api_key: str,
        cooldown_seconds: float = 60.0,
        max_queue_size: int = 128,
        request_timeout: float = 5.0,
    ) -> None:
        self._endpoint = f"{express_url.rstrip('/')}/api/internal/alerts"
        self._api_key = api_key
        self._cooldown = max(float(cooldown_seconds), 0.0)
        self._timeout = max(float(request_timeout), 1.0)

        self._queue: queue.Queue[Optional[dict]] = queue.Queue(maxsize=max_queue_size)
        self._lock = threading.Lock()
        self._last_sent: dict[int, float] = {}
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

        self.sent: int = 0
        self.failed: int = 0
        self.suppressed: int = 0

    def start(self) -> None:
        """Start the background forwarding thread. Idempotent."""
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._worker_loop,
                name="alert-forwarder",
                daemon=True,
            )
            self._thread.start()
            logger.info("[Forwarder] Started -> %s", self._endpoint)

    def stop(self) -> None:
        """Signal the worker thread to exit and wait briefly for drain."""
        self._stop_event.set()
        try:
            self._queue.put_nowait(None)
        except queue.Full:
            pass
        with self._lock:
            thread = self._thread
            self._thread = None
        if thread:
            thread.join(timeout=5.0)
        logger.info(
            "[Forwarder] Stopped (sent=%d, failed=%d, suppressed=%d).",
            self.sent,
            self.failed,
            self.suppressed,
        )

    def submit(self, result: InferenceResult) -> bool:
        """
        Enqueue an alert from an inference thread.

        Returns True if accepted for delivery, False if disabled, within
        per-camera cooldown, or dropped due to a full queue.
        """
        if not self._api_key:
            with self._lock:
                self.suppressed += 1
            return False

        now = time.monotonic()
        with self._lock:
            last = self._last_sent.get(result.camera_id)
            if last is not None and (now - last) < self._cooldown:
                self.suppressed += 1
                return False
            self._last_sent[result.camera_id] = now

        payload = {
            "camera_id": result.camera_id,
            "hazard": result.hazard.value,
            "confidence": round(float(result.confidence), 4),
        }
        try:
            self._queue.put_nowait(payload)
            return True
        except queue.Full:
            with self._lock:
                self.suppressed += 1
            logger.warning("[Forwarder] Alert queue full; dropping alert for Camera #%d.", result.camera_id)
            return False

    def _worker_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                item = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue

            if item is None:
                break

            self._post_with_retry(item)

    def _post_with_retry(self, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        headers = {
            "Content-Type": "application/json",
            "X-Internal-Key": self._api_key,
        }

        for attempt in range(1, 3):
            req = urllib.request.Request(self._endpoint, data=body, headers=headers, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=self._timeout) as resp:
                    status = resp.status
                with self._lock:
                    if status == 202:
                        self.suppressed += 1
                    else:
                        self.sent += 1
                return
            except urllib.error.HTTPError as err:
                # 4xx errors (bad camera ID, invalid key, validation) will not succeed on retry.
                logger.error(
                    "[Forwarder] Express rejected alert for Camera #%s (HTTP %d).",
                    payload.get("camera_id"),
                    err.code,
                )
                with self._lock:
                    self.failed += 1
                return
            except Exception as err:
                logger.warning(
                    "[Forwarder] Attempt %d/2 failed for Camera #%s: %s",
                    attempt,
                    payload.get("camera_id"),
                    err,
                )
                if attempt < 2 and not self._stop_event.wait(0.5):
                    continue
                with self._lock:
                    self.failed += 1
