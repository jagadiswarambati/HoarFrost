(function () {
  try {
    var k = "hoarfrost.theme.v1";
    var s = window.localStorage.getItem(k);
    var t =
      s === "dark" || s === "light"
        ? s
        : window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches
          ? "light"
          : "dark";
    document.documentElement.setAttribute("data-theme", t);
    document.documentElement.style.colorScheme = t;
  } catch {
    document.documentElement.setAttribute("data-theme", "dark");
  }
})();
