(function () {
  "use strict";
  var root = document.documentElement, tools = document.querySelector(".reader-tools");
  var themes = ["sepia", "light", "night"], sizes = [1.05, 1.2, 1.35, 1.5, 1.7];
  function get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  var theme = themes.indexOf(get("theme"));
  if (theme < 0) theme = window.matchMedia("(prefers-color-scheme: dark)").matches ? 2 : 0;
  var size = parseInt(get("size"), 10);
  if (!(size >= 0 && size < sizes.length)) size = 1;
  function apply() {
    root.setAttribute("data-theme", themes[theme]);
    root.style.setProperty("--size", sizes[size] + "rem");
  }
  apply();
  if (tools) {
    tools.hidden = false;
    tools.addEventListener("click", function (e) {
      var b = e.target.closest("button");
      if (!b) return;
      if (b.dataset.size) {
        size = Math.max(0, Math.min(sizes.length - 1, size + Number(b.dataset.size)));
        set("size", size);
      } else {
        theme = (theme + 1) % themes.length;
        set("theme", themes[theme]);
      }
      apply();
    });
  }
  document.querySelectorAll("ins.adsbygoogle").forEach(function () {
    (window.adsbygoogle = window.adsbygoogle || []).push({});
  });
})();
