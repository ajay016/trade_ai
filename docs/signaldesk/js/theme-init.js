/* Sets the theme before first paint to avoid a flash. Light is the default. */
(function () {
  var t = "light";
  try { var s = localStorage.getItem("sd-theme"); if (s === "dark" || s === "light") t = s; } catch (e) {}
  document.documentElement.setAttribute("data-theme", t);
})();
