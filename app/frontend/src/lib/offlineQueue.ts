import Dexie, { type Table } from "dexie";

export interface CachedIndicator {
  id: number;
  code: string;
  name: string;
  unit: string;
  disaggregations: string[];
}

export interface QueuedRecord {
  client_uuid: string;
  /** Id of the person who entered it. Records saved before this field existed have none. */
  owner?: number;
  indicator: number;
  indicator_code: string;
  period_year: number;
  period_quarter: number | null;
  dimension: string;
  category: string;
  value: string;
  status: "pending" | "error";
  error?: string;
}

class SpimisDatabase extends Dexie {
  queuedRecords!: Table<QueuedRecord, string>;
  cachedIndicators!: Table<CachedIndicator, number>;

  constructor() {
    super("SpimisCollectDatabase");
    this.version(1).stores({
      queuedRecords: "client_uuid, indicator, status",
      cachedIndicators: "id"
    });
  }
}

const db = new SpimisDatabase();

/** Fired on window when the queue changes, so the menu can update its count. */
export const QUEUE_CHANGED = "spimis-queue-changed";
const changed = () => window.dispatchEvent(new Event(QUEUE_CHANGED));

/*
 * A record is sent under the account of whoever is signed in, so on a shared
 * device each person only sees and sends their own.
 */
const isMine = (owner: number) => (r: QueuedRecord) => r.owner === undefined || r.owner === owner;

export const queue = {
  list: async (owner: number): Promise<QueuedRecord[]> => {
    if (typeof window === "undefined") return [];
    return await db.queuedRecords.filter(isMine(owner)).toArray();
  },
  /** How many records other people left on this device. */
  countOthers: async (owner: number): Promise<number> => {
    if (typeof window === "undefined") return 0;
    const mine = isMine(owner);
    return await db.queuedRecords.filter((r) => !mine(r)).count();
  },
  add: async (
    owner: number,
    record: Omit<QueuedRecord, "client_uuid" | "status" | "owner">,
  ): Promise<void> => {
    await db.queuedRecords.add({
      ...record,
      owner,
      client_uuid: crypto.randomUUID(),
      status: "pending",
    });
    changed();
  },
  remove: async (clientUuid: string): Promise<void> => {
    await db.queuedRecords.delete(clientUuid);
    changed();
  },
  update: async (clientUuid: string, patch: Partial<QueuedRecord>): Promise<void> => {
    await db.queuedRecords.update(clientUuid, patch);
  },
};

export async function cacheIndicators(indicators: CachedIndicator[]): Promise<void> {
  await db.transaction("rw", db.cachedIndicators, async () => {
    await db.cachedIndicators.clear();
    await db.cachedIndicators.bulkAdd(indicators);
  });
}

export async function clearCachedIndicators(): Promise<void> {
  await db.cachedIndicators.clear();
}

export async function getCachedIndicators(): Promise<CachedIndicator[]> {
  if (typeof window === "undefined") return [];
  return await db.cachedIndicators.toArray();
}
