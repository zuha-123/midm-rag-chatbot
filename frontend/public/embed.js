// Add to the website: <script src="https://YOUR-ASSISTANT-HOST/embed.js" async></script>
(function () {
  // document.currentScript is null when a framework injects the tag, so fall back to finding it
  var script = document.currentScript || document.querySelector('script[src$="/embed.js"]');
  if (!script || window.__midmAssistant) return;
  window.__midmAssistant = true;
  var base = new URL(script.src, location.href).origin;
  function mount() {
    var f = document.createElement("iframe");
    f.title = "MIDM Assistant";
    f.allow = "clipboard-write";
    f.src = base + "/?embed=1";
    f.style.cssText = "position:fixed;right:0;bottom:0;border:0;z-index:2147483000;width:96px;height:96px;max-width:100vw;background:transparent;color-scheme:normal";
    window.addEventListener("message", function (e) {
      if (e.origin !== base || e.source !== f.contentWindow) return;
      var open = e.data === "midm:open";
      f.style.width = open ? "min(420px,100vw)" : "96px";
      f.style.height = open ? (window.CSS && CSS.supports("height", "100dvh") ? "min(680px,100dvh)" : "min(680px,100vh)") : "96px";
    });
    document.body.appendChild(f);
  }
  if (document.body) mount();
  else document.addEventListener("DOMContentLoaded", mount);
})();
