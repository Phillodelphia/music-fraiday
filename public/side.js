// Design 2. Loaded after the script in join.html, and wraps its show() function.
(() => {
  const classicShow = show;
  let busy = false;

  function remember(on) {
    try { localStorage.setItem("sideDesign", on ? "1" : ""); } catch {}
  }
  try {
    document.body.classList.toggle("side", !!localStorage.getItem("sideDesign"));
  } catch {}

  const button = document.createElement("button");
  const label = () =>
    (button.textContent = document.body.classList.contains("side") ? "Design 1" : "Design 2");
  button.onclick = () => {
    remember(document.body.classList.toggle("side"));
    label();
  };
  label();
  document.querySelector(".controls").append(button);

  show = async function (i) {
    const target = Math.max(0, Math.min(i, songs.length));
    const animate =
      document.body.classList.contains("side") &&
      target !== index &&                 // a different song
      target < songs.length &&            // not going to the list
      !$("slide").hidden &&               // not coming from the list
      matchMedia("(min-width: 701px)").matches &&
      !matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (busy) return;                     // ignore clicks during the animation
    if (!animate) return classicShow(i);
    busy = true;

    const panel = document.querySelector("#slide .info");
    const wipe = document.createElement("div");
    wipe.className = "wipe";
    document.body.append(wipe);
    try {
      // 1. grow from the panel until it covers the screen
      await wipe.animate(
        [{ width: `${panel.offsetWidth}px`, opacity: 0.3 }, { width: "100vw", opacity: 1 }],
        { duration: 400, easing: "ease-in", fill: "forwards" }
      ).finished;
      // 2. change song while it's covered
      if (songs) classicShow(target);
      // 3. fade out to show the new song
      await wipe.animate(
        [{ opacity: 1 }, { opacity: 0 }],
        { duration: 600, easing: "ease-out", fill: "forwards" }
      ).finished;
    } finally {
      wipe.remove();
      busy = false;
    }
  };
})();