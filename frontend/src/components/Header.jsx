import React from 'react';
import { Mic2, Cpu, Sparkles, Plus, Activity } from 'lucide-react';

export default function Header({ health, onOpenCloneModal }) {
  const getDeviceBadge = () => {
    if (!health) return null;
    const device = health.device?.toUpperCase() || 'CPU';
    const isCuda = device.includes('CUDA');

    return (
      <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-zinc-900 border border-zinc-800 text-zinc-300">
        <Cpu className={`w-3.5 h-3.5 ${isCuda ? 'text-emerald-400' : 'text-blue-400'}`} />
        <span>{device}</span>
        <span className="text-zinc-600">|</span>
        <span className="text-zinc-400 capitalize">{health.tts_backend || 'F5'}</span>
      </div>
    );
  };

  return (
    <header className="border-b border-zinc-800/80 bg-zinc-950/80 backdrop-blur sticky top-0 z-40">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        {/* Logo & Title */}
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-emerald-600 to-teal-400 flex items-center justify-center shadow-lg shadow-emerald-500/20">
            <Mic2 className="w-5 h-5 text-zinc-950 stroke-[2.5]" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="font-semibold text-zinc-100 tracking-tight text-base sm:text-lg">
                Voice Clone Studio
              </h1>
              <span className="text-[10px] uppercase font-bold tracking-wider px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                Zero-Shot
              </span>
            </div>
            <p className="text-xs text-zinc-500 hidden sm:block">
              Flow-Matching Neural TTS & Reference Acoustic Alignment
            </p>
          </div>
        </div>

        {/* Right Actions: Hardware Status + Clone Button */}
        <div className="flex items-center gap-3">
          {getDeviceBadge()}

          <button
            onClick={onOpenCloneModal}
            className="flex items-center gap-2 px-3.5 py-1.5 rounded-lg text-xs sm:text-sm font-medium bg-emerald-500 hover:bg-emerald-400 text-zinc-950 transition-all shadow-md shadow-emerald-500/20 active:scale-95"
          >
            <Plus className="w-4 h-4 stroke-[2.5]" />
            <span>Clone Voice</span>
          </button>
        </div>
      </div>
    </header>
  );
}
