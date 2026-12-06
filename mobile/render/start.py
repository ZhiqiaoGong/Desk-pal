import hashlib
import base64
import os
from pathlib import Path
import subprocess
import sys
import signal
import time
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

os.umask(0o077)
keyfile = Path('/var/data/push.pem')
if not keyfile.exists():
    key = ec.generate_private_key(ec.SECP256R1())
    tmp = keyfile.with_suffix('.tmp')
    tmp.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    tmp.replace(keyfile)
key = serialization.load_pem_private_key(keyfile.read_bytes(), password=None)
point = key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
env = os.environ.copy()
mode = env.get('PAL_AI_MODE', 'mock').strip().lower()
if mode not in ('mock', 'gemini'):
    sys.exit('PAL_AI_MODE must be mock or gemini')
if mode == 'gemini' and not env.get('GEMINI_API_KEY', '').strip():
    sys.exit('Set GEMINI_API_KEY before selecting gemini mode')
password = env.pop('PAL_TEST_PASSWORD')
if len(password) < 12:
    sys.exit('Set a test password with at least 12 characters')
hashed = subprocess.run(['caddy','hash-password'], input=password.encode(), capture_output=True, check=True).stdout.decode().strip()
env.update(PAL_SESSION_KEY=hashlib.pbkdf2_hmac('sha256',password.encode(),keyfile.read_bytes(),100000).hex(), PAL_DB='/var/data/test.sqlite3', PAL_VAPID_PRIVATE=str(keyfile),
           PAL_VAPID_PUBLIC=base64.urlsafe_b64encode(point).decode().rstrip('='),
           PAL_PUBLIC_ORIGIN=env['RENDER_EXTERNAL_URL'], PAL_BACKGROUND_LIFE='1',
           CHAT_PROVIDER='gemini', THOUGHT_PROVIDER='gemini',
           PAL_MOCK_AI='1' if mode == 'mock' else '0', TZ='America/Los_Angeles')
children = []
def stop(*_):
    for child in children:
        child.terminate()
signal.signal(signal.SIGTERM, stop)
try:
    children.append(subprocess.Popen([sys.executable,'server.py'],env={**env,'PORT':'8765'}))
    children.append(subprocess.Popen(['caddy','run','--config','mobile/render/Caddyfile'],env={'PATH':env['PATH'],'HOME':env.get('HOME','/root'),'PORT':env['PORT'],'PAL_PASSWORD_HASH':hashed}))
    while all(child.poll() is None for child in children):
        time.sleep(1)
finally:
    stop()
sys.exit(1)
