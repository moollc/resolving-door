const ppro = require("premierepro");
const {endpoint, secret} = require("./connection.json");

const VERSION = "2.0.0";
const TICKS_PER_SECOND = 254016000000;
const CLIP = ppro.Constants.TrackItemType.CLIP;
let connection;

function showStatus(message) {
  const target = document.getElementById("status");
  if (target) target.textContent = message;
}
function need(condition, message) { if (!condition) throw new Error(message); }

// ---------- time: everything is snapped to whole sequence frames ----------
function makeClock(timebase, zeroTicks, dropFrame) {
  const tpf = Number(timebase);
  const fps = TICKS_PER_SECOND / tpf;
  const nominal = Math.round(fps);
  const drop = nominal % 30 === 0 && Math.abs(fps - nominal) > 0.001 ? nominal / 15 : 0;
  const zero = Math.round(Number(zeroTicks) / tpf);
  const pad = (n) => String(n).padStart(2, "0");
  const clock = {
    fps, dropFrame: Boolean(dropFrame && drop),
    frame: (ticks) => Math.round(Number(ticks) / tpf),
    tick: (frame) => ppro.TickTime.createWithTicks(String(BigInt(frame) * BigInt(timebase))),
    format(frame) {
      let n = frame + zero;
      const sign = n < 0 ? "-" : "";
      n = Math.abs(n);
      if (clock.dropFrame) {
        const perMin = nominal * 60 - drop, per10 = perMin * 10 + drop;
        const tens = Math.floor(n / per10), rest = n % per10;
        n += drop * 9 * tens + (rest >= drop ? drop * Math.floor((rest - drop) / perMin) : 0);
      }
      const s = Math.floor(n / nominal);
      return sign + [Math.floor(s / 3600), Math.floor(s / 60) % 60, s % 60].map(pad).join(":") +
        (clock.dropFrame ? ";" : ":") + pad(n % nominal);
    },
    // "HH:MM:SS:FF" (sequence timecode), "120f" (frames), or a number (seconds)
    parse(value, isDuration) {
      if (typeof value === "number" && Number.isFinite(value)) return Math.round(value * fps);
      const text = String(value).trim();
      if (/^-?\d+f$/.test(text)) return parseInt(text, 10);
      const m = text.match(/^(\d+):(\d{2}):(\d{2})[:;](\d{2})$/);
      need(m, `Bad time ${JSON.stringify(value)}. Use "HH:MM:SS:FF", "120f", or seconds as a number.`);
      const [h, min, s, f] = m.slice(1).map(Number);
      need(min < 60 && s < 60 && f < nominal, `Time out of range: ${text}`);
      let n = (h * 3600 + min * 60 + s) * nominal + f;
      if (clock.dropFrame) {
        const total = h * 60 + min;
        n -= drop * (total - Math.floor(total / 10));
      }
      return isDuration ? n : n - zero;
    }
  };
  return clock;
}
async function clockFor(sequence) {
  const display = await sequence.getSequenceVideoTimeDisplayFormat();
  const type = display && display.type;
  // FPS_29_97 is Premiere's 29.97 drop-frame display; 102 is the same format as stored in the project file.
  const isDrop = type === 102 || type === (ppro.Constants.VideoDisplayFormatType || {}).FPS_29_97;
  return makeClock(await sequence.getTimebase(), (await sequence.getZeroPoint()).ticks, isDrop);
}

// ---------- lookup ----------
async function openProjects() {
  const found = [];
  for (const id of await ppro.ProjectUtils.getProjectViewIds()) {
    const project = await ppro.ProjectUtils.getProjectFromViewId(id);
    if (project && !found.some((p) => p.path === project.path)) found.push(project);
  }
  const active = await ppro.Project.getActiveProject();
  if (active && !found.some((p) => p.path === active.path)) found.push(active);
  return found;
}
async function findProject(ref, required) {
  if (!ref) {
    need(!required, "Name the project: writes need \"project\" and \"sequence\".");
    const active = await ppro.Project.getActiveProject();
    need(active, "No project is open.");
    return active;
  }
  const hits = (await openProjects()).filter((p) => p.path === ref || p.name === ref);
  need(hits.length === 1, hits.length ? `Several open projects match ${ref}; use the full path.` : `Project is not open: ${ref}`);
  return hits[0];
}
async function findSequence(project, ref, required) {
  if (!ref) {
    need(!required, "Name the sequence: writes need \"project\" and \"sequence\".");
    const active = await project.getActiveSequence();
    need(active, "No active sequence.");
    return active;
  }
  const hits = (await project.getSequences()).filter((s) => s.guid.toString() === ref || s.name === ref);
  need(hits.length === 1, hits.length ? `Several sequences are named ${ref}; use the guid.` : `No sequence ${ref}`);
  return hits[0];
}
async function walkItems(project) {
  const out = [];
  const visit = async (folder, path) => {
    for (const item of await folder.getItems()) {
      const here = path ? `${path}/${item.name}` : item.name;
      const asFolder = ppro.FolderItem.cast(item);
      const isBin = item.type === ppro.ProjectItem.TYPE_BIN && asFolder;
      out.push({item, path: here, bin: Boolean(isBin)});
      if (isBin) await visit(asFolder, here);
    }
  };
  await visit(await project.getRootItem(), "");
  return out;
}
async function findItem(project, ref, items) {
  const list = items || await walkItems(project);
  const hits = list.filter((e) => e.path === ref || e.item.name === ref || e.item.getId() === ref);
  need(hits.length === 1, hits.length ? `Several project items match ${ref}; use the bin path or id.` : `No project item ${ref}`);
  return hits[0].item;
}

// ---------- timeline snapshot ----------
async function readTracks(sequence, clock, only) {
  const tracks = [];
  for (const [letter, count, get] of [
    ["V", await sequence.getVideoTrackCount(), (i) => sequence.getVideoTrack(i)],
    ["A", await sequence.getAudioTrackCount(), (i) => sequence.getAudioTrack(i)]
  ]) {
    for (let i = 0; i < count; i += 1) {
      const id = `${letter}${i + 1}`;
      if (only && !only.includes(id)) continue;
      const track = await get(i);
      const clips = await Promise.all(track.getTrackItems(CLIP, false).map(async (item) => {
        const [name, start, end, inPoint, outPoint, disabled, speed] = await Promise.all([
          item.getName(), item.getStartTime(), item.getEndTime(), item.getInPoint(), item.getOutPoint(),
          item.isDisabled(), item.getSpeed()]);
        return {item, track: id, name, start: clock.frame(start.ticks), end: clock.frame(end.ticks),
          inSec: inPoint.seconds, outSec: outPoint.seconds, disabled: Boolean(disabled), speed};
      }));
      // Clips stored out of time order play until the project is reopened, then render black.
      const misordered = clips.some((x, i) => i > 0 && x.start < clips[i - 1].start);
      clips.sort((a, b) => a.start - b.start);
      const overlap = clips.some((x, i) => i > 0 && x.start < clips[i - 1].end);
      // Premiere 26.3 returns transitions as null entries: they can be counted but not located.
      const transitions = track.getTrackItems(ppro.Constants.TrackItemType.TRANSITION, false).length;
      tracks.push({id, name: track.name, muted: await track.isMuted(), track, clips, transitions, fault: misordered ? "clips stored out of order" : overlap ? "overlapping clips" : null});
    }
  }
  return tracks;
}
function describe(clip, clock) {
  const out = {track: clip.track, name: clip.name, start: clock.format(clip.start), end: clock.format(clip.end),
    frames: clip.end - clip.start, sourceIn: Number(clip.inSec.toFixed(4)), sourceOut: Number(clip.outSec.toFixed(4))};
  if (clip.disabled) out.disabled = true;
  if (clip.speed !== 1) out.speed = clip.speed;
  return out;
}
function diffTracks(before, after, clock) {
  const bag = (tracks) => {
    const map = new Map();
    for (const t of tracks) for (const c of t.clips) {
      const line = JSON.stringify(describe(c, clock));
      map.set(line, (map.get(line) || 0) + 1);
    }
    return map;
  };
  const a = bag(before), b = bag(after), removed = [], added = [];
  for (const [k, n] of a) for (let i = b.get(k) || 0; i < n; i += 1) removed.push(JSON.parse(k));
  for (const [k, n] of b) for (let i = a.get(k) || 0; i < n; i += 1) added.push(JSON.parse(k));
  const cap = (list) => list.length > 60 ? [...list.slice(0, 60), `… ${list.length - 60} more`] : list;
  const out = {changed: removed.length + added.length > 0, before: cap(removed), after: cap(added)};
  for (const t of after) {
    if (t.fault && !(before.find((x) => x.id === t.id) || {}).fault) out.fault = `${t.id}: ${t.fault}. UNDO THIS EDIT in Premiere.`;
    const was = (before.find((x) => x.id === t.id) || {transitions: 0}).transitions;
    if (was !== t.transitions) {
      out.changed = true;
      (out.transitions = out.transitions || {})[t.id] = `${was} -> ${t.transitions}`;
      if (t.transitions < was) out.warning = `This edit removed ${was - t.transitions} transition(s) on ${t.id}.`;
    }
  }
  return out;
}
function pickClip(tracks, clock, ref) {
  need(ref && ref.track && ref.at !== undefined, "A clip is {\"track\":\"V2\",\"at\":\"HH:MM:SS:FF\"}, optionally with \"name\".");
  const track = tracks.find((t) => t.id === String(ref.track).toUpperCase());
  need(track, `No track ${ref.track}`);
  const frame = clock.parse(ref.at);
  const clip = track.clips.find((c) => c.start <= frame && frame < c.end);
  need(clip, `No clip on ${track.id} at ${clock.format(frame)}`);
  need(!ref.name || ref.name === clip.name, `Clip on ${track.id} at ${clock.format(frame)} is ${clip.name}, not ${ref.name}`);
  return clip;
}
function trackIndex(id, letter) {
  const m = String(id).toUpperCase().match(/^([VA])(\d+)$/);
  need(m && m[1] === letter && Number(m[2]) > 0, `Expected a ${letter} track such as ${letter}1, got ${id}`);
  return Number(m[2]) - 1;
}

function transact(project, label, build) {
  let ok = false, failure;
  project.lockedAccess(() => {
    ok = project.executeTransaction((compound) => {
      try { build((action) => need(action && compound.addAction(action) !== false, "Premiere refused an action")); }
      catch (error) { failure = error; throw error; }
    }, label);
  });
  if (failure) throw failure;
  need(ok, `Premiere did not commit: ${label}`);
}
function withSelection(items, use) {
  ppro.TrackItemSelection.createEmptySelection((selection) => {
    for (const item of items) selection.addItem(item, true);
    use(selection);
  });
}
async function clearStage(project, sequence, clock, tracks, from, label) {
  const staged = (await readTracks(sequence, clock, tracks.map((t) => String(t).toUpperCase()))).flatMap((t) => t.clips).filter((x) => x.start >= from);
  if (staged.length) transact(project, label, (add) => withSelection(staged.map((x) => x.item), (selection) =>
    add(ppro.SequenceEditor.getEditor(sequence).createRemoveItemsAction(selection, false, ppro.Constants.MediaType.ANY, false))));
}
function effectValue(value) {
  if (Array.isArray(value)) {
    need(value.length === 2, "Point values are [x, y]");
    return ppro.PointF(value[0], value[1]);
  }
  return value;
}
async function readParam(param) {
  if (param.isTimeVarying()) return {keyframes: param.getKeyframeListAsTickTimes().length};
  const start = await param.getStartValue();
  const raw = start && start.value && typeof start.value === "object" && "value" in start.value ? start.value.value : start && start.value;
  if (raw === undefined || raw === null) { // template text and colors only answer here
    try {
      const key = param.getKeyframePtr(ppro.TickTime.TIME_ZERO);
      let now = key && key.value;
      if (now && typeof now === "object" && "value" in now) now = now.value;
      if (now && typeof now === "object" && "red" in now) return {red: now.red, green: now.green, blue: now.blue, alpha: now.alpha};
      return now === undefined ? "(not readable through the API)" : now;
    } catch (error) { return "(not readable through the API)"; }
  }
  return raw && typeof raw === "object" && "x" in raw ? [raw.x, raw.y] : raw;
}
async function findParam(clip, effect, name) {
  const chain = await clip.item.getComponentChain();
  const seen = [];
  for (let i = 0; i < chain.getComponentCount(); i += 1) {
    const component = chain.getComponentAtIndex(i);
    const title = await component.getDisplayName();
    seen.push(title);
    if (title !== effect && await component.getMatchName() !== effect) continue;
    const params = [];
    for (let p = 0; p < component.getParamCount(); p += 1) {
      const param = component.getParam(p);
      if (param.displayName === name) return param;
      params.push(param.displayName);
    }
    throw new Error(`${effect} has no parameter ${name}. It has: ${params.filter(Boolean).join(", ")}`);
  }
  throw new Error(`${clip.name} has no effect ${effect}. It has: ${seen.join(", ")}`);
}

// Each builder resolves its references first, then returns a synchronous function that adds actions.
const OPS = {
  async insert(op, c) { return placeItem(op, c, true); },
  async overwrite(op, c) { return placeItem(op, c, false); },
  async remove(op, c) {
    const clips = (op.clips || [op.clip]).map(c.pick);
    clips.forEach((x) => c.planned.set(x, null));
    return (add) => withSelection(clips.map((x) => x.item), (selection) =>
      add(c.editor.createRemoveItemsAction(selection, Boolean(op.ripple), ppro.Constants.MediaType.ANY, false)));
  },
  async trim(op, c) {
    const clip = c.pick(op.clip);
    need(op.start !== undefined || op.end !== undefined, "trim needs start and/or end");
    const start = op.start === undefined ? clip.start : c.clock.parse(op.start);
    const end = op.end === undefined ? clip.end : c.clock.parse(op.end);
    need(start < end, "trim would leave an empty clip");
    const setStart = (add) => add(clip.item.createSetStartAction(c.clock.tick(start)));
    const setEnd = (add) => add(clip.item.createSetEndAction(c.clock.tick(end)));
    c.planned.set(clip, {start, end});
    const step = (add) => { if (start > clip.start) setStart(add); if (end < clip.end) setEnd(add); };
    step.grow = (add) => { if (start < clip.start) setStart(add); if (end > clip.end) setEnd(add); };
    return step;
  },
  async move(op, c) {
    const clip = c.pick(op.clip), to = c.clock.parse(op.to), end = to + clip.end - clip.start;
    need(to >= 0, "Cannot move before the start of the sequence");
    // createMoveAction does not reorder the track, so it is only safe inside the gap around the clip.
    const [left, right] = [Math.min(to, clip.start), Math.max(end, clip.end)];
    const blocked = c.tracks.find((t) => t.id === clip.track).clips.some((x) => x !== clip && x.start < right && x.end > left);
    need(!blocked, `Moving ${clip.name} would pass or cover another clip on ${clip.track}. Use the relocate command for that.`);
    c.planned.set(clip, {start: to, end});
    return (add) => add(clip.item.createMoveAction(c.clock.tick(to - clip.start)));
  },
  async copy(op, c) {
    const clip = c.pick(op.clip), to = c.clock.parse(op.to);
    const letter = clip.track[0];
    const shift = op.toTrack ? trackIndex(op.toTrack, letter) - trackIndex(clip.track, letter) : 0;
    return (add) => add(c.editor.createCloneTrackItemAction(clip.item, c.clock.tick(to - clip.start),
      letter === "V" ? shift : 0, letter === "A" ? shift : 0, letter === "V", Boolean(op.insert)));
  },
  async enable(op, c) {
    const clips = (op.clips || [op.clip]).map(c.pick);
    return (add) => clips.forEach((x) => add(x.item.createSetDisabledAction(op.enabled === false)));
  },
  async rename(op, c) {
    const clip = c.pick(op.clip);
    need(op.name, "rename needs name");
    return (add) => add(clip.item.createSetNameAction(op.name));
  },
  async transition(op, c) {
    const clip = c.pick(op.clip);
    need(clip.track[0] === "V", "Premiere's API only adds video transitions");
    const known = await ppro.TransitionFactory.getVideoTransitionMatchNames();
    const name = op.name || "AE.ADBE Cross Dissolve New";
    need(known.includes(name), `Unknown transition ${name}. Use the "catalog" command.`);
    const options = new ppro.AddTransitionOptions();
    options.setApplyToStart(op.edge === "start");
    options.setDuration(c.clock.tick(c.clock.parse(op.duration === undefined ? 1 : op.duration, true)));
    if (op.singleSided !== undefined) options.setForceSingleSided(Boolean(op.singleSided));
    const transition = await ppro.TransitionFactory.createVideoTransition(name);
    return (add) => add(clip.item.createAddVideoTransitionAction(transition, options));
  },
  async effect(op, c) {
    const clip = c.pick(op.clip);
    const component = clip.track[0] === "V"
      ? await ppro.VideoFilterFactory.createComponent(op.name)
      : await ppro.AudioFilterFactory.createComponentByDisplayName(op.name, clip.item);
    need(component, `Unknown effect ${op.name}. Use the "catalog" command.`);
    const chain = await clip.item.getComponentChain(), from = chain.getComponentCount();
    c.checks.push(async () => ({clip: op.clip, effect: op.name, from: `${from} effects`,
      to: `${(await clip.item.getComponentChain()).getComponentCount()} effects`}));
    return (add) => add(chain.createAppendComponentAction(component));
  },
  async set(op, c) {
    const param = await findParam(c.pick(op.clip), op.effect, op.param);
    need(!param.isTimeVarying(), `${op.effect} > ${op.param} is keyframed; not overwriting its keyframes.`);
    const from = await readParam(param);
    c.checks.push(async () => ({clip: op.clip, effect: op.effect, param: op.param, from, to: await readParam(param)}));
    return (add) => add(param.createSetValueAction(param.createKeyframe(effectValue(op.value)), true));
  },
  async marker(op, c) {
    const at = c.clock.parse(op.at), length = op.duration === undefined ? 0 : c.clock.parse(op.duration, true);
    const type = ppro.Marker[`MARKER_TYPE_${String(op.type || "comment").toUpperCase()}`];
    need(type, `Unknown marker type ${op.type}`);
    return (add) => add(c.markers.createAddMarkerAction(op.name || "", type, c.clock.tick(at), c.clock.tick(length), op.comments || ""));
  },
  async removeMarker(op, c) {
    const at = c.clock.parse(op.at);
    const hits = c.markers.getMarkers().filter((m) => c.clock.frame(m.getStart().ticks) === at && (!op.name || m.getName() === op.name));
    need(hits.length === 1, `${hits.length} markers match at ${c.clock.format(at)}`);
    return (add) => add(c.markers.createRemoveMarkerAction(hits[0]));
  }
};
async function placeItem(op, c, isInsert) {
  const item = await findItem(c.project, op.item, c.items || (c.items = await walkItems(c.project)));
  const at = c.clock.parse(op.at);
  // video:false or audio:false leaves that half out
  const half = op.video === false ? "A" : op.audio === false ? "V" : null;
  need(!(op.video === false && op.audio === false), "Nothing to place");
  need(!half || !isInsert, "Video-only or audio-only placement works with overwrite, not insert");
  const video = trackIndex(op.video || "V1", "V"), audio = trackIndex(op.audio || "A1", "A");
  // Premiere has no "none" track (-1 overwrites track 1), so a half is staged past the end, copied into place, then unstaged.
  if (half) need(half === "V" ? video < c.counts.V : audio < c.counts.A, "That track does not exist yet");
  const step = half ? (add) => add(c.editor.createOverwriteItemAction(item, c.clock.tick(c.stage), video, audio)) : (add) => add(isInsert
    ? c.editor.createInsertProjectItemAction(item, c.clock.tick(at), video, audio, false)
    : c.editor.createOverwriteItemAction(item, c.clock.tick(at), video, audio));
  if (op.in !== undefined || op.out !== undefined) {
    need(op.in !== undefined && op.out !== undefined, "Source ranges need both in and out");
    const from = c.clock.parse(op.in, true), to = c.clock.parse(op.out, true);
    need(from < to, "Source in must be before out");
    const clip = ppro.ClipProjectItem.cast(item), any = ppro.Constants.MediaType.ANY;
    const [oldIn, oldOut, media] = [await clip.getInPoint(any), await clip.getOutPoint(any), await clip.getMedia()];
    const wasFull = oldIn.ticksNumber === 0 && media && Math.abs(oldOut.seconds - media.duration.seconds) < 0.05;
    step.setRange = (add) => add(clip.createSetInOutPointsAction(c.clock.tick(from), c.clock.tick(to)));
    step.restore = (add) => add(wasFull ? clip.createClearInOutPointsAction() : clip.createSetInOutPointsAction(oldIn, oldOut));
  }
  if (half) step.unstage = async () => {
    const staged = (await readTracks(c.sequence, c.clock)).flatMap((t) => t.clips).filter((x) => x.start >= c.stage);
    const keep = staged.filter((x) => x.track[0] === half);
    need(keep.length === 1, `Expected one staged ${half} clip, found ${keep.length}`);
    transact(c.project, c.label, (add) => add(c.editor.createCloneTrackItemAction(keep[0].item, c.clock.tick(at - keep[0].start), 0, 0, half === "V", false)));
    transact(c.project, c.label, (add) => withSelection(staged.map((x) => x.item), (selection) =>
      add(c.editor.createRemoveItemsAction(selection, false, ppro.Constants.MediaType.ANY, false))));
    return 2;
  };
  return step;
}
async function context(params, required) {
  const project = await findProject(params.project, required);
  const sequence = await findSequence(project, params.sequence, required);
  return {project, sequence, clock: await clockFor(sequence)};
}
function readMarkers(markers, clock) {
  return markers.getMarkers().map((m) => ({at: clock.format(clock.frame(m.getStart().ticks)), name: m.getName(),
    comments: m.getComments(), type: m.getType(), frames: clock.frame(m.getDuration().ticks)}));
}

const METHODS = {
  async status() {
    const project = await ppro.Project.getActiveProject();
    const info = {bridge: VERSION, project: null, sequence: null, openProjects: (await openProjects()).map((p) => p.path)};
    if (!project) return info;
    info.project = {name: project.name, path: project.path};
    const sequence = await project.getActiveSequence();
    if (!sequence) return info;
    const clock = await clockFor(sequence);
    info.sequence = {name: sequence.name, guid: sequence.guid.toString(), timebase: await sequence.getTimebase(),
      fps: Number(clock.fps.toFixed(3)), dropFrame: clock.dropFrame,
      playhead: clock.format(clock.frame((await sequence.getPlayerPosition()).ticks)),
      end: clock.format(clock.frame((await sequence.getEndTime()).ticks)),
      tracks: {video: await sequence.getVideoTrackCount(), audio: await sequence.getAudioTrackCount(), captions: await sequence.getCaptionTrackCount()}};
    return info;
  },
  async sequences(params) {
    const project = await findProject(params.project);
    return (await project.getSequences()).map((s) => ({name: s.name, guid: s.guid.toString()}));
  },
  async items(params) {
    const project = await findProject(params.project);
    const match = String(params.match || "").toLowerCase();
    return (await walkItems(project)).filter((e) => e.path.toLowerCase().includes(match))
      .map((e) => ({path: e.path, id: e.item.getId(), ...(e.bin ? {bin: true} : {})}));
  },
  async timeline(params) {
    const {project, sequence, clock} = await context(params);
    const only = params.tracks && params.tracks.map((t) => String(t).toUpperCase());
    const from = params.from === undefined ? -Infinity : clock.parse(params.from);
    const to = params.to === undefined ? Infinity : clock.parse(params.to);
    const tracks = await readTracks(sequence, clock, only);
    return {project: project.path, sequence: sequence.name, tracks: tracks.map((t) => {
      const clips = t.clips.filter((x) => x.end > from && x.start < to).map((x) => describe(x, clock));
      const out = {id: t.id, name: t.name, muted: t.muted, count: t.clips.length, clips};
      if (t.transitions) out.transitions = t.transitions;
      if (t.fault) out.fault = t.fault;
      return out;
    })};
  },
  async selection(params) {
    const {sequence, clock} = await context(params);
    const selected = await (await sequence.getSelection()).getTrackItems();
    const keys = await Promise.all(selected.map(async (i) => [await i.getName(), clock.frame((await i.getStartTime()).ticks), await i.getTrackIndex()].join("|")));
    const out = [];
    for (const t of await readTracks(sequence, clock)) for (const x of t.clips) {
      if (keys.includes([x.name, x.start, Number(t.id.slice(1)) - 1].join("|")) && await x.item.getIsSelected()) out.push(describe(x, clock));
    }
    return out;
  },
  async markers(params) {
    const {sequence, clock} = await context(params);
    return readMarkers(await ppro.Markers.getMarkers(sequence), clock);
  },
  async effects(params) {
    const {sequence, clock} = await context(params);
    const clip = pickClip(await readTracks(sequence, clock), clock, params.clip);
    const chain = await clip.item.getComponentChain(), out = [];
    for (let i = 0; i < chain.getComponentCount(); i += 1) {
      const component = chain.getComponentAtIndex(i), values = {};
      for (let p = 0; p < component.getParamCount(); p += 1) {
        const param = component.getParam(p);
        if (!param.displayName) continue;
        try { values[param.displayName] = await readParam(param);
        } catch (error) { values[param.displayName] = `unreadable: ${error}`; }
      }
      out.push({name: await component.getDisplayName(), matchName: await component.getMatchName(), params: values});
    }
    return {clip: describe(clip, clock), effects: out};
  },
  async catalog(params) {
    const match = String(params.match || "").toLowerCase(), hit = (n) => n.toLowerCase().includes(match);
    return {videoTransitions: (await ppro.TransitionFactory.getVideoTransitionMatchNames()).filter(hit),
      videoEffects: (await ppro.VideoFilterFactory.getMatchNames()).filter(hit),
      audioEffects: (await ppro.AudioFilterFactory.getDisplayNames()).filter(hit)};
  },
  async playhead(params) {
    const {sequence, clock} = await context(params);
    if (params.to !== undefined) await sequence.setPlayerPosition(clock.tick(clock.parse(params.to)));
    return {playhead: clock.format(clock.frame((await sequence.getPlayerPosition()).ticks))};
  },
  async frame(params) {
    const {sequence, clock} = await context(params);
    need(params.folder && params.file, "frame needs folder and file");
    const at = params.at === undefined ? clock.frame((await sequence.getPlayerPosition()).ticks) : clock.parse(params.at);
    const size = await sequence.getFrameSize();
    const scale = Math.min(1, (params.width || size.width) / size.width);
    const ok = await ppro.Exporter.exportSequenceFrame(sequence, clock.tick(at), params.file, params.folder,
      Math.round(size.width * scale), Math.round(size.height * scale));
    return {ok, at: clock.format(at), file: `${params.folder}/${params.file}`};
  },
  async edit(params) {
    need(Array.isArray(params.ops) && params.ops.length, "edit needs a list of ops");
    const {project, sequence, clock} = await context(params, true);
    const before = await readTracks(sequence, clock);
    const markers = await ppro.Markers.getMarkers(sequence);
    const label = params.label || "Agent edit";
    const c = {project, sequence, clock, markers, label, tracks: before, planned: new Map(), checks: [],
      counts: {V: await sequence.getVideoTrackCount(), A: await sequence.getAudioTrackCount()},
      stage: clock.frame((await sequence.getEndTime()).ticks) + Math.round(clock.fps * 60) +
        params.ops.reduce((most, op) => Math.max(most, op.at === undefined ? 0 : clock.parse(op.at)), 0),
      editor: ppro.SequenceEditor.getEditor(sequence), pick: (ref) => pickClip(before, clock, ref)};
    const steps = [];
    for (const [i, op] of params.ops.entries()) {
      need(Object.prototype.hasOwnProperty.call(OPS, op.op), `Op ${i + 1}: unknown op ${op.op}. Known: ${Object.keys(OPS).join(", ")}, or the split command.`);
      try { steps.push(await OPS[op.op](op, c)); }
      catch (error) { throw new Error(`Op ${i + 1} (${op.op}): ${error.message || error}. Nothing was changed.`); }
    }
    const retimed = params.ops.some((op) => op.op === "trim" || op.op === "move");
    need(!retimed || !params.ops.some((op) => ["insert", "overwrite", "copy"].includes(op.op) || (op.op === "remove" && op.ripple)),
      "Trim and move cannot share an edit with insert, overwrite, copy or ripple remove. Nothing was changed.");
    if (retimed) for (const t of before) {
      const planned = t.clips.map((x) => ({x, at: c.planned.has(x) ? c.planned.get(x) : x})).filter((e) => e.at).sort((a, b) => a.at.start - b.at.start);
      planned.forEach((e, i) => need(i === 0 || e.at.start >= planned[i - 1].at.end,
        `That would overlap ${planned[Math.max(0, i - 1)].x.name} and ${e.x.name} on ${t.id} at ${clock.format(e.at.start)}. Nothing was changed.`));
    }
    const ranged = steps.some((step) => step.setRange || step.unstage);
    need(!ranged || params.ops.every((op) => ["insert", "overwrite", "marker"].includes(op.op)),
      "Source ranges and video-only/audio-only placement can only be combined with other insert, overwrite and marker ops. Nothing was changed.");
    if (params.dryRun) return {dryRun: true, project: project.path, sequence: sequence.name, ops: params.ops.length,
      clips: params.ops.flatMap((op) => op.clips || (op.clip ? [op.clip] : [])).map((ref) => describe(c.pick(ref), clock))};
    const markersBefore = JSON.stringify(readMarkers(markers, clock));
    let undoSteps = 1;
    if (!ranged) transact(project, label, (add) => { steps.forEach((step) => step(add)); steps.forEach((step) => step.grow && step.grow(add)); });
    else {
      // Premiere captures a clip's source range when the placing action is created, so each range must be committed first.
      undoSteps = 0;
      let pending = [];
      const flush = () => { if (pending.length) { const run = pending; pending = []; undoSteps += 1; transact(project, label, (add) => run.forEach((f) => f(add))); } };
      try {
        for (const step of steps) {
          if (step.setRange) { pending.push(step.setRange); flush(); }
          pending.push(step);
          if (step.restore) pending.push(step.restore);
          if (step.unstage) { flush(); undoSteps += await step.unstage(); }
        }
        flush();
      } catch (error) { throw new Error(`${error.message || error}. Stopped part-way: undo ${undoSteps} step(s) in Premiere to revert.`); }
    }
    const result = {...diffTracks(before, await readTracks(sequence, clock), clock), undoSteps};
    if (c.checks.length) {
      result.settings = await Promise.all(c.checks.map((check) => check()));
      if (result.settings.some((x) => JSON.stringify(x.from) !== JSON.stringify(x.to))) result.changed = true;
    }
    const now = readMarkers(await ppro.Markers.getMarkers(sequence), clock);
    if (JSON.stringify(now) !== markersBefore) { result.changed = true; result.markers = now; }
    return result;
  },
  // Premiere has no razor call: copy past the end, trim both halves, copy the right half back, clear the staging copy.
  async split(params) {
    const {project, sequence, clock} = await context(params, true);
    const editor = ppro.SequenceEditor.getEditor(sequence);
    const before = await readTracks(sequence, clock);
    const at = clock.parse(params.at);
    need(Array.isArray(params.tracks) && params.tracks.length, "split needs tracks, e.g. [\"V1\",\"A1\"]");
    const clips = params.tracks.map((track) => pickClip(before, clock, {track, at: `${at}f`}));
    for (const x of clips) {
      need(x.start < at, `${x.track} already has a cut at ${clock.format(at)}`);
      need(x.speed === 1, `${x.name} on ${x.track} is speed-changed; split it by hand.`);
    }
    if (params.dryRun) return {dryRun: true, at: clock.format(at), clips: clips.map((x) => describe(x, clock))};
    const shift = clock.frame((await sequence.getEndTime()).ticks) + Math.round(clock.fps * 60);
    const label = params.label || "Agent split";
    transact(project, `${label} 1/4`, (add) => clips.forEach((x) =>
      add(editor.createCloneTrackItemAction(x.item, clock.tick(shift), 0, 0, x.track[0] === "V", false))));
    const middle = await readTracks(sequence, clock, params.tracks.map((t) => t.toUpperCase()));
    const copies = clips.map((x) => middle.find((t) => t.id === x.track).clips.find((y) => y.start === x.start + shift));
    need(copies.every(Boolean), "Split stopped after step 1: undo once in Premiere.");
    transact(project, `${label} 2/4`, (add) => clips.forEach((x, i) => {
      add(copies[i].item.createSetStartAction(clock.tick(at + shift)));
      add(x.item.createSetEndAction(clock.tick(at)));
    }));
    transact(project, `${label} 3/4`, (add) => copies.forEach((x) =>
      add(editor.createCloneTrackItemAction(x.item, clock.tick(-shift), 0, 0, x.track[0] === "V", false))));
    await clearStage(project, sequence, clock, params.tracks, shift, `${label} 4/4`);
    return {...diffTracks(before, await readTracks(sequence, clock), clock), undoSteps: 4};
  },
  // Move past or over other clips (overwrites what it lands on), optionally to another track of the same kind.
  async relocate(params) {
    const {project, sequence, clock} = await context(params, true);
    const editor = ppro.SequenceEditor.getEditor(sequence), before = await readTracks(sequence, clock);
    const clip = pickClip(before, clock, params.clip), to = clock.parse(params.to), letter = clip.track[0];
    need(to >= 0, "Cannot move before the start of the sequence");
    const target = params.toTrack ? trackIndex(params.toTrack, letter) : trackIndex(clip.track, letter);
    const delta = target - trackIndex(clip.track, letter);
    need(before.some((t) => t.id === `${letter}${target + 1}`), `No track ${params.toTrack}`);
    if (params.dryRun) return {dryRun: true, clip: describe(clip, clock), to: clock.format(to), track: `${letter}${target + 1}`};
    const stage = Math.max(clock.frame((await sequence.getEndTime()).ticks), to + clip.end - clip.start) + Math.round(clock.fps * 60);
    const label = params.label || "Agent move";
    transact(project, `${label} 1/4`, (add) => add(editor.createCloneTrackItemAction(clip.item, clock.tick(stage - clip.start), 0, 0, letter === "V", false)));
    transact(project, `${label} 2/4`, (add) => withSelection([clip.item], (selection) =>
      add(editor.createRemoveItemsAction(selection, false, ppro.Constants.MediaType.ANY, false))));
    const staged = (await readTracks(sequence, clock, [clip.track]))[0].clips.find((x) => x.start === stage);
    need(staged, "Move stopped after step 2: undo twice in Premiere.");
    transact(project, `${label} 3/4`, (add) => add(editor.createCloneTrackItemAction(staged.item, clock.tick(to - stage),
      letter === "V" ? delta : 0, letter === "A" ? delta : 0, letter === "V", false)));
    await clearStage(project, sequence, clock, [clip.track], stage, `${label} 4/4`);
    return {...diffTracks(before, await readTracks(sequence, clock), clock), undoSteps: 4};
  },
  // Places a Motion Graphics template; overwrites whatever is at that spot on the track.
  async placeMogrt(params) {
    const {project, sequence, clock} = await context(params, true);
    need(params.path && params.at !== undefined, "placeMogrt needs path and at");
    const before = await readTracks(sequence, clock), at = clock.tick(clock.parse(params.at));
    const video = trackIndex(params.video || "V1", "V"), audio = trackIndex(params.audio || "A1", "A");
    need(video < await sequence.getVideoTrackCount(), "That video track does not exist yet");
    let placed;
    project.lockedAccess(() => { placed = ppro.SequenceEditor.getEditor(sequence).insertMogrtFromPath(params.path, at, video, audio); });
    need(placed && placed.length, "Premiere did not place the template");
    return diffTracks(before, await readTracks(sequence, clock), clock);
  },
  async import(params) {
    const project = await findProject(params.project, true);
    need(Array.isArray(params.files) && params.files.length, "import needs files");
    const bin = params.bin ? await findItem(project, params.bin) : ppro.ProjectItem.cast(await project.getRootItem());
    const had = new Set((await walkItems(project)).map((e) => e.item.getId()));
    const ok = await project.importFiles(params.files, true, bin, false);
    return {ok, added: (await walkItems(project)).filter((e) => !had.has(e.item.getId())).map((e) => e.path)};
  },
  async duplicateSequence(params) {
    const {project, sequence} = await context(params, true);
    const had = new Set((await project.getSequences()).map((s) => s.guid.toString()));
    transact(project, "Agent duplicate sequence", (add) => add(sequence.createCloneAction()));
    const copy = (await project.getSequences()).find((s) => !had.has(s.guid.toString()));
    need(copy, "Premiere did not create the copy");
    if (params.name) {
      const item = await copy.getProjectItem();
      transact(project, "Agent rename sequence", (add) => add(item.createSetNameAction(params.name)));
    }
    const fresh = (await project.getSequences()).find((s) => s.guid.toString() === copy.guid.toString());
    return {name: fresh.name, guid: fresh.guid.toString()};
  },
  async createSequence(params) {
    const project = await findProject(params.project, true);
    need(params.name && Array.isArray(params.items) && params.items.length, "createSequence needs name and items");
    const items = await walkItems(project), clips = [];
    for (const ref of params.items) clips.push(ppro.ClipProjectItem.cast(await findItem(project, ref, items)));
    const sequence = await project.createSequenceFromMedia(params.name, clips);
    need(sequence, "Premiere did not create the sequence");
    return {name: sequence.name, guid: sequence.guid.toString()};
  },
  async openSequence(params) {
    const {project, sequence} = await context(params, true);
    return {ok: await project.openSequence(sequence)};
  },
  async save(params) {
    const project = await findProject(params.project, true);
    return {ok: await project.save(), path: project.path};
  },
  async createProject(params) {
    need(params.path && params.path.endsWith(".prproj"), "createProject needs a .prproj path");
    const project = await ppro.Project.createProject(params.path);
    need(project, "Premiere did not create the project");
    return {name: project.name, path: project.path};
  },
  async openProject(params) {
    const project = await ppro.Project.open(params.path);
    need(project, "Premiere did not open the project");
    return {name: project.name, path: project.path};
  },
  async closeProject(params) {
    const project = await findProject(params.project, true);
    need(await project.save(), "Could not save, so the project was left open");
    return {ok: await project.close()};
  },
  async exportSequence(params) {
    const {sequence} = await context(params, true);
    need(params.file && params.preset, "exportSequence needs file and preset (.epr path)");
    const type = params.queue === false ? ppro.Constants.ExportType.IMMEDIATELY : ppro.Constants.ExportType.QUEUE_TO_AME;
    return {ok: await ppro.EncoderManager.getManager().exportSequence(sequence, type, params.file, params.preset, true)};
  }
};

let queue = Promise.resolve();
async function handle(socket, request) {
  const reply = (body) => socket.send(JSON.stringify({type: "result", id: request.id, ...body}));
  try {
    need(Object.prototype.hasOwnProperty.call(METHODS, request.method), `Unsupported command ${request.method}`);
    const result = await METHODS[request.method](request.params || {});
    reply({result});
  } catch (error) {
    reply({error: String((error && error.message) || error)});
  }
}

function connect() {
  if (connection) connection.close();
  showStatus("Connecting…");
  try {
    const socket = new WebSocket(endpoint);
    connection = socket;
    socket.onopen = () => socket.send(JSON.stringify({type: "hello", role: "premiere", secret}));
    socket.onmessage = (event) => {
      const request = JSON.parse(event.data);
      if (request.type === "ready") showStatus(`Connected to Premiere through UXP (bridge ${VERSION}).`);
      else if (request.type === "request") queue = queue.then(() => handle(socket, request));
    };
    socket.onerror = (event) => {
      if (connection === socket) showStatus("Connection error " + (event.message || ""));
    };
    socket.onclose = (event) => {
      if (connection === socket) showStatus("Disconnected (" + event.code + "). Use Reconnect.");
    };
  } catch (error) {
    showStatus(String(error));
  }
}

document.addEventListener("DOMContentLoaded", () => {
  document.getElementById("reconnect").addEventListener("click", connect);
  connect();
});
