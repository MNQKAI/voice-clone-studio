import React, { useState, useRef, useEffect } from 'react';
import {
  Wand2,
  Gauge,
  Download,
  Play,
  Pause,
  AlertCircle,
  Loader2,
  CheckCircle,
  Volume2,
  Sparkles,
  Clock,
  Pencil,
  Check,
  X,
} from 'lucide-react';
import { generateSpeech, renameVoice } from '../api/client';

export default function TTSWorkbench({
  selectedVoice,
  onSpeechGenerated,
  onOpenCloneModal,
  onVoiceRenamed,
}) {
  const [text, setText] = useState('');
  const [speed, setSpeed] = useState(1.0);
  const [isGenerating, setIsGenerating] = useState(false);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [errorMessage, setErrorMessage] = useState(null);
  const [latestJob, setLatestJob] = useState(null);

  // Quick rename state in workbench header
  const [isEditingName, setIsEditingName] = useState(false);
  const [editNameValue, setEditNameValue] = useState('');
  const [isSavingName, setIsSavingName] = useState(false);

  const audioPlayerRef = useRef(null);
  const timerIntervalRef = useRef(null);

  // Character limit calculation
  const charCount = text.length;
  const maxChars = 5000;
  // Simple heuristic for estimated chunk count (approx ~180 chars per chunk)
  const estimatedChunks = charCount === 0 ? 0 : Math.max(1, Math.ceil(charCount / 180));

  useEffect(() => {
    return () => {
      if (timerIntervalRef.current) clearInterval(timerIntervalRef.current);
    };
  }, []);

  const handleGenerate = async (e) => {
    e.preventDefault();
    if (!selectedVoice) {
      setErrorMessage('Please select or clone a voice profile first.');
      return;
    }

    if (!text.trim()) {
      setErrorMessage('Please enter text to synthesize.');
      return;
    }

    setIsGenerating(true);
    setErrorMessage(null);
    setElapsedSeconds('0.0');

    const startTime = Date.now();
    timerIntervalRef.current = setInterval(() => {
      setElapsedSeconds(((Date.now() - startTime) / 1000).toFixed(1));
    }, 100);

    try {
      const result = await generateSpeech({
        voice_id: selectedVoice.id,
        text: text.trim(),
        speed,
      });

      setLatestJob(result);
      onSpeechGenerated(result);

      // Auto-play generated audio once loaded
      setTimeout(() => {
        if (audioPlayerRef.current) {
          audioPlayerRef.current.play().catch(() => {});
        }
      }, 200);
    } catch (err) {
      setErrorMessage(err.message || 'Speech synthesis failed.');
    } finally {
      setIsGenerating(false);
      clearInterval(timerIntervalRef.current);
    }
  };

  const handleStartRenameHeader = () => {
    if (!selectedVoice) return;
    setEditNameValue(selectedVoice.name);
    setIsEditingName(true);
  };

  const handleCancelRenameHeader = () => {
    setIsEditingName(false);
    setEditNameValue('');
  };

  const handleSaveRenameHeader = async () => {
    if (!selectedVoice) return;
    const trimmed = editNameValue.trim();
    if (!trimmed) return;
    if (trimmed === selectedVoice.name) {
      setIsEditingName(false);
      return;
    }

    setIsSavingName(true);
    try {
      const updated = await renameVoice(selectedVoice.id, trimmed);
      if (onVoiceRenamed) onVoiceRenamed(updated);
      setIsEditingName(false);
    } catch (err) {
      alert('Failed to rename voice: ' + err.message);
    } finally {
      setIsSavingName(false);
    }
  };

  return (
    <div className="flex-1 flex flex-col bg-zinc-900/60 border border-zinc-800/80 rounded-2xl overflow-hidden p-6 space-y-6">
      {/* Active Voice Header Bar */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-5 border-b border-zinc-800/80">
        <div>
          <span className="text-[11px] font-semibold text-emerald-400 tracking-wider uppercase">
            Active Voice Reference
          </span>
          {selectedVoice ? (
            <div className="flex items-center gap-2 mt-0.5">
              {isEditingName ? (
                <div className="flex items-center gap-1.5">
                  <input
                    type="text"
                    value={editNameValue}
                    onChange={(e) => setEditNameValue(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') {
                        e.preventDefault();
                        handleSaveRenameHeader();
                      } else if (e.key === 'Escape') {
                        e.preventDefault();
                        handleCancelRenameHeader();
                      }
                    }}
                    autoFocus
                    maxLength={60}
                    disabled={isSavingName}
                    className="text-base font-bold px-2 py-0.5 bg-zinc-950 border border-emerald-500/50 rounded-lg text-zinc-100 focus:outline-none focus:ring-1 focus:ring-emerald-500"
                  />
                  <button
                    type="button"
                    onClick={handleSaveRenameHeader}
                    disabled={isSavingName || !editNameValue.trim()}
                    title="Save (Enter)"
                    className="p-1 rounded-md bg-emerald-500 hover:bg-emerald-400 text-zinc-950 disabled:opacity-40 transition"
                  >
                    {isSavingName ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <Check className="w-3.5 h-3.5" />
                    )}
                  </button>
                  <button
                    type="button"
                    onClick={handleCancelRenameHeader}
                    disabled={isSavingName}
                    title="Cancel (Esc)"
                    className="p-1 rounded-md bg-zinc-800 hover:bg-zinc-700 text-zinc-400 hover:text-zinc-200 transition"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                </div>
              ) : (
                <div className="flex items-center gap-2 group">
                  <h2 className="text-lg font-bold text-zinc-100">{selectedVoice.name}</h2>
                  <button
                    type="button"
                    onClick={handleStartRenameHeader}
                    title="Rename active voice"
                    className="p-1 rounded-md text-zinc-500 hover:text-emerald-400 hover:bg-zinc-800/60 transition opacity-60 group-hover:opacity-100"
                  >
                    <Pencil className="w-3.5 h-3.5" />
                  </button>
                </div>
              )}
              <span className="text-xs px-2 py-0.5 rounded-full bg-zinc-800 text-zinc-400 font-mono">
                {selectedVoice.duration_sec?.toFixed(1)}s sample
              </span>
            </div>
          ) : (
            <p className="text-sm text-zinc-400 mt-0.5 italic">No voice selected</p>
          )}
        </div>

        {selectedVoice ? (
          <div className="text-right text-xs text-zinc-500 max-w-sm hidden md:block">
            <span className="font-medium text-zinc-400">Aligned Transcript: </span>
            <span className="italic line-clamp-1">"{selectedVoice.reference_text}"</span>
          </div>
        ) : (
          <button
            onClick={onOpenCloneModal}
            className="px-3.5 py-1.5 rounded-xl text-xs font-semibold bg-emerald-500 hover:bg-emerald-400 text-zinc-950 transition active:scale-95"
          >
            + Clone a Voice Now
          </button>
        )}
      </div>

      {/* Script Editor & Settings Form */}
      <form onSubmit={handleGenerate} className="space-y-4">
        {errorMessage && (
          <div className="flex items-start gap-2.5 p-3 rounded-lg bg-red-500/10 border border-red-500/20 text-red-400 text-xs">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{errorMessage}</span>
          </div>
        )}

        <div>
          <div className="flex items-center justify-between text-xs text-zinc-400 mb-1.5 font-medium">
            <label htmlFor="tts-script-input">Speech Script</label>
            <div className="flex items-center gap-3 text-zinc-500">
              {estimatedChunks > 0 && (
                <span>~{estimatedChunks} prosodic {estimatedChunks === 1 ? 'chunk' : 'chunks'}</span>
              )}
              <span className={charCount > maxChars ? 'text-red-400 font-semibold' : ''}>
                {charCount} / {maxChars}
              </span>
            </div>
          </div>

          <textarea
            id="tts-script-input"
            rows={6}
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Type or paste the text you want the cloned voice to speak. Long paragraphs are automatically segmented at sentence boundaries with natural breath pauses..."
            maxLength={maxChars}
            className="w-full p-4 rounded-xl bg-zinc-950 border border-zinc-800 text-sm text-zinc-100 placeholder:text-zinc-600 focus:outline-none focus:border-emerald-500/50 focus:ring-1 focus:ring-emerald-500/50 transition resize-y font-sans leading-relaxed"
          />
        </div>

        {/* Controls: Speed Slider + Generate Button */}
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-4 pt-2">
          {/* Speed Slider */}
          <div className="flex items-center gap-3 bg-zinc-950 border border-zinc-800/80 px-4 py-2 rounded-xl">
            <Gauge className="w-4 h-4 text-zinc-400" />
            <div className="flex items-center gap-2">
              <span className="text-xs font-medium text-zinc-400">Pace:</span>
              <input
                type="range"
                min="0.7"
                max="1.3"
                step="0.05"
                value={speed}
                onChange={(e) => setSpeed(parseFloat(e.target.value))}
                className="w-24 accent-emerald-500 cursor-pointer"
              />
              <span className="text-xs font-mono font-bold text-zinc-200 w-9 text-right">
                {speed.toFixed(2)}x
              </span>
            </div>
          </div>

          {/* Generate Button */}
          <button
            type="submit"
            disabled={isGenerating || !selectedVoice || !text.trim()}
            className="flex items-center justify-center gap-2 px-6 py-2.5 rounded-xl font-semibold text-xs sm:text-sm bg-gradient-to-r from-emerald-500 to-teal-400 hover:from-emerald-400 hover:to-teal-300 text-zinc-950 transition shadow-lg shadow-emerald-500/20 disabled:opacity-40 disabled:cursor-not-allowed active:scale-98"
          >
            {isGenerating ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>
                  Synthesizing & Stitching ({elapsedSeconds}s)...
                </span>
              </>
            ) : (
              <>
                <Wand2 className="w-4 h-4" />
                <span>Generate Cloned Speech</span>
              </>
            )}
          </button>
        </div>
      </form>

      {/* Featured Output Player */}
      {latestJob && (
        <div className="mt-4 p-5 rounded-xl bg-gradient-to-br from-zinc-950 to-zinc-900 border border-emerald-500/30 shadow-xl space-y-3 animate-in fade-in duration-300">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-emerald-400" />
              <span className="text-xs font-bold text-zinc-200 uppercase tracking-wider">
                Synthesis Complete
              </span>
              <span className="text-xs text-zinc-500 font-mono">
                • {latestJob.duration_sec?.toFixed(2)}s master • {latestJob.chunks_count} chunks
              </span>
            </div>

            <a
              href={latestJob.audio_url}
              download={`synthesis_${latestJob.job_id}.wav`}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-500 hover:bg-emerald-400 text-zinc-950 transition active:scale-95 shadow-md shadow-emerald-500/20"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Download WAV</span>
            </a>
          </div>

          <p className="text-xs text-zinc-400 italic line-clamp-2 bg-zinc-950/60 p-2.5 rounded-lg border border-zinc-800/60">
            "{latestJob.text}"
          </p>

          <audio
            ref={audioPlayerRef}
            src={latestJob.audio_url}
            controls
            className="w-full h-10 rounded-lg accent-emerald-500"
          />

          {latestJob.generation_time_sec != null && (
            <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-zinc-800/80 text-xs">
              <span className="flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 font-mono font-semibold">
                <Clock className="w-3.5 h-3.5 text-emerald-400" />
                Total: {latestJob.generation_time_sec.toFixed(2)}s
              </span>
              {latestJob.synthesis_time_sec != null && (
                <span className="px-2.5 py-1 rounded-lg bg-zinc-950 border border-zinc-800 text-zinc-300 font-mono text-[11px]">
                  Synthesized: <span className="text-emerald-400 font-semibold">{latestJob.synthesis_time_sec.toFixed(2)}s</span>
                </span>
              )}
              {latestJob.stitch_time_sec != null && (
                <span className="px-2.5 py-1 rounded-lg bg-zinc-950 border border-zinc-800 text-zinc-300 font-mono text-[11px]">
                  Stitched: <span className="text-teal-400 font-semibold">{latestJob.stitch_time_sec.toFixed(2)}s</span>
                </span>
              )}
              {latestJob.duration_sec && latestJob.generation_time_sec > 0 && (
                <span className="text-[11px] text-zinc-500 font-mono">
                  ({(latestJob.duration_sec / latestJob.generation_time_sec).toFixed(1)}x real-time speed)
                </span>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
