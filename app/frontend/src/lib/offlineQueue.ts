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

export const queue = {
  list: async (): Promise<QueuedRecord[]> => {
    if (typeof window === "undefined") return [];
    return await db.queuedRecords.toArray();
  },
  add: async (record: Omit<QueuedRecord, "client_uuid" | "status">): Promise<QueuedRecord> => {
    const item: QueuedRecord = {
      ...record,
      client_uuid: crypto.randomUUID(),
      status: "pending",
    };
    if (typeof window !== "undefined") {
      await db.queuedRecords.add(item);
    }
    return item;
  },
  remove: async (clientUuid: string): Promise<void> => {
    if (typeof window !== "undefined") {
      await db.queuedRecords.delete(clientUuid);
    }
  },
  update: async (clientUuid: string, patch: Partial<QueuedRecord>): Promise<void> => {
    if (typeof window !== "undefined") {
      await db.queuedRecords.update(clientUuid, patch);
    }
  },
};

export async function cacheIndicators(indicators: CachedIndicator[]): Promise<void> {
  if (typeof window !== "undefined") {
    await db.cachedIndicators.clear();
    await db.cachedIndicators.bulkAdd(indicators);
  }
}

export async function getCachedIndicators(): Promise<CachedIndicator[]> {
  if (typeof window === "undefined") return [];
  return await db.cachedIndicators.toArray();
}
