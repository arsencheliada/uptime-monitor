import { create } from "zustand";
import { api, type Incident, type Monitor, type MonitorDetail, type NewMonitor, type Summary } from "./api";

type Store = {
  monitors: Monitor[];
  summary: Summary | null;
  incidents: Incident[];
  selectedId: number | null;
  detail: MonitorDetail | null;
  error: string | null;
  refresh: () => Promise<void>;
  select: (id: number | null) => Promise<void>;
  add: (data: NewMonitor) => Promise<boolean>;
  toggle: (m: Monitor) => Promise<boolean>;
  remove: (id: number) => Promise<boolean>;
  checkNow: (id: number) => Promise<void>;
  clearError: () => void;
};

export const useStore = create<Store>((set, get) => {
  const run = async (action: () => Promise<unknown>) => {
    try {
      await action();
      set({ error: null });
      await get().refresh();
      return true;
    } catch (e) {
      set({ error: e instanceof Error ? e.message : "Something went wrong." });
      return false;
    }
  };

  return {
    monitors: [],
    summary: null,
    incidents: [],
    selectedId: null,
    detail: null,
    error: null,

    refresh: async () => {
      const id = get().selectedId;
      const [monitors, summary, incidents, detail] = await Promise.all([
        api.monitors(), api.summary(), api.incidents(), id ? api.monitor(id) : Promise.resolve(null),
      ]);
      set({ monitors, summary, incidents, detail });
    },
    select: async (id) => {
      set({ selectedId: id, detail: id ? await api.monitor(id) : null });
    },
    add: (data) => run(() => api.create(data)),
    toggle: (m) => run(() => api.update(m.id, { active: !m.active })),
    remove: (id) => run(async () => {
      await api.remove(id);
      set({ selectedId: null, detail: null });
    }),
    checkNow: async (id) => {
      await run(() => api.checkNow(id));
      // The worker needs a moment; refresh again shortly to show the result.
      setTimeout(() => get().refresh(), 2000);
    },
    clearError: () => set({ error: null }),
  };
});
