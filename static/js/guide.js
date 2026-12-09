
"use strict";

/* =========================================
   SABROSO "HOW TO USE" GUIDE
   - Opens automatically the first time a user
     logs in on this browser.
   - Reopens from the Guide button in the top bar.
   ========================================= */

document.addEventListener("DOMContentLoaded", function () {

    const guide = document.getElementById("systemGuide");
    if (!guide) return;

    const steps = Array.from(guide.querySelectorAll(".guide-step"));
    const dotsBox = guide.querySelector(".guide-dots");
    const backBtn = guide.querySelector("[data-guide-back]");
    const nextBtn = guide.querySelector("[data-guide-next]");
    const skipBtn = guide.querySelector(".guide-skip");
    const storageKey = "sabroso_guide_seen_" + (guide.dataset.user || "guest");

    let current = 0;
    let stageTimer = null;
    let lastFocus = null;

    // One dot per step.
    const dots = steps.map(function (_, index) {
        const dot = document.createElement("button");
        dot.type = "button";
        dot.className = "guide-dot";
        dot.setAttribute("role", "tab");
        dot.setAttribute("aria-label", "Go to step " + (index + 1));
        dot.addEventListener("click", function () { show(index); });
        dotsBox.appendChild(dot);
        return dot;
    });

    // In the "six stages" step, cycle through each stage animation.
    function startStageCycle(step) {
        stopStageCycle();

        const cycle = step.querySelector("[data-stage-cycle]");
        if (!cycle) return;

        const figures = Array.from(cycle.querySelectorAll(".guide-stage"));
        let index = 0;

        figures.forEach(function (fig, i) { fig.hidden = i !== 0; });

        stageTimer = setInterval(function () {
            figures[index].hidden = true;
            index = (index + 1) % figures.length;
            figures[index].hidden = false;
        }, 2800);
    }

    function stopStageCycle() {
        if (stageTimer) {
            clearInterval(stageTimer);
            stageTimer = null;
        }
    }

    function show(index) {
        current = Math.max(0, Math.min(index, steps.length - 1));

        steps.forEach(function (step, i) {
            step.hidden = i !== current;
        });

        dots.forEach(function (dot, i) {
            dot.classList.toggle("is-active", i === current);
            dot.setAttribute("aria-selected", i === current ? "true" : "false");
        });

        const isLast = current === steps.length - 1;

        backBtn.hidden = current === 0;
        skipBtn.hidden = isLast;
        nextBtn.textContent = isLast
            ? "Finish"
            : (current === 0 ? "Start the tour" : "Next");

        startStageCycle(steps[current]);
    }

    function open(startAt) {
        lastFocus = document.activeElement;
        guide.hidden = false;
        document.body.classList.add("modal-open");
        show(startAt || 0);
        nextBtn.focus();
    }

    function close() {
        guide.hidden = true;
        stopStageCycle();
        document.body.classList.remove("modal-open");

        try {
            localStorage.setItem(storageKey, "1");
        } catch (error) {
            // Storage blocked: the guide may show again next time.
        }

        if (lastFocus && lastFocus.focus) lastFocus.focus();
    }

    backBtn.addEventListener("click", function () { show(current - 1); });

    nextBtn.addEventListener("click", function () {
        if (current === steps.length - 1) {
            close();
        } else {
            show(current + 1);
        }
    });

    guide.querySelectorAll("[data-guide-close]").forEach(function (button) {
        button.addEventListener("click", close);
    });

    guide.addEventListener("click", function (event) {
        if (event.target === guide) close();
    });

    document.addEventListener("keydown", function (event) {
        if (guide.hidden) return;

        if (event.key === "Escape") close();
        if (event.key === "ArrowRight" && current < steps.length - 1) show(current + 1);
        if (event.key === "ArrowLeft" && current > 0) show(current - 1);
    });

    // Top bar "Guide" button.
    document.querySelectorAll("[data-open-guide]").forEach(function (button) {
        button.addEventListener("click", function () { open(0); });
    });

    // First visit for this user on this browser: show automatically.
    let seen = false;
    try {
        seen = localStorage.getItem(storageKey) === "1";
    } catch (error) {
        seen = false;
    }

    if (!seen) open(0);
});
