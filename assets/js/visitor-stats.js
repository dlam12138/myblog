(() => {
  const host = document.currentScript?.dataset.siteHost;
  // Exclude local previews, Cloudflare preview domains and embedded copies.
  if (!host || ['localhost', '127.0.0.1', '::1', '[::1]'].includes(location.hostname) || location.hostname !== host || window.top !== window.self) return;
  const script = document.createElement('script');
  script.src = 'https://busuanzi.ibruce.info/busuanzi/2.3/busuanzi.pure.mini.js';
  script.async = true;
  document.head.append(script);
})();
