(function () {
  var themeButton = document.querySelector("[data-theme-toggle]");
  var menu = document.querySelector("[data-menu]");
  var close = document.querySelector("[data-menu-close]");
  var drawer = document.querySelector("[data-drawer]");

  function applyTheme(theme) {
    document.body.dataset.theme = theme;
    themeButton.textContent = theme === "dark" ? "☀" : "☾";
    themeButton.setAttribute("aria-label", theme === "dark" ? "Switch to light mode" : "Switch to dark mode");
  }

  var savedTheme;
  try { savedTheme = localStorage.getItem("cheetsheet-theme"); } catch (error) {}
  applyTheme(savedTheme === "light" ? "light" : "dark");
  themeButton.hidden = false;
  themeButton.addEventListener("click", function () {
    var theme = document.body.dataset.theme === "dark" ? "light" : "dark";
    applyTheme(theme);
    try { localStorage.setItem("cheetsheet-theme", theme); } catch (error) {}
  });

  if (typeof drawer.showModal !== "function") return;
  drawer.appendChild(document.querySelector("#site-navigation"));
  menu.hidden = false;
  close.hidden = false;
  menu.addEventListener("click", function () {
    drawer.showModal();
    menu.setAttribute("aria-expanded", "true");
    close.focus();
  });
  close.addEventListener("click", function () { drawer.close(); });
  drawer.addEventListener("click", function (event) {
    if (event.target === drawer) drawer.close();
  });
  drawer.addEventListener("close", function () {
    menu.setAttribute("aria-expanded", "false");
  });
})();
