import { create } from 'zustand';

type JobStatus = 'idle' | 'running' | 'completed' | 'failed';

interface JobState {
  currentJobId: string | null;
  status: JobStatus;
  progress: number;
  stages: Record<string, string>;
  logs: string[];
  setJob: (id: string) => void;
  updateStatus: (status: JobStatus, progress: number) => void;
  updateStages: (stages: Record<string, string>) => void;
  addLog: (log: string) => void;
  reset: () => void;
}

export const useJobStore = create<JobState>((set) => ({
  currentJobId: null,
  status: 'idle',
  progress: 0,
  stages: {},
  logs: [],
  setJob: (id) => set({ currentJobId: id, status: 'running' }),
  updateStatus: (status, progress) => set({ status, progress }),
  updateStages: (stages) => set({ stages }),
  addLog: (log) => set((state) => ({ logs: [...state.logs.slice(-100), log] })),
  reset: () => set({ currentJobId: null, status: 'idle', progress: 0, stages: {}, logs: [] }),
}));
