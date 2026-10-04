import { setTimeout as delay } from 'node:timers/promises';

export async function readRecord({read, retryLimit = 5, retryDelayMs = 500, pause = delay}) {
  let transientFetchFailures = 0;
  while (true) {
    try {
      return await read();
    } catch (error) {
      if (error instanceof TypeError && error.message === 'fetch failed' && transientFetchFailures < retryLimit) {
        transientFetchFailures++;
        await pause(retryDelayMs);
        continue;
      }
      throw error;
    }
  }
}

export async function pollRecord({
  read,
  maxPolls,
  retryLimit = 5,
  pollDelayMs = 200,
  retryDelayMs = 500,
  pause = delay,
  pending = ['QUEUED', 'RUNNING'],
  timeoutError = 'RUN_TIMEOUT'
}) {
  let transientFetchFailures = 0;
  for (let poll = 0; poll < maxPolls; poll++) {
    let record;
    try {
      record = await read();
    } catch (error) {
      if (error instanceof TypeError && error.message === 'fetch failed' && transientFetchFailures < retryLimit) {
        transientFetchFailures++;
        await pause(retryDelayMs);
        continue;
      }
      throw error;
    }
    if (!pending.includes(record.status)) return record;
    await pause(pollDelayMs);
  }
  throw new Error(timeoutError);
}
