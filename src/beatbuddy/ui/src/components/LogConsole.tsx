"use client";

import React, { useEffect, useRef } from "react";
import { useJobStore } from "@/store/useJobStore";
import { Terminal } from "lucide-react";

const LogConsole = () => {
  const { currentJobId, logs, addLog } = useJobStore();
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!currentJobId) return;

    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${protocol}//${window.location.hostname}:8000/jobs/${currentJobId}/logs`);

    ws.onmessage = (event) => {
      addLog(event.data);
    };

    return () => ws.close();
  }, [currentJobId, addLog]);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [logs]);

  return (
    <div className="glass rounded-xl overflow-hidden flex flex-col h-64 border-[#00f2ff]/20">
      <div className="bg-white/5 p-2 px-4 flex items-center gap-2 border-b border-white/10">
        <Terminal size={14} className="text-[#00f2ff]" />
        <span className="text-[10px] uppercase tracking-tighter font-mono opacity-50">Mission Control Output</span>
      </div>
      <div ref={scrollRef} className="p-4 overflow-y-auto font-mono text-[11px] leading-relaxed space-y-1">
        {logs.length === 0 && <div className="text-white/20 animate-pulse">Waiting for uplink...</div>}
        {logs.map((log, i) => (
          <div key={i} className="text-white/80 border-l-2 border-[#00f2ff]/30 pl-2 ml-1">
            <span className="text-[#00f2ff]/40 mr-2">[{i.toString().padStart(3, "0")}]</span>
            {log}
          </div>
        ))}
      </div>
    </div>
  );
};

export default LogConsole;