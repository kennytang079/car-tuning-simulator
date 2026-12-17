export const DRIVER_COLORS = {YOU: "--race-you", ANT: "--race-ant", VER: "--race-ver", HAM: "--race-ham"};

export function replayAt(entrant, elapsed) {
  const trace = entrant.replay;
  if (!trace?.length) return null;
  let low = 0;
  let high = trace.length - 1;
  if (elapsed >= trace[high][0]) low = high;
  while (high - low > 1) {
    const mid = Math.floor((low + high) / 2);
    if (trace[mid][0] > elapsed) high = mid;
    else low = mid;
  }
  const [start, position, speed, grip, state, compound] = trace[low];
  const [end, nextPosition, nextSpeed, nextGrip] = trace[high];
  const blend = end > start ? Math.max(0, Math.min(1, (elapsed - start) / (end - start))) : 0;
  const progress = position + blend * (nextPosition - position);
  return {
    progress,
    fraction: ((progress % 1) + 1) % 1,
    speed: speed + blend * (nextSpeed - speed),
    grip: grip + blend * (nextGrip - grip),
    state,
    compound
  };
}
