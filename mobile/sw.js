self.addEventListener('push', event => {
  const payload = event.data?.text();
  let body = '给你发了一条消息';
  if (payload === 'test') body = '锁屏通知测试成功';
  else if (payload?.startsWith('{')) {
    try {
      const {preview} = JSON.parse(payload);
      if (typeof preview === 'string' && preview.trim()) body = preview;
    } catch { /* Older or incomplete payloads still announce the message. */ }
  }
  event.waitUntil(self.registration.showNotification('小栗', {body, tag:'deskpal-chat'}));
});
self.addEventListener('notificationclick', event => {
  event.notification.close();
  event.waitUntil((async () => {
    const windows = await clients.matchAll({type:'window',includeUncontrolled:true});
    const chat = windows.find(w => new URL(w.url).pathname === '/mobile');
    if (chat) return chat.focus();
    return clients.openWindow('/mobile');
  })());
});
