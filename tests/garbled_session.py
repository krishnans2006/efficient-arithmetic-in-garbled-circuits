from concurrent.futures import ThreadPoolExecutor
from queue import Queue

from evaluate import evaluate
from garble import garble
from ot import ot_send


def run_session(circuit, garbler_inputs, evaluator_inputs):
    material, tables = garble(circuit, garbler_inputs)
    requests, replies = Queue(), Queue()

    def send_input_labels():
        for messages in tables:
            ot_send(messages, send=replies.put, recv=lambda: requests.get(timeout=10))

    with ThreadPoolExecutor(max_workers=1) as executor:
        sender = executor.submit(send_input_labels)
        try:
            return evaluate(
                circuit,
                material,
                evaluator_inputs,
                send=requests.put,
                recv=lambda: replies.get(timeout=10),
            )
        finally:
            sender.result()
