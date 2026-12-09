"""Decode a real garbled session and count the OT messages in both directions."""

from concurrent.futures import ThreadPoolExecutor
from functools import cache
from queue import Queue
from unittest.mock import patch

import evaluate as evaluator
from ot import ot_send


def checked_session(circuit, material, tables, inputs, expected):
    requests, replies = Queue(), Queue()
    request_bytes = reply_bytes = 0

    def request(message):
        nonlocal request_bytes
        request_bytes += len(message)
        requests.put(message)

    def reply(message):
        nonlocal reply_bytes
        reply_bytes += len(message)
        replies.put(message)

    def send_tables():
        for table in tables:
            ot_send(table, send=reply, recv=lambda: requests.get(timeout=60))

    # Byte measurements only. Reuse offsets inside this single evaluation.
    with ThreadPoolExecutor(max_workers=1) as pool:
        job = pool.submit(send_tables)
        with patch.object(evaluator, "switch_offset", cache(evaluator.switch_offset)):
            result = evaluator.evaluate(
                circuit, material, inputs, request, lambda: replies.get(timeout=60)
            )
        job.result()
    if result != expected:
        raise AssertionError((expected, result))
    return request_bytes, reply_bytes
