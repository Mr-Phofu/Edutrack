/**
 * LOGIN PAGE BEHAVIOUR
 * - Show / hide password toggle.
 * - Disable the submit button after a valid submit to block double posts.
 * The form posts to Django; the server does the real validation.
 */
(function () {
  "use strict";

  var form = document.getElementById("loginForm");
  if (!form) return;

  var passwordInput = document.getElementById("login-password");
  var toggle = document.getElementById("togglePassword");
  var submitBtn = document.getElementById("loginSubmit");

  if (toggle && passwordInput) {
    toggle.addEventListener("click", function () {
      var showing = passwordInput.type === "text";
      passwordInput.type = showing ? "password" : "text";
      toggle.setAttribute("aria-label", showing ? "Show password" : "Hide password");
      var icon = toggle.querySelector("i");
      if (icon) icon.className = showing ? "bi bi-eye" : "bi bi-eye-slash";
    });
  }

  form.addEventListener("submit", function () {
    if (!form.checkValidity()) return;
    submitBtn.disabled = true;
    submitBtn.innerHTML =
      '<span class="spinner-border spinner-border-sm me-2" aria-hidden="true"></span>Signing in';
  });
})();
