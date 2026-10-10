/**
 * APP SHELL BEHAVIOUR
 * - Tapping a link in the mobile drawer closes the drawer.
 * - The drawer's Sign out button closes the drawer first, then opens the
 *   sign-out confirmation modal (two overlays cannot be open together).
 * - Pages can set data-auto-open-modal="<modal id>" on <body>-level markup
 *   (see courses/catalog.html) so a form with errors re-opens its modal.
 */
document.addEventListener("DOMContentLoaded", function () {
  var drawer = document.getElementById("mobileSidebar");

  document.querySelectorAll(".offcanvas a").forEach(function (link) {
    link.addEventListener("click", function () {
      var panel = link.closest(".offcanvas");
      if (panel) bootstrap.Offcanvas.getOrCreateInstance(panel).hide();
    });
  });

  var drawerSignOut = document.querySelector("[data-signout-from-drawer]");
  var signOutModal = document.getElementById("signOutModal");
  if (drawerSignOut && signOutModal && drawer) {
    drawerSignOut.addEventListener("click", function () {
      drawer.addEventListener(
        "hidden.bs.offcanvas",
        function () {
          bootstrap.Modal.getOrCreateInstance(signOutModal).show();
        },
        { once: true },
      );
      bootstrap.Offcanvas.getOrCreateInstance(drawer).hide();
    });
  }

  document.querySelectorAll("[data-auto-open-modal]").forEach(function (marker) {
    var modal = document.getElementById(marker.dataset.autoOpenModal);
    if (modal) bootstrap.Modal.getOrCreateInstance(modal).show();
  });

  // Matches SESSION_COOKIE_AGE. The server session is what actually ends the login.
  var signOutForm = document.getElementById("signOutForm");
  if (signOutForm) {
    var idleMs = 30 * 60 * 1000;
    var idleTimer = null;
    function resetIdle() {
      window.clearTimeout(idleTimer);
      idleTimer = window.setTimeout(function () {
        signOutForm.submit();
      }, idleMs);
    }
    ["click", "keydown", "mousemove"].forEach(function (name) {
      document.addEventListener(name, resetIdle, { passive: true });
    });
    resetIdle();
  }
});
