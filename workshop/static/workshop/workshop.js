// The Letter Show. Each act waits for a real step on the server, one request at
// a time. The open request also keeps the Sprite awake.
const find = (selector) => document.querySelector(selector);
const show = find("#show");
const stage = find(".stage");
const writer = find("#writer");
const boss = find("#boss");
const paper = find("#paper");
const script = find("#script");
const stamp = find("#stamp");
const cards = find("#cards");
const extra = find("#extra");
const caption = find("#caption");

let hurry = false;
const pause = (ms) => new Promise((done) => setTimeout(done, hurry ? Math.min(ms, 60) : ms));
const pick = (list) => list[Math.floor(Math.random() * list.length)];

const SCRIBBLING = [
  "is chewing the quill...",
  "is looking up how to spell 'gratitude'...",
  "has glitter in the ink again...",
  "is weeping onto the parchment...",
];
const JUDGING = ["is putting on his reading glasses...", "is sighing already...", "is reaching for the red pen..."];

async function post(form) {
  const response = await fetch(form.action, {
    method: "POST",
    body: new FormData(form),
    headers: { Accept: "application/json" },
  });
  const answer = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(answer.error || `The workshop said ${response.status}.`);
  return answer;
}

// Repeat a noise until the server has answered, for at least `least` ms.
async function during(work, noise, every, least = 0) {
  const timer = setInterval(() => play(noise), every);
  try {
    const [answer] = await Promise.all([work, pause(least)]);
    return answer;
  } finally {
    clearInterval(timer);
  }
}

function openShow(title) {
  wakeSound();
  hurry = false;
  find("#billing").textContent = title;
  find("#skip").hidden = false;
  find("#leave").hidden = true;
  show.showModal();
}

function setScene(name) {
  stage.dataset.scene = name;
}

function clearPaper() {
  paper.className = "";
  stamp.className = "";
  script.textContent = "";
  cards.replaceChildren();
  extra.replaceChildren();
}

async function writeOut(text) {
  script.textContent = "";
  for (const word of text.split(/(?<=\s)/)) {
    script.textContent += word;
    paper.scrollTop = paper.scrollHeight;
    play("scratch");
    await pause(70);
  }
}

function confetti(bits) {
  for (let i = 0; i < 40; i++) {
    const bit = document.createElement("i");
    bit.textContent = pick(bits);
    bit.style.left = `${Math.random() * 100}%`;
    bit.style.animationDelay = `${Math.random() * 0.8}s`;
    extra.append(bit);
  }
}

async function holdUpCards(scores) {
  for (const [index, [name, score]] of Object.entries(scores).entries()) {
    const card = document.createElement("li");
    const number = document.createElement("b");
    number.textContent = score ?? "?";
    card.append(number, name);
    cards.append(card);
    play("card", index);
    await pause(550);
  }
}

async function bringDownStamp(word) {
  stamp.textContent = word;
  stamp.className = word === "PASS" ? "pass" : "redo";
  play("thud");
  await pause(700);
}

async function performLetter(form) {
  const { elf, face, item } = form.dataset;
  writer.textContent = face;
  boss.textContent = boss.dataset.face;
  for (;;) {
    clearPaper();
    setScene("writing");
    caption.textContent = `${elf} ${pick(SCRIBBLING)}`;
    let step = await during(post(form), "scratch", 130, 600);
    if (step.status === "written") {
      caption.textContent = `${elf} writes about ${item}.`;
      await writeOut(step.text);
      await pause(500);
      setScene("judging");
      caption.textContent = `The foreman ${pick(JUDGING)}`;
      step = await during(post(form), "drum", 75, 1600);
    }
    // After a reload the letter may already be written, so show it now.
    script.textContent = step.text;
    setScene("judging");
    paper.scrollTop = 0;
    await holdUpCards(step.scores);
    caption.textContent = `“${step.remark}”`;
    if (step.status !== "sent_back") {
      await bringDownStamp("PASS");
      play("fanfare");
      confetti(["🎉", "🎄", "⭐", "🧦", "🥦"]);
      await pause(3000);
      return;
    }
    await bringDownStamp("REDO");
    play("trombone");
    await pause(2200);
    play("crumple");
    paper.classList.add("crumpled");
    caption.textContent = `Right in the hat! ${elf} has to start again.`;
    await pause(1300);
  }
}

function endShow(message) {
  caption.textContent = message;
  find("#skip").hidden = true;
  find("#leave").hidden = false;
}

async function performLetters(jobs) {
  openShow("");
  try {
    for (const [index, job] of jobs.entries()) {
      const count = jobs.length > 1 ? `Letter ${index + 1} of ${jobs.length}: ` : "";
      find("#billing").textContent = count + job.dataset.item;
      await performLetter(job);
    }
    endShow(jobs.length > 1 ? "Every letter is written. Over to you!" : "The letter is written. Over to you!");
  } catch (error) {
    endShow(`The elves are stuck. ${error.message}`);
  }
}

const jobs = [...document.querySelectorAll("form.draft")];
for (const job of jobs) {
  job.addEventListener("submit", (event) => {
    event.preventDefault();
    performLetters([job]);
  });
}
const start = find("#start-elves");
if (start) {
  start.hidden = false;
  start.addEventListener("click", () => performLetters(jobs));
}

const envelope = find("#envelope");

// Resolves to "post", "file" or "back", whichever button is tapped.
function addressEnvelope() {
  envelope.reset();
  return new Promise((done) => {
    envelope.onsubmit = (event) => {
      event.preventDefault();
      done(event.submitter?.value ?? "post");
    };
  });
}

// Runs the envelope scenes. Returns false if the human changes their mind.
async function sealLetter(form) {
  caption.textContent = "In it goes...";
  setScene("folding");
  play("crumple");
  await pause(1500);
  const field = form.elements.email;
  if (!field) return true;
  caption.textContent = "Who is it for?";
  setScene("addressing");
  play("thud");
  const choice = await addressEnvelope();
  if (choice === "back") return false;
  if (choice === "file") envelope.reset();
  field.value = find("#address").value;
  return true;
}

async function deliverVerdict(form) {
  const nice = form.dataset.verdict === "nice";
  openShow(nice ? "Officially NICE!" : "Officially NAUGHTY!");
  find("#skip").hidden = true;
  clearPaper();
  writer.textContent = "";
  boss.textContent = nice ? "" : "🗑️";
  script.textContent = form.closest(".note").querySelector(".letter").innerText;
  if (nice && !(await sealLetter(form))) return show.close();
  const email = form.elements.email?.value;
  boss.textContent = nice ? "🛷" : "🗑️";
  if (nice) caption.textContent = email ? `Sending a real email to ${email}...` : "Off it goes!";
  else caption.textContent = "Into the shredder!";
  setScene(nice ? "posting" : "shredding");
  play(nice ? "sleigh" : "shredder");
  try {
    const [answer] = await Promise.all([post(form), pause(2300)]);
    if (answer.problems.length) return endShow(answer.problems.join(" "));
    location.reload();
  } catch (error) {
    endShow(`Something jammed. ${error.message}`);
  }
}

for (const field of document.querySelectorAll(".plain-email")) field.hidden = true;
for (const form of document.querySelectorAll("form.decision")) {
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    deliverVerdict(form);
  });
}

const muteButton = find("#mute");
const labelMute = () => (muteButton.textContent = muted ? "🔇 Sound off" : "🔊 Sound on");
labelMute();
muteButton.addEventListener("click", () => {
  toggleMute();
  labelMute();
});
find("#skip").addEventListener("click", () => (hurry = true));
// Reloading picks up where the elves left off.
find("#leave").addEventListener("click", () => location.reload());
show.addEventListener("cancel", (event) => event.preventDefault());
