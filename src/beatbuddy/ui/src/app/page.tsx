"use client";

import { useEffect, useState } from "react";
import PipelineMap from "@/components/PipelineMap";
import LogConsole from "@/components/LogConsole";
import { api, JobSummary } from "@/services/api";
import { useJobStore } from "@/store/useJobStore";
import { Upload, Plus, History, Settings, Loader2, Wifi, WifiOff } from "lucide-react";

export default function Dashboard() {
  const { currentJobId, status, progress, isApiOnline, setJob, updateStatus, updateStages, setApiStatus } = useJobStore();
  const [recentJobs, setRecentJobs] = useState<JobSummary[]>([]);
  const [isUploading, setIsUploading] = useState(false);

  const checkHealth = async () => {
    try {
      await api.health();
      setApiStatus(true);
    } catch {
      setApiStatus(false);
    }
  };

  const fetchRecent = async () => {
    try {
      const jobs = await api.listJobs();
      setRecentJobs(jobs);
    } catch {
      setRecentJobs([]);
    }
  };

  useEffect(() => {
    checkHealth();
    const h = setInterval(checkHealth, 5000);
    return () => clearInterval(h);
  }, []);

  useEffect(() => {
    fetchRecent();
  }, [currentJobId, isApiOnline]);

  useEffect(() => {
    if (status !== "running" || !currentJobId || !isApiOnline) return;

    const interval = setInterval(async () => {
      try {
        const data = await api.getJobStatus(currentJobId);
        updateStatus(data.status, data.progress_pct);
        updateStages(data.stages);
        if (data.status !== "running") {
          clearInterval(interval);
          fetchRecent();
        }
      } catch (e) {
        clearInterval(interval);
      }
    }, 2000);

    return () => clearInterval(interval);
  }, [currentJobId, status, isApiOnline, updateStatus, updateStages]);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !isApiOnline) return;

    setIsUploading(true);
    try {
      const res = await api.createJob(file, {
        humanize: true,
        exportMode: "opb",
      });
      setJob(res.job_id);
    } catch {
      alert("Upload failed");
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <main className="min-h-screen p-8 max-w-7xl mx-auto space-y-8">
      <header className="flex justify-between items-end border-b border-white/10 pb-6">
        <div className="flex items-center gap-6">
          <div>
            <h1 className="text-4xl font-black tracking-tighter italic text-white shadow-2xl">BEATBUDDY <span className="text-[#00f2ff]">V3</span></h1>
            <p className="text-[10px] uppercase tracking-[0.3em] text-white/40 mt-1">SOTA Mission Control Center</p>
          </div>
          <div className={`flex items-center gap-2 px-3 py-1 rounded-full border ${isApiOnline ? "border-[#00ff88]/20 bg-[#00ff88]/5 text-[#00ff88]" : "border-[#ff3344]/20 bg-[#ff3344]/5 text-[#ff3344]"} transition-all duration-1000`}>
            {isApiOnline ? <Wifi size={12} className="animate-pulse" /> : <WifiOff size={12} />}
            <span className="text-[10px] font-bold uppercase tracking-widest">{isApiOnline ? "Uplink Active" : "Link Severed"}</span>
          </div>
        </div>
        <div className="flex gap-4">
          <button className="glass p-3 rounded-full hover:bg-white/10 transition-colors"><Settings size={18} /></button>
          <label className={`bg-[#00f2ff] text-black p-3 px-6 rounded-full font-bold flex items-center gap-2 hover:scale-105 transition-transform cursor-pointer ${!isApiOnline || isUploading ? "opacity-50 grayscale cursor-not-allowed" : ""}`}>
            {isUploading ? <Loader2 className="animate-spin" size={18} /> : <Plus size={18} />}
            {isUploading ? "UPLOADING..." : "NEW MISSION"}
            <input type="file" className="hidden" onChange={handleUpload} disabled={isUploading || !isApiOnline} />
          </label>
        </div>
      </header>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          <section className="glass rounded-3xl p-6 relative overflow-hidden">
            <div className="flex justify-between items-center mb-8">
              <h2 className="text-xs uppercase tracking-widest text-[#00f2ff] font-bold">Active Pipeline Status</h2>
              <div className="flex gap-2 items-center">
                <span className="text-[10px] text-white/40 font-mono">PROGRESS: {progress}%</span>
                <div className="w-32 h-1 bg-white/5 rounded-full overflow-hidden">
                  <div className="h-full bg-[#00f2ff] glow-blue transition-all duration-1000" style={{ width: `${progress}%` }}></div>
                </div>
              </div>
            </div>
            <PipelineMap />
          </section>

          <LogConsole />
        </div>

        <div className="space-y-6">
          <section className="glass rounded-3xl p-6 space-y-4">
            <h3 className="text-xs uppercase tracking-widest text-white/40 font-bold flex items-center gap-2"><History size={14} /> Mission Logs</h3>
            <div className="space-y-3">
              {recentJobs.map(job => (
                <div key={job.id} onClick={() => isApiOnline && setJob(job.id)} className="p-4 bg-white/5 rounded-2xl border border-white/5 hover:bg-white/10 transition-colors cursor-pointer group">
                  <div className="text-xs font-mono font-bold group-hover:text-[#00f2ff]">{job.input.toUpperCase()}</div>
                  <div className="text-[9px] text-white/30 uppercase mt-1">{job.id}</div>
                </div>
              ))}
              {recentJobs.length === 0 && <div className="text-center p-8 text-white/10 text-[10px] uppercase tracking-widest">No historical data</div>}
            </div>
          </section>

          <label className={`glass rounded-3xl p-8 flex flex-col items-center justify-center border-dashed border-2 border-white/10 hover:border-[#00f2ff]/40 transition-colors cursor-pointer group h-48 ${!isApiOnline ? "opacity-50 grayscale" : ""}`}>
            <Upload size={32} className="text-white/20 group-hover:text-[#00f2ff] group-hover:scale-110 transition-all" />
            <span className="text-[10px] uppercase tracking-widest text-white/40 mt-4 group-hover:text-white">Deploy Audio Sample</span>
            <input type="file" className="hidden" onChange={handleUpload} disabled={isUploading || !isApiOnline} />
          </label>
        </div>
      </div>
    </main>
  );
}
