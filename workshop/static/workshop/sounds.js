// Every noise is made on the spot with Web Audio, so there are no sound files.
let audio;
let master;
let muted = localStorage.getItem("muted") === "yes";

// Phones only allow sound that starts from a tap, so call this in a click.
function wakeSound() {
  if (!audio) {
    audio = new AudioContext();
    master = audio.createGain();
    master.connect(audio.destination);
  }
  master.gain.value = muted ? 0 : 0.35;
  audio.resume();
}

function toggleMute() {
  muted = !muted;
  localStorage.setItem("muted", muted ? "yes" : "no");
  if (master) master.gain.value = muted ? 0 : 0.35;
}

function fade(volume, at, length) {
  const gain = audio.createGain();
  gain.gain.setValueAtTime(volume, at);
  gain.gain.exponentialRampToValueAtTime(0.001, at + length);
  gain.connect(master);
  return gain;
}

function tone(pitch, delay, length, { type = "square", volume = 0.3, slideTo = pitch } = {}) {
  const at = audio.currentTime + delay;
  const voice = audio.createOscillator();
  voice.type = type;
  voice.frequency.setValueAtTime(pitch, at);
  voice.frequency.exponentialRampToValueAtTime(slideTo, at + length);
  voice.connect(fade(volume, at, length));
  voice.start(at);
  voice.stop(at + length);
}

function hiss(delay, length, { pitch = 3000, volume = 0.4 } = {}) {
  const at = audio.currentTime + delay;
  const buffer = audio.createBuffer(1, Math.ceil(audio.sampleRate * length), audio.sampleRate);
  const samples = buffer.getChannelData(0);
  for (let i = 0; i < samples.length; i++) samples[i] = Math.random() * 2 - 1;
  const source = audio.createBufferSource();
  source.buffer = buffer;
  const filter = audio.createBiquadFilter();
  filter.type = "bandpass";
  filter.frequency.value = pitch;
  source.connect(filter).connect(fade(volume, at, length));
  source.start(at);
}

const sounds = {
  scratch: () => hiss(0, 0.05, { pitch: 3500 + Math.random() * 2500, volume: 0.5 }),
  drum: () => hiss(0, 0.07, { pitch: 220, volume: 1.6 }),
  card: (index) => tone(440 * 1.26 ** index, 0, 0.25, { type: "triangle", volume: 0.6 }),
  thud() {
    tone(150, 0, 0.3, { type: "sine", volume: 1.2, slideTo: 40 });
    hiss(0, 0.12, { pitch: 400, volume: 1 });
  },
  // Jingle Bells, 1857, so long out of copyright.
  fanfare() {
    const [c, d, e, g] = [523, 587, 659, 784];
    let at = 0;
    for (const [pitch, beats] of [[e, 1], [e, 1], [e, 2], [e, 1], [e, 1], [e, 2], [e, 1], [g, 1], [c, 1.5], [d, 0.5], [e, 3]]) {
      tone(pitch, at, beats * 0.16);
      tone(pitch * 4, at, 0.08, { type: "triangle", volume: 0.15 });
      at += beats * 0.17;
    }
  },
  trombone() {
    [311, 294, 277].forEach((pitch, i) => tone(pitch, i * 0.35, 0.33, { type: "sawtooth", volume: 0.5 }));
    tone(262, 1.05, 1.1, { type: "sawtooth", volume: 0.5, slideTo: 196 });
  },
  crumple() {
    for (let i = 0; i < 14; i++) hiss(Math.random() * 0.6, 0.06, { pitch: 1000 + Math.random() * 4000, volume: 0.9 });
  },
  sleigh() {
    for (let i = 0; i < 16; i++) {
      tone(2100 + (i % 3) * 330, i * 0.12, 0.12, { type: "triangle", volume: 0.3 });
      hiss(i * 0.12, 0.05, { pitch: 8000, volume: 0.4 });
    }
  },
  shredder() {
    tone(90, 0, 1.8, { type: "sawtooth", volume: 0.6, slideTo: 60 });
    for (let i = 0; i < 24; i++) hiss(i * 0.07, 0.06, { pitch: 1500, volume: 0.9 });
  },
};

// A sound that fails must never stop the show.
function play(name, ...details) {
  if (muted || !audio) return;
  try {
    sounds[name](...details);
  } catch (error) {
    console.warn("No sound:", error);
  }
}
