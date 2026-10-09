/* ============================================================================
   LANDING PAGE BEHAVIOUR
   Small, dependency-free additions to the landing page.

   Contents:
     1. Sponsor carousel — respect prefers-reduced-motion
   ============================================================================ */

/* ---------------------------------------------------------------------------
   1. SPONSOR CAROUSEL — REDUCED MOTION
   The carousel is started by the markup attribute `data-bs-ride="carousel"`,
   which makes Bootstrap autoplay it on window load. Bootstrap has no built-in
   opt-out for prefers-reduced-motion, so a visitor who has asked their
   operating system to limit animation still gets a slideshow that moves on its
   own every 3.8 seconds.

   This pauses it for those visitors only. Everyone else is unaffected, and the
   indicator dots plus touch swipe still work, so the content stays reachable —
   it simply stops moving on its own. (The prev/next arrows were removed from
   the markup, so the dots are the only visible control.)
   --------------------------------------------------------------------------- */
(function () {
  "use strict";

  function pauseSponsorCarousel() {
    // Only visitors who have requested reduced motion get this.
    if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return;
    }

    var el = document.getElementById("sponsorCarousel");
    // Guard: the element, and the Bootstrap global, must both exist.
    if (!el || !window.bootstrap || !window.bootstrap.Carousel) {
      return;
    }

    // getOrCreateInstance returns the running instance if one already exists,
    // rather than constructing a competing second one.
    window.bootstrap.Carousel.getOrCreateInstance(el).pause();
  }

  /* 'load' is used deliberately, not DOMContentLoaded. Bootstrap registers its
     autoplay handler on window load, and this script is parsed after the
     bundle, so by the time this runs the carousel has already started — calling
     pause() on DOMContentLoaded would be undone a moment later when Bootstrap
     starts cycling. */
  window.addEventListener("load", pauseSponsorCarousel);
})();

/* ---------------------------------------------------------------------------
   DIAGNOSTIC
   Reports why the sponsor carousel is or is not cycling. Open the browser's
   developer tools and read the Console - it prints one [EduTrack] line.

   This block exists because "the carousel does not slide" has several
   unrelated causes (script not loaded, element missing, autoplay suppressed by
   reduced motion, page served from cache) and reading the real state is far
   faster than re-checking the markup each time.

   Delete this whole block once the carousel is confirmed working in production.
   --------------------------------------------------------------------------- */
window.addEventListener("load", function () {
  var el = document.getElementById("sponsorCarousel");

  if (!window.bootstrap) {
    console.warn("[EduTrack] Bootstrap JS did not load - the carousel cannot run. " +
      "Check the CDN <script> tag and the network tab for a blocked request.");
    return;
  }
  if (!el) {
    console.warn("[EduTrack] #sponsorCarousel is not in the DOM.");
    return;
  }

  var instance = window.bootstrap.Carousel.getInstance(el);
  console.info("[EduTrack] sponsor carousel:", {
    ride: el.getAttribute("data-bs-ride"),
    intervalMs: el.getAttribute("data-bs-interval"),
    pause: el.getAttribute("data-bs-pause"),
    // false means Bootstrap has not started it yet - a failed CDN load is the
    // usual cause. null means no instance exists at all.
    initialised: !!instance,
    // Bootstrap's private flag: true while the timer is stopped.
    currentlyPaused: instance ? instance._isPaused : null,
    slides: el.querySelectorAll(".carousel-item").length,
    // If this is true, the pause above is why it looked frozen.
    reducedMotion: window.matchMedia("(prefers-reduced-motion: reduce)").matches
  });
});
