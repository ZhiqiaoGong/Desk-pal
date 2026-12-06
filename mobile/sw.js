self.addEventListener('push', event => {
  event.waitUntil(self.registration.showNotification('小栗', {body:event.data?.text()==='test'?'锁屏通知测试成功':'给你发了一条消息',tag:'deskpal-chat'}));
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
