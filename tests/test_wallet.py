

def test_scan_a_card_reads_it_on_the_mac_and_never_hands_out_the_number(tmp_path, monkeypatch):
    """A photo of the card, read by the Mac's own text recognition: number (checksum ok), the later of two dates, the
    name; the phone only ever sees the last four, and the photo is deleted at once."""
    import subprocess
    from yolkee import wallet
    t = wallet.read_card("CHASE\nSAPPHIRE PREFERRED\n4242 4242\n4242 4242\nVALID FROM 01/22  GOOD THRU 08/29\nALEX RIVERA\nVISA")
    assert t == {"number": "4242424242424242", "exp": "08/29", "name": "Alex Rivera"}
    assert wallet.read_card("1234 5678 9012 3456")["number"] == ""                 # fails the checksum: not a card number
    seen = {}

    def fake_run(cmd, **k):
        seen["path"] = cmd[-1]
        return subprocess.CompletedProcess(cmd, 0, "AMEX\n3782 822463 10005\n12/27\nJANE DOE\n", "")
    monkeypatch.setattr(subprocess, "run", fake_run)
    r = wallet.scan(b"\xff\xd8photo")
    import os
    assert not os.path.exists(seen["path"])                                        # the photo is gone
    assert r["last4"] == "0005" and r["exp"] == "12/27" and "number" not in r and r["name"] == "Jane Doe"
    s = wallet.take_scan(r["scan"])
    assert s["number"] == "378282246310005" and wallet.take_scan(r["scan"]) is None    # used once
