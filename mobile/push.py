"""Private iPhone test deployment. The reverse proxy authenticates all requests."""
import json
import os
import re
from urllib.parse import urlsplit

def subscribe(c, subscription):
    endpoint = subscription.get('endpoint', '')
    url = urlsplit(endpoint)
    host = url.hostname or ''
    if (url.scheme != 'https' or not (host == 'web.push.apple.com' or host.endswith('.push.apple.com'))
            or url.username or url.password or url.port not in (None, 443)):
        raise ValueError('需要 iPhone 的推送地址')
    keys = subscription.get('keys') or {}
    if not all(isinstance(keys.get(k), str) and keys[k] for k in ('auth', 'p256dh')):
        raise ValueError('推送订阅缺少密钥')
    c.execute('CREATE TABLE IF NOT EXISTS push_devices(endpoint TEXT PRIMARY KEY, subscription TEXT NOT NULL)')
    c.execute('INSERT OR REPLACE INTO push_devices VALUES (?,?)', (endpoint, json.dumps(subscription)))

def message_preview(message):
    first=re.split(r'(?<=[。！？!?…])(?=[^。！？!?…」』”’])|(?<=\.)\s+|[\r\n]+', message.strip(), maxsplit=1)[0]
    return first if len(first)<=80 else first[:79]+'…'


def notify(c, *, message='', test_endpoint=None):
    from pywebpush import webpush, WebPushException
    if not c.execute("SELECT 1 FROM sqlite_master WHERE name='push_devices'").fetchone():
        return
    payload='test' if test_endpoint else json.dumps({'preview':message_preview(message)},ensure_ascii=False)
    for endpoint, data in c.execute('SELECT endpoint,subscription FROM push_devices').fetchall():
        if test_endpoint and endpoint != test_endpoint:
            continue
        try:
            webpush(subscription_info=json.loads(data), data=payload, ttl=3600, timeout=10,
                    vapid_private_key=os.environ['PAL_VAPID_PRIVATE'],
                    vapid_claims={'sub':os.environ['PAL_VAPID_CONTACT']})
        except WebPushException as exc:
            status = getattr(exc.response, 'status_code', None)
            if status in (404,410):
                c.execute('DELETE FROM push_devices WHERE endpoint=?',(endpoint,))
            else:
                print('推送发送失败', status, flush=True)
