// The microphone is on only from the press of the button until the clip is sent.
const BEEP_MS = 150;
let recorder = null;
let isBusy = false;
let maxSeconds = 0;

// Each language has its own address, because Sarvam is told what is spoken.
const askAt = () => {
  const code = CODES[style].slice(0, 2);
  return code === "hi" ? ASK_AT : `${ASK_AT}/${code}`;
};

// Without the server, or on a page without a microphone, only typed questions work.
async function voiceQuestions() {
  const off = { on: false, seconds: 0 };
  if (!ASK_AT || !navigator.mediaDevices || !window.MediaRecorder) return off;
  try {
    const answer = await fetch(askAt(), { cache: "no-store" });
    return answer.ok ? await answer.json() : off;
  } catch {
    return off;
  }
}

async function beep() {
  const sound = new AudioContext();
  const tone = sound.createOscillator();
  tone.connect(sound.destination);
  tone.start();
  await new Promise((done) => setTimeout(done, BEEP_MS));
  sound.close();
}

// Another equation or a closed box: the clip is thrown away, not sent.
function dropClip() {
  if (!recorder) return;
  recorder.isDropped = true;
  recorder.stop();
}

async function record() {
  quiet();
  heard.textContent = "";
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  } catch {
    say(ASKING.noMicrophone);
    return;
  }
  const about = current;
  const close = () => stream.getTracks().forEach((track) => track.stop());
  await beep();
  if (askForm.hidden || current !== about) {
    close();
    return;
  }
  const clip = new MediaRecorder(stream);
  const pieces = [];
  clip.ondataavailable = ({ data }) => pieces.push(data);
  const limit = setTimeout(() => clip.stop(), maxSeconds * 1000);
  clip.onstop = () => {
    clearTimeout(limit);
    close();
    recorder = null;
    mic.textContent = ASKING.startTalking;
    if (!clip.isDropped) send(new Blob(pieces, { type: clip.mimeType }), about);
  };
  clip.start();
  recorder = clip;
  mic.textContent = ASKING.doneTalking;
}

async function send(clip, about) {
  isBusy = true;
  say(ASKING.wait);
  let text = null;
  let isUsedUp = false;
  try {
    const answer = await fetch(askAt(), { method: "POST", body: clip });
    if (answer.ok) ({ text } = await answer.json());
    else isUsedUp = answer.status === 402;
  } catch (error) {
    console.warn("The question was not sent:", error);
  }
  isBusy = false;
  if (current !== about || askForm.hidden) return;
  heard.textContent = text ? `${ASKING.heard} ${text}` : "";
  if (isUsedUp) say(ASKING.noQuestionsLeft);
  else if (text === null) say(ASKING.notSent);
  else if (!text.trim()) say(ASKING.nothingHeard);
  else ask(text);
}

mic.addEventListener("click", async () => {
  if (recorder) {
    recorder.stop();
    return;
  }
  if (isBusy) return;
  isBusy = true;
  await record();
  isBusy = false;
});
