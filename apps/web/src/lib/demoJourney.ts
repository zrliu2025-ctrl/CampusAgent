export type DormJourneyStatus =
  | "WAITING_INPUT"
  | "WAITING_INTENT_CONFIRM"
  | "WAITING_MATCH"
  | "NEGOTIATING"
  | "ACTION_REQUIRED"
  | "CONFIRMING"
  | "REMATCH_REQUIRED"
  | "SCHOOL_REVIEW"
  | "COMPLETED";

export interface CompetitionDemoJourney {
  started: boolean;
  workspaceVisited: boolean;
  certificateGenerated: boolean;
  dormStatus: DormJourneyStatus;
  roomCreated: boolean;
  updatedAt: string | null;
}

export const COMPETITION_DEMO_STORAGE_KEY = "campusagent:competition-demo-v1";
export const DORM_REQUIRED_TASK_STORAGE_KEY = "campusagent:dorm-required-task";

export const DEFAULT_COMPETITION_DEMO: CompetitionDemoJourney = {
  started: false,
  workspaceVisited: false,
  certificateGenerated: false,
  dormStatus: "WAITING_INPUT",
  roomCreated: false,
  updatedAt: null,
};

function isDormStatus(value: unknown): value is DormJourneyStatus {
  return [
    "WAITING_INPUT",
    "WAITING_INTENT_CONFIRM",
    "WAITING_MATCH",
    "NEGOTIATING",
    "ACTION_REQUIRED",
    "CONFIRMING",
    "REMATCH_REQUIRED",
    "SCHOOL_REVIEW",
    "COMPLETED",
  ].includes(String(value));
}

export function readCompetitionDemo(): CompetitionDemoJourney {
  if (typeof window === "undefined") return DEFAULT_COMPETITION_DEMO;
  try {
    const stored = JSON.parse(window.localStorage.getItem(COMPETITION_DEMO_STORAGE_KEY) || "null") as Partial<CompetitionDemoJourney> | null;
    const dormStored = JSON.parse(window.localStorage.getItem(DORM_REQUIRED_TASK_STORAGE_KEY) || "null") as { status?: unknown } | null;
    const dormStatus = isDormStatus(dormStored?.status)
      ? dormStored.status
      : isDormStatus(stored?.dormStatus)
        ? stored.dormStatus
        : DEFAULT_COMPETITION_DEMO.dormStatus;
    return {
      ...DEFAULT_COMPETITION_DEMO,
      ...stored,
      dormStatus,
      roomCreated: Boolean(stored?.roomCreated || dormStatus === "COMPLETED"),
    };
  } catch {
    return DEFAULT_COMPETITION_DEMO;
  }
}

export function updateCompetitionDemo(
  patch: Partial<CompetitionDemoJourney>,
): CompetitionDemoJourney {
  if (typeof window === "undefined") return { ...DEFAULT_COMPETITION_DEMO, ...patch };
  const next = {
    ...readCompetitionDemo(),
    ...patch,
    started: patch.started ?? true,
    updatedAt: new Date().toISOString(),
  };
  window.localStorage.setItem(COMPETITION_DEMO_STORAGE_KEY, JSON.stringify(next));
  window.dispatchEvent(new CustomEvent("campusagent:competition-demo-change", { detail: next }));
  return next;
}

export function resetCompetitionDemo(): CompetitionDemoJourney {
  if (typeof window !== "undefined") {
    window.localStorage.removeItem(COMPETITION_DEMO_STORAGE_KEY);
    window.localStorage.removeItem(DORM_REQUIRED_TASK_STORAGE_KEY);
    window.dispatchEvent(new CustomEvent("campusagent:competition-demo-change", { detail: DEFAULT_COMPETITION_DEMO }));
  }
  return DEFAULT_COMPETITION_DEMO;
}

export function competitionDemoProgress(state: CompetitionDemoJourney): number {
  if (state.roomCreated || state.dormStatus === "COMPLETED") return 5;
  if (["SCHOOL_REVIEW", "CONFIRMING"].includes(state.dormStatus)) return 4;
  if (["ACTION_REQUIRED", "NEGOTIATING", "WAITING_MATCH", "WAITING_INTENT_CONFIRM"].includes(state.dormStatus)) return 3;
  if (state.certificateGenerated) return 2;
  if (state.workspaceVisited) return 1;
  return 0;
}
