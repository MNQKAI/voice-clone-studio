import React, { useState, useRef } from 'react';
import {
  Users,
  Play,
  Pause,
  Trash2,
  CheckCircle2,
  Volume2,
  Plus,
  Clock,
  FileText,
  Pencil,
  Check,
  X,
  Loader2,
} from 'lucide-react';
import { deleteVoice, renameVoice } from '../api/client';

export default function VoiceLibrarySidebar({
  voices,
  selectedVoiceId,
  onSelectVoice,
  onVoiceDeleted,
  onVoiceRenamed,
  onOpenCloneModal,
}) {
  const [playingVoiceId, setPlayingVoiceId] = useState(null);
  const [editingVoiceId, setEditingVoiceId] = useState(null);
  const [editingName, setEditingName] = useState('');
  const [isRenaming, setIsRenaming] = useState(false);
  const audioRef = useRef(new Audio());

  const handleStartRename = (e, voice) => {
    e.stopPropagation();
    setEditingVoiceId(voice.id);
    setEditingName(voice.name);
  };

  const handleCancelRename = (e) => {
    if (e) e.stopPropagation();
    setEditingVoiceId(null);
    setEditingName('');
  };

  const handleSaveRename = async (e, voiceId) => {
    if (e) e.stopPropagation();
    const trimmed = editingName.trim();
    if (!trimmed) {
      alert('Voice name cannot be empty.');
      return;
    }
    const currentVoice = voices.find((v) => v.id === voiceId);
    if (currentVoice && currentVoice.name === trimmed) {
      setEditingVoiceId(null);
      return;
    }

    setIsRenaming(true);
    try {
      const updated = await renameVoice(voiceId, trimmed);
      if (onVoiceRenamed) {
        onVoiceRenamed(updated);
      }
      setEditingVoiceId(null);
      setEditingName('');
    } catch (err) {
      alert('Failed to rename voice: ' + err.message);
    } finally {
      setIsRenaming(false);
    }
  };

  const handleKeyDown = (e, voiceId) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      handleSaveRename(e, voiceId);
    } else if (e.key === 'Escape') {
      e.preventDefault();
      handleCancelRename(e);
    }
  };

  const handleTogglePlay = (e, voice) => {
    e.stopPropagation();
    const audio = audioRef.current;

    if (playingVoiceId === voice.id) {
      audio.pause();
      setPlayingVoiceId(null);
    } else {
      audio.pause();
      audio.src = voice.sample_url;
      audio.play().catch((err) => console.error('Audio playback error:', err));
      setPlayingVoiceId(voice.id);

      audio.onended = () => {
        setPlayingVoiceId(null);
      };
    }
  };

  const handleDelete = async (e, voiceId) => {
    e.stopPropagation();
    if (confirm('Are you sure you want to delete this cloned voice profile?')) {
      if (playingVoiceId === voiceId) {
        audioRef.current.pause();
        setPlayingVoiceId(null);
      }
      try {
        await deleteVoice(voiceId);
        onVoiceDeleted(voiceId);
      } catch (err) {
        alert('Failed to delete voice: ' + err.message);
      }
    }
  };

  return (
    <aside className="w-full lg:w-80 shrink-0 bg-zinc-900/60 border border-zinc-800/80 rounded-2xl flex flex-col overflow-hidden h-[calc(100vh-6rem)]">
      {/* Sidebar Header */}
      <div className="p-4 border-b border-zinc-800/80 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Users className="w-4 h-4 text-emerald-400" />
          <h2 className="font-semibold text-sm text-zinc-100">Voice Library</h2>
          <span className="text-xs px-2 py-0.5 rounded-full bg-zinc-800 text-zinc-400 font-mono">
            {voices.length}
          </span>
        </div>

        <button
          onClick={onOpenCloneModal}
          title="Clone new voice"
          className="p-1.5 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-zinc-300 hover:text-zinc-100 transition"
        >
          <Plus className="w-4 h-4" />
        </button>
      </div>

      {/* Voice List */}
      <div className="flex-1 overflow-y-auto p-3 space-y-2">
        {voices.length === 0 ? (
          <div className="py-12 px-4 text-center">
            <Volume2 className="w-8 h-8 text-zinc-600 mx-auto mb-2" />
            <p className="text-xs text-zinc-400 font-medium">No voice profiles yet</p>
            <p className="text-[11px] text-zinc-600 mt-1 mb-4">
              Upload a voice memo or record with your microphone to create your first zero-shot voice clone.
            </p>
            <button
              onClick={onOpenCloneModal}
              className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 hover:bg-emerald-500/20 transition"
            >
              + Clone Voice
            </button>
          </div>
        ) : (
          voices.map((voice) => {
            const isSelected = voice.id === selectedVoiceId;
            const isPlaying = voice.id === playingVoiceId;
            const isEditing = voice.id === editingVoiceId;

            return (
              <div
                key={voice.id}
                onClick={() => !isEditing && onSelectVoice(voice)}
                className={`group relative p-3 rounded-xl border transition ${
                  isEditing
                    ? 'bg-zinc-900 border-emerald-500/50 ring-1 ring-emerald-500/20'
                    : isSelected
                    ? 'bg-emerald-500/10 border-emerald-500/40 shadow-sm cursor-pointer'
                    : 'bg-zinc-950/40 hover:bg-zinc-800/50 border-zinc-800/80 hover:border-zinc-700 cursor-pointer'
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex-1 min-w-0">
                    {isEditing ? (
                      <div className="flex items-center gap-1.5" onClick={(e) => e.stopPropagation()}>
                        <input
                          type="text"
                          value={editingName}
                          onChange={(e) => setEditingName(e.target.value)}
                          onKeyDown={(e) => handleKeyDown(e, voice.id)}
                          autoFocus
                          maxLength={60}
                          placeholder="Voice name"
                          disabled={isRenaming}
                          className="w-full text-xs font-semibold px-2 py-1 bg-zinc-950 border border-emerald-500/50 rounded-lg text-zinc-100 focus:outline-none focus:ring-1 focus:ring-emerald-500"
                        />
                        <button
                          onClick={(e) => handleSaveRename(e, voice.id)}
                          disabled={isRenaming || !editingName.trim()}
                          title="Save new name (Enter)"
                          className="p-1 rounded-md bg-emerald-500 hover:bg-emerald-400 text-zinc-950 disabled:opacity-40 transition shrink-0"
                        >
                          {isRenaming ? (
                            <Loader2 className="w-3.5 h-3.5 animate-spin" />
                          ) : (
                            <Check className="w-3.5 h-3.5" />
                          )}
                        </button>
                        <button
                          onClick={handleCancelRename}
                          disabled={isRenaming}
                          title="Cancel (Esc)"
                          className="p-1 rounded-md bg-zinc-800 hover:bg-zinc-700 text-zinc-400 hover:text-zinc-200 transition shrink-0"
                        >
                          <X className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    ) : (
                      <>
                        <div className="flex items-center gap-1.5 mb-1">
                          <h3 className="font-semibold text-xs text-zinc-100 truncate">
                            {voice.name}
                          </h3>
                          {isSelected && (
                            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                          )}
                        </div>

                        <div className="flex items-center gap-2 text-[11px] text-zinc-500">
                          <span className="flex items-center gap-1">
                            <Clock className="w-3 h-3 text-zinc-600" />
                            {voice.duration_sec?.toFixed(1)}s ref
                          </span>
                        </div>
                      </>
                    )}
                  </div>

                  {/* Play, Rename, & Delete action buttons */}
                  {!isEditing && (
                    <div className="flex items-center gap-1">
                      <button
                        onClick={(e) => handleTogglePlay(e, voice)}
                        title={isPlaying ? 'Pause sample' : 'Play cleaned reference.wav'}
                        className={`p-1.5 rounded-lg transition ${
                          isPlaying
                            ? 'bg-emerald-500 text-zinc-950'
                            : 'bg-zinc-800 hover:bg-zinc-700 text-zinc-300'
                        }`}
                      >
                        {isPlaying ? (
                          <Pause className="w-3.5 h-3.5 fill-current" />
                        ) : (
                          <Play className="w-3.5 h-3.5 fill-current ml-0.5" />
                        )}
                      </button>

                      <button
                        onClick={(e) => handleStartRename(e, voice)}
                        title="Rename voice profile"
                        className="p-1.5 rounded-lg text-zinc-500 hover:text-emerald-400 hover:bg-emerald-500/10 transition opacity-0 group-hover:opacity-100"
                      >
                        <Pencil className="w-3.5 h-3.5" />
                      </button>

                      <button
                        onClick={(e) => handleDelete(e, voice.id)}
                        title="Delete profile"
                        className="p-1.5 rounded-lg text-zinc-500 hover:text-red-400 hover:bg-red-500/10 transition opacity-0 group-hover:opacity-100"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  )}
                </div>

                {/* Reference Transcript preview */}
                {voice.reference_text && (
                  <div className="mt-2 pt-2 border-t border-zinc-800/60">
                    <p
                      title={voice.reference_text}
                      className="text-[11px] text-zinc-400 line-clamp-2 italic"
                    >
                      "{voice.reference_text}"
                    </p>
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </aside>
  );
}
