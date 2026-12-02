# Importing modularot loads (and on first use may build) native liboqs.
# Defer that setup until a party actually needs to perform a transfer.
KEM = "ML-KEM-768"


def ot_send(messages: list[bytes], send, recv) -> None:
    if len(messages) < 2 or any(len(m) != len(messages[0]) for m in messages):
        raise ValueError("OT requires at least two equal-length messages")

    from modularot import OTSender, oqs_kem_factory

    make_kem = oqs_kem_factory(KEM)
    sender = OTSender(make_kem(), messages)
    public_keys = [recv() for _ in messages]
    ciphertexts, sealed_messages, session_id = sender.transfer(public_keys)

    for ciphertext in ciphertexts:
        send(ciphertext)
    for sealed in sealed_messages:
        send(sealed)
    send(session_id)



def ot_receive(choice: int, n: int, send, recv) -> bytes:
    if n < 2 or not 0 <= choice < n:
        raise ValueError("Invalid OT size or choice")

    from modularot import OTReceiver, oqs_kem_factory, resolve_oqs

    make_kem = oqs_kem_factory(KEM)
    receiver = OTReceiver(choice, make_kem(), resolve_oqs(KEM), n=n)

    for public_key in receiver.request():
        send(public_key)

    ciphertexts = [recv() for _ in range(n)]
    sealed_messages = [recv() for _ in range(n)]
    session_id = recv()

    return receiver.finalize(ciphertexts, sealed_messages, session_id)
