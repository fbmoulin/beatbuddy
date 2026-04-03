"use client";

import React from "react";
import { useJobStore } from "@/store/useJobStore";
import { motion } from "framer-motion";
import { CheckCircle2, Activity, Clock, AlertCircle } from "lucide-react";

const STAGES = [
  "audio_ingest", "source_separation", "drum_transcription",
  "midi_quantizer", "drumset_mapper", "structure_segmenter",
  "openai_advisor", "bb_export_assistant", "evaluator"
];

const PipelineMap = () => {
  const { stages } = useJobStore();

  const getStatusIcon = (status: string) => {
    switch (status) {
      case "success": return <CheckCircle2 className="text-[#00ff88]" size={16} />;
      case "skipped": return <CheckCircle2 className="text-[#00f2ff] opacity-50" size={16} />;
      case "running": return <Activity className="text-[#ffaa00] animate-pulse" size={16} />;
      case "failed": return <AlertCircle className="text-[#ff3344]" size={16} />;
      default: return <Clock className="text-white/20" size={16} />;
    }
  };

  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-4 p-4">
      {STAGES.map((stage, idx) => {
        const status = stages[stage] || "pending";
        return (
          <motion.div
            key={stage}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: idx * 0.05 }}
            className={`glass p-4 rounded-xl flex items-center justify-between transition-all duration-500`}
          >
            <div className="flex flex-col">
              <span className="text-[10px] uppercase tracking-widest text-white/40 mb-1">
                Stage {idx + 1}
              </span>
              <span className="font-mono text-sm font-bold">
                {stage.replace(/_/g, " ").toUpperCase()}
              </span>
            </div>
            {getStatusIcon(status)}
          </motion.div>
        );
      })}
    </div>
  );
};

export default PipelineMap;