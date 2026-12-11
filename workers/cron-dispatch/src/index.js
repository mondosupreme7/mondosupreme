// Starts the time-sensitive paper-trading workflows on time.
// GitHub's own `schedule:` can start 5-30 minutes late; Cloudflare cron triggers do not.
// Paper trading only. This Worker never touches market data, keys, or orders: it only
// asks GitHub to run workflows that already exist on main.

const REPO = "mondosupreme7/mondosupreme";
const REF = "main";

// New York wall-clock slots (HHMM, 24h). Weekdays only; the workflows themselves
// handle NYSE holidays and early closes and exit 0 when nothing is due.
const JOBS = [
  {
    // Premarket plan (window 8:50-9:25 and 9:36-9:55), opening range and intraday
    // replay, early-close review (1:05-1:45), full-session review (4:05-4:45).
    workflow: "day-trade.yml",
    inputs: { step: "auto" },
    slots: [
      "0905", "0915", "0940", "0950", "1000", "1030", "1100", "1130", "1200",
      "1255", "1310", "1330", "1400", "1500", "1530", "1555", "1610", "1630",
    ],
  },
  {
    // Light quote refresh, 9:35 then every half hour to the close. respect_hours keeps
    // the script's own 9:30-16:05 ET check, so a stray run outside it does nothing.
    workflow: "stock-quote-refresh.yml",
    inputs: { respect_hours: "true" },
    slots: [
      "0935", "1000", "1030", "1100", "1130", "1200", "1230", "1300", "1330",
      "1400", "1430", "1500", "1530", "1600",
    ],
  },
  {
    // Paper-book settlement. The script settles only at or after 4:30 p.m. ET.
    workflow: "paper-settlement.yml",
    inputs: {},
    slots: ["1635"],
  },
];

const NY = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  weekday: "short",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

// "Mon", "0935" for a UTC millisecond timestamp. Handles EST/EDT by itself.
export function newYorkClock(ms) {
  const parts = Object.fromEntries(NY.formatToParts(new Date(ms)).map((p) => [p.type, p.value]));
  return { day: parts.weekday, hhmm: parts.hour + parts.minute };
}

// Which jobs are due at this scheduled time. Pure, so it is testable.
export function dueJobs(ms, jobs = JOBS) {
  const { day, hhmm } = newYorkClock(ms);
  // Trading week is Monday through Friday. Saturday and Sunday dispatch nothing.
  if (day === "Sat" || day === "Sun") return [];
  return jobs.filter((job) => job.slots.includes(hhmm));
}

async function dispatch(job, token) {
  const url = `https://api.github.com/repos/${REPO}/actions/workflows/${job.workflow}/dispatches`;
  const init = {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "mondosupreme-cron-dispatch",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ ref: REF, inputs: job.inputs }),
  };
  let status = 0;
  for (let attempt = 0; attempt < 2; attempt++) {
    try {
      status = (await fetch(url, init)).status;
    } catch {
      status = 0;
    }
    if (status === 204 || (status >= 400 && status < 500)) break; // done, or not retryable
  }
  // Log the workflow and the status code only. Never the token, headers, or body.
  console.log(`dispatch ${job.workflow} -> ${status}`);
  return status;
}

export default {
  async scheduled(controller, env) {
    const due = dueJobs(controller.scheduledTime);
    if (!due.length) return;
    if (!env.GH_DISPATCH_TOKEN) {
      console.log("GH_DISPATCH_TOKEN is not set");
      return;
    }
    await Promise.all(due.map((job) => dispatch(job, env.GH_DISPATCH_TOKEN)));
  },
};
