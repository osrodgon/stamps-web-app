/* The research screen: one job.
 *
 * The proposal is a form; the only thing that needs a script is the number on the
 * button, which has to say how many rows the ticks would write before they are
 * written. No interface text lives here: the count is a number in the page.
 */
(() => {
  const boxes = () => Array.from(document.querySelectorAll(".dd-check"));
  const counter = document.getElementById("tick-count");

  if (!counter) {
    return;
  }

  const update = () => {
    counter.textContent = String(
      boxes().filter((box) => box.checked).length
    );
  };

  boxes().forEach((box) => box.addEventListener("change", update));
  update();
})();
