// The graph of an equation as a tone: higher where the curve is higher, and moving from the
// left ear to the right. The page has worked out the curve, so nothing is looked up or sent.
const GRAPH_SECONDS = 4;
const GRAPH_START_MS = 250;
const LOWEST_HZ = 220;
const OCTAVES = 2;
const LOUDNESS = 0.35;
const FADE_SECONDS = 0.02;
const hearGraph = document.getElementById("hear-graph");
const drawing = document.getElementById("graph");
const curveLine = document.getElementById("curve");
const curvePlace = document.getElementById("curve-place");
const graphs = new Map(equations.filter((element) => element.dataset.graph)
  .map((element) => [element, JSON.parse(element.dataset.graph)]));
let sound;
let tone;

// It is only drawn while it is the graph of the open equation.
function offerGraph(element) {
  hearGraph.hidden = !graphs.has(element);
  drawing.hidden = true;
}

function drawGraph({ heights, xAxis, yAxis }) {
  const at = (index) => index / (heights.length - 1) * 1000;
  // After a gap the line starts anew.
  curveLine.setAttribute("d", heights.map((height, index) => (height === null ? ""
    : `${(heights[index - 1] ?? null) === null ? "M" : "L"}${at(index).toFixed(1)} ${1000 - height}`)).join(""));
  const axes = [["x-axis", xAxis, ["y1", "y2"], (place) => 1000 - place], ["y-axis", yAxis, ["x1", "x2"], (place) => place]];
  axes.forEach(([id, place, ends, onScreen]) => {
    const axis = document.getElementById(id);
    axis.style.display = place === null ? "none" : "";
    if (place !== null) ends.forEach((end) => axis.setAttribute(end, onScreen(place)));
  });
  curvePlace.style.display = "none";
  drawing.hidden = false;
}

function stopTone() {
  if (!tone) return;
  const { volume, source, frame } = tone;
  tone = undefined;
  cancelAnimationFrame(frame);
  curvePlace.style.display = "none";
  // Not cut off at once, which would be heard as a click.
  volume.gain.cancelScheduledValues(sound.currentTime);
  volume.gain.setTargetAtTime(0, sound.currentTime, FADE_SECONDS / 4);
  source.onended = null;
  source.stop(sound.currentTime + FADE_SECONDS * 2);
}

const hzOf = (height) => LOWEST_HZ * 2 ** (height / 1000 * OCTAVES);

function playTone(heights, seconds, ended) {
  sound ??= new AudioContext();
  sound.resume();
  const source = new OscillatorNode(sound, { type: "triangle" });
  const volume = new GainNode(sound, { gain: 0 });
  const side = new StereoPannerNode(sound, { pan: -1 });
  source.connect(volume).connect(side).connect(sound.destination);
  const start = sound.currentTime + GRAPH_START_MS / 1000;
  const timeOf = (index) => start + index / (heights.length - 1) * seconds;
  side.pan.setValueAtTime(-1, start);
  side.pan.linearRampToValueAtTime(1, start + seconds);
  heights.forEach((height, index) => {
    if (height === null) return;
    const [isFirst, isLast] = [heights[index - 1], heights[index + 1]].map((one) => (one ?? null) === null);
    if (isFirst) {
      source.frequency.setValueAtTime(hzOf(height), timeOf(index));
      volume.gain.setValueAtTime(0, timeOf(index));
      volume.gain.linearRampToValueAtTime(LOUDNESS, timeOf(index) + FADE_SECONDS);
    } else source.frequency.linearRampToValueAtTime(hzOf(height), timeOf(index));
    if (isLast) {
      volume.gain.setValueAtTime(LOUDNESS, timeOf(index));
      volume.gain.linearRampToValueAtTime(0, timeOf(index) + FADE_SECONDS);
    }
  });
  const mine = { source, volume };
  const follow = () => {
    const now = (sound.currentTime - start) / seconds;
    const height = heights[Math.round(now * (heights.length - 1))] ?? null;
    curvePlace.style.display = height === null ? "none" : "";
    curvePlace.style.left = `${now * 100}%`;
    curvePlace.style.top = `${100 - height / 10}%`;
    mine.frame = requestAnimationFrame(follow);
  };
  mine.frame = requestAnimationFrame(follow);
  tone = mine;
  source.onended = () => {
    stopTone();
    ended();
  };
  source.start();
  source.stop(start + seconds + FADE_SECONDS * 2);
}

// First the tone alone, then the words, so neither is heard over the other.
function toggleGraph(element) {
  const graph = graphs.get(element);
  const isPlaying = Boolean(tone);
  quiet();
  if (isPlaying) return;
  if (!graph) {
    say(ASKING.noGraph);
    return;
  }
  useControls(element);
  drawGraph(graph);
  spoken.textContent = "";
  try {
    playTone(graph.heights, GRAPH_SECONDS / rateOf(false), () => say(graph.said[style]));
  } catch (error) {
    console.warn("The graph could not be played:", error);
    say(graph.said[style]);
  }
}
hearGraph.addEventListener("click", () => toggleGraph(current));
