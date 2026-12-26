// Drafts one gift at a time. The open request also keeps the Sprite awake.
const start = document.querySelector("#start-elves");
const progress = document.querySelector("#progress");

if (start) {
  start.hidden = false;
  start.addEventListener("click", async () => {
    start.disabled = true;
    const jobs = [...document.querySelectorAll("form.draft")];
    for (const job of jobs) job.querySelector("button").disabled = true;
    for (const [index, job] of jobs.entries()) {
      progress.textContent = `✏️ ${index + 1} of ${jobs.length}: scribbling about ${job.dataset.item}...`;
      try {
        const response = await fetch(job.action, {
          method: "POST",
          body: new FormData(job),
          headers: { Accept: "application/json" },
        });
        if (!response.ok) {
          const problem = await response.json().catch(() => ({}));
          throw new Error(problem.error || `The workshop said ${response.status}.`);
        }
      } catch (error) {
        progress.textContent = `The elves are stuck. ${error.message} Reload the page to try again.`;
        return;
      }
    }
    location.reload();
  });
}
