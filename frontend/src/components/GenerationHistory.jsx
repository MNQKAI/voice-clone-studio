import React from 'react';
import { History, Download, Clock, Music, FileText } from 'lucide-react';

export default function GenerationHistory({ history }) {
  if (!history || history.length === 0) {
    return null;
  }

  const formatTimestamp = (isoString) => {
    try {
      const date = new Date(isoString);
      return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) +
        ' • ' +
        date.toLocaleDateString([], { month: 'short', day: 'numeric' });
    } catch {
      return isoString;
    }
  };

  return (
    <section className="bg-zinc-900/60 border border-zinc-800/80 rounded-2xl p-6 space-y-4">
      <div className="flex items-center gap-2 pb-2 border-b border-zinc-800/80">
        <History className="w-4 h-4 text-emerald-400" />
        <h3 className="font-semibold text-sm text-zinc-100">Generation History</h3>
        <span className="text-xs px-2 py-0.5 rounded-full bg-zinc-800 text-zinc-400 font-mono">
          {history.length}
        </span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 max-h-80 overflow-y-auto pr-1">
        {history.map((item) => (
          <div
            key={item.job_id}
            className="p-3.5 rounded-xl bg-zinc-950/60 border border-zinc-800/80 hover:border-zinc-700 transition flex flex-col justify-between space-y-2.5"
          >
            {/* Header: Voice Badge + Duration + Download */}
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold px-2 py-0.5 rounded-md bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                  {item.voice_name || 'Cloned Voice'}
                </span>
                <span className="text-[11px] text-zinc-500 font-mono">
                  {item.duration_sec?.toFixed(1)}s
                </span>
                {item.generation_time_sec != null && (
                  <span
                    className="text-[10px] px-1.5 py-0.5 rounded bg-zinc-900 border border-zinc-800 text-zinc-400 font-mono"
                    title={`Synthesis: ${item.synthesis_time_sec != null ? item.synthesis_time_sec.toFixed(2) : '?'}s | Stitching: ${item.stitch_time_sec != null ? item.stitch_time_sec.toFixed(2) : '?'}s`}
                  >
                    ⏱️ {item.generation_time_sec.toFixed(2)}s
                  </span>
                )}
              </div>

              <div className="flex items-center gap-2">
                <span className="text-[10px] text-zinc-500">
                  {formatTimestamp(item.created_at)}
                </span>
                <a
                  href={item.audio_url}
                  download={`synthesis_${item.job_id}.wav`}
                  title="Download WAV"
                  className="p-1 rounded-md text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 transition"
                >
                  <Download className="w-3.5 h-3.5" />
                </a>
              </div>
            </div>

            {/* Script Text */}
            <p className="text-xs text-zinc-300 line-clamp-2 leading-relaxed">
              "{item.text}"
            </p>

            {/* Audio Player */}
            <audio
              src={item.audio_url}
              controls
              className="w-full h-8 rounded-lg accent-emerald-500 mt-1"
            />
          </div>
        ))}
      </div>
    </section>
  );
}
