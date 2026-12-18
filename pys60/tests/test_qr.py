# Compares tgqr with the "qrcode" package (run with Python 3: python3 tests/test_qr.py)
import os, sys, random
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import qrcode, qrcode.constants
import tgqr

def ref(text, mask):
    q = qrcode.QRCode(version=4, error_correction=qrcode.constants.ERROR_CORRECT_L,
                      mask_pattern=mask, border=0)
    q.add_data(text)
    q.make(fit=False)
    return [[1 if x else 0 for x in row] for row in q.get_matrix()]

random.seed(1)
for n in (3, 60, 78):
    t = "".join([chr(random.randint(33, 122)) for i in range(n)])
    for mask in range(8):
        assert tgqr.make(t, mask) == ref(t, mask), (n, mask)
    q = qrcode.QRCode(version=4, error_correction=qrcode.constants.ERROR_CORRECT_L, border=0)
    q.add_data(t); q.make(fit=False)
    assert tgqr.make(t) == [[1 if x else 0 for x in r] for r in q.get_matrix()], n
import base64
for n in (0, 1, 2, 31, 32, 33):
    b = bytes(random.randint(0, 255) for i in range(n))
    assert tgqr.b64url(b.decode("latin-1")) == base64.urlsafe_b64encode(b).decode().rstrip("="), n
print("qr ok")
