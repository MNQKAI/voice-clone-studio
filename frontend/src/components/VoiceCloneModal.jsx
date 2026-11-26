import React, { useState, useRef, useEffect } from 'react';
import {
  X,
  Upload,
  Mic,
  Square,
  Play,
  Pause,
  Sparkles,
  FileAudio,
  ChevronDown,
  ChevronUp,
  Loader2,
  AlertCircle,
} from 'lucide-react';
import { cloneVoice } from '../api/client';

export default function VoiceCloneModal({ isOpen, onClose, onVoiceCreated }) {
  const [activeTab, setActiveTab] = useState('upload'); // 'upload' | 'record'
  const [voiceName, setVoiceName] = useState('');
  const [customTranscript, setCustomTranscript] = useState('');
  const [showTranscriptInput, setShowTranscriptInput] = useState(false);

  // File Upload state
  const [selectedFile, setSelectedFile] = useState(null);
  const [dragActive, setDragActive] = useState(false);

  // Audio Recording state
  const [isRecording, setIsRecording] = useState(false);
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [recordedBlob, setRecordedBlob] = useState(null);
  const [recordedUrl, setRecordedUrl] = useState(null);

  // Submit & Loading state
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState(null);

  const mediaRecorderRef = useRef(null);
  const audioChunksRef = useRef([]);
  const timerIntervalRef = useRef(null);

  useEffect(() => {
    if (!isOpen) {
      // Reset state on modal close
      setVoiceName('');
      setCustomTranscript('');
      setSelectedFile(null);
      setRecordedBlob(null);
      if (recordedUrl) URL.revokeObjectURL(recordedUrl);
      setRecordedUrl(null);
      setRecordingSeconds(0);
      setIsRecording(false);
      setErrorMessage(null);
      setShowTranscriptInput(false);
      if (timerIntervalRef.current) clearInterval(timerIntervalRef.current);
    }
  }, [isOpen]);

  if (!isOpen) return null;

  // --- File Drag and Drop Handlers ---
  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true);
    } else if (e.type === 'dragleave') {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      validateAndSetFile(e.dataTransfer.files[0]);
    }
  };

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files[0]) {
      validateAndSetFile(e.target.files[0]);
    }
  };

  const validateAndSetFile = (file) => {
    const ext = file.name.substring(file.name.lastIndexOf('.')).toLowerCase();
    const validExtensions = ['.m4a', '.mp3', '.wav', '.flac', '.ogg'];
    if (!validExtensions.includes(ext)) {
      setErrorMessage(`Unsupported format '${ext}'. Please upload .m4a, .mp3, .wav, .flac, or .ogg.`);
      return;
    }
    setErrorMessage(null);
    setSelectedFile(file);
    if (!voiceName) {
      const baseName = file.name.substring(0, file.name.lastIndexOf('.'));
      setVoiceName(baseName.replace(/[_-]/g, ' '));
    }
  };

  // --- Microphone Recording Handlers ---
  const startRecording = async () => {
    try {
      setErrorMessage(null);
      audioChunksRef.current = [];
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mediaRecorder = new MediaRecorder(stream);
      mediaRecorderRef.current = mediaRecorder;

      mediaRecorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      mediaRecorder.onstop = () => {
        const blob = new Blob(audioChunksRef.current, { type: 'audio/wav' });
        setRecordedBlob(blob);
        if (recordedUrl) URL.revokeObjectURL(recordedUrl);
        setRecordedUrl(URL.createObjectURL(blob));
        stream.getTracks().forEach((track) => track.stop());
      };

      mediaRecorder.start();
      setIsRecording(true);
      setRecordingSeconds(0);

      timerIntervalRef.current = setInterval(() => {
        setRecordingSeconds((prev) => prev + 1);
      }, 1000);
    } catch (err) {
      setErrorMessage('Microphone access denied or unavailable: ' + err.message);
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && isRecording) {
      mediaRecorderRef.current.stop();
      setIsRecording(false);
      clearInterval(timerIntervalRef.current);
    }
  };

  // --- Submit Handler ---
  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!voiceName.trim()) {
      setErrorMessage('Please provide a name for this voice profile.');
      return;
    }

    let fileToUpload = null;
    if (activeTab === 'upload') {
      if (!selectedFile) {
        setErrorMessage('Please select or drop an audio file.');
        return;
      }
      fileToUpload = selectedFile;
    } else {
      if (!recordedBlob) {
        setErrorMessage('Please record an audio sample first.');
        return;
      }
      if (recordingSeconds < 3) {
        setErrorMessage('Recorded audio must be at least 3 seconds long.');
        return;
      }
      fileToUpload = new File([recordedBlob], 'mic_recording.wav', { type: 'audio/wav' });
    }

    setIsSubmitting(true);
    setErrorMessage(null);

    const formData = new FormData();
    formData.append('file', fileToUpload);
    formData.append('name', voiceName.trim());
    if (customTranscript.trim()) {
      formData.append('transcript', customTranscript.trim());
    }

    try {
      const createdProfile = await cloneVoice(formData);
      onVoiceCreated(createdProfile);
      onClose();
    } catch (err) {
      setErrorMessage(err.message || 'Failed to clone voice.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-in fade-in duration-200">
      <div className="w-full max-w-lg bg-zinc-900 border border-zinc-800 rounded-2xl shadow-2xl overflow-hidden flex flex-col">
        {/* Modal Header */}
        <div className="px-6 py-4 border-b border-zinc-800 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Sparkles className="w-5 h-5 text-emerald-400" />
            <h2 className="font-semibold text-zinc-100">Clone a New Voice</h2>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded-lg text-zinc-400 hover:text-zinc-100 hover:bg-zinc-800 transition"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Modal Body */}
        <form onSubmit={handleSubmit} className="p-6 space-y-5 overflow-y-auto max-h-[80vh]">
          {errorMessage && (
            <div className="flex items-start gap-2.5 p-3 rounded-lg bg-red-500/10 border border-red-500/20 text-red-400 text-xs">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{errorMessage}</span>
            </div>
          )}

          {/* Voice Name Input */}
          <div>
            <label className="block text-xs font-medium text-zinc-300 mb-1.5">
              Voice Profile Name <span className="text-emerald-400">*</span>
            </label>
            <input
              type="text"
              value={voiceName}
              onChange={(e) => setVoiceName(e.target.value)}
              placeholder="e.g. Studio Narrator, Apple Voice Memo"
              className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-950 border border-zinc-800 text-sm text-zinc-100 placeholder:text-zinc-600 focus:outline-none focus:border-emerald-500/50 focus:ring-1 focus:ring-emerald-500/50 transition"
              required
            />
          </div>

          {/* Tabs: Upload File vs Record Mic */}
          <div>
            <div className="flex rounded-xl p-1 bg-zinc-950 border border-zinc-800/80 mb-3">
              <button
                type="button"
                onClick={() => {
                  setActiveTab('upload');
                  setErrorMessage(null);
                }}
                className={`flex-1 flex items-center justify-center gap-2 py-2 rounded-lg text-xs font-medium transition ${
                  activeTab === 'upload'
                    ? 'bg-zinc-800 text-zinc-100 shadow'
                    : 'text-zinc-400 hover:text-zinc-200'
                }`}
              >
                <Upload className="w-3.5 h-3.5" />
                <span>Upload Voice Memo</span>
              </button>
              <button
                type="button"
                onClick={() => {
                  setActiveTab('record');
                  setErrorMessage(null);
                }}
                className={`flex-1 flex items-center justify-center gap-2 py-2 rounded-lg text-xs font-medium transition ${
                  activeTab === 'record'
                    ? 'bg-zinc-800 text-zinc-100 shadow'
                    : 'text-zinc-400 hover:text-zinc-200'
                }`}
              >
                <Mic className="w-3.5 h-3.5" />
                <span>Record with Mic</span>
              </button>
            </div>

            {/* TAB 1: File Upload */}
            {activeTab === 'upload' && (
              <div>
                <div
                  onDragEnter={handleDrag}
                  onDragLeave={handleDrag}
                  onDragOver={handleDrag}
                  onDrop={handleDrop}
                  className={`border-2 border-dashed rounded-xl p-6 text-center cursor-pointer transition flex flex-col items-center justify-center ${
                    dragActive
                      ? 'border-emerald-500 bg-emerald-500/5'
                      : selectedFile
                      ? 'border-zinc-700 bg-zinc-950/50'
                      : 'border-zinc-800 hover:border-zinc-700 bg-zinc-950/30'
                  }`}
                  onClick={() => document.getElementById('audio-upload-input').click()}
                >
                  <input
                    id="audio-upload-input"
                    type="file"
                    accept=".m4a,.mp3,.wav,.flac,.ogg"
                    onChange={handleFileChange}
                    className="hidden"
                  />

                  {selectedFile ? (
                    <div className="flex flex-col items-center gap-2">
                      <div className="w-10 h-10 rounded-full bg-emerald-500/10 text-emerald-400 flex items-center justify-center">
                        <FileAudio className="w-5 h-5" />
                      </div>
                      <p className="text-sm font-medium text-zinc-200">{selectedFile.name}</p>
                      <p className="text-xs text-zinc-500">
                        {(selectedFile.size / (1024 * 1024)).toFixed(2)} MB • Click to replace
                      </p>
                    </div>
                  ) : (
                    <div className="flex flex-col items-center gap-2">
                      <div className="w-10 h-10 rounded-full bg-zinc-800 text-zinc-400 flex items-center justify-center">
                        <Upload className="w-5 h-5" />
                      </div>
                      <p className="text-sm font-medium text-zinc-300">
                        Drop voice memo here, or <span className="text-emerald-400">browse</span>
                      </p>
                      <p className="text-xs text-zinc-500">Supports .m4a, .mp3, .wav, .flac, .ogg (3–15s ideal)</p>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* TAB 2: Mic Recording */}
            {activeTab === 'record' && (
              <div className="p-6 rounded-xl bg-zinc-950 border border-zinc-800/80 flex flex-col items-center justify-center space-y-4">
                <div className="text-center">
                  <div
                    className={`text-3xl font-mono font-semibold transition ${
                      isRecording ? 'text-red-400 animate-pulse' : 'text-zinc-400'
                    }`}
                  >
                    00:{recordingSeconds < 10 ? `0${recordingSeconds}` : recordingSeconds}
                  </div>
                  <p className="text-xs text-zinc-500 mt-1">Recommended: speak naturally for 10–15 seconds</p>
                </div>

                <div className="flex items-center gap-3">
                  {!isRecording ? (
                    <button
                      type="button"
                      onClick={startRecording}
                      className="flex items-center gap-2 px-4 py-2.5 rounded-full bg-red-500 hover:bg-red-400 text-white font-medium text-xs transition shadow-lg shadow-red-500/20 active:scale-95"
                    >
                      <Mic className="w-4 h-4" />
                      <span>{recordedBlob ? 'Re-Record' : 'Start Recording'}</span>
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={stopRecording}
                      className="flex items-center gap-2 px-4 py-2.5 rounded-full bg-zinc-800 hover:bg-zinc-700 text-zinc-100 font-medium text-xs transition border border-zinc-700 active:scale-95"
                    >
                      <Square className="w-4 h-4 fill-current text-red-400" />
                      <span>Stop Recording</span>
                    </button>
                  )}
                </div>

                {recordedUrl && !isRecording && (
                  <div className="w-full pt-2">
                    <p className="text-xs text-zinc-400 mb-1">Preview recording:</p>
                    <audio src={recordedUrl} controls className="w-full h-9 rounded-lg" />
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Optional Collapsible: Reference Transcript Override */}
          <div className="border-t border-zinc-800/80 pt-3">
            <button
              type="button"
              onClick={() => setShowTranscriptInput(!showTranscriptInput)}
              className="flex items-center justify-between w-full text-xs font-medium text-zinc-400 hover:text-zinc-200 transition py-1"
            >
              <span>Custom Reference Transcript (Optional)</span>
              {showTranscriptInput ? (
                <ChevronUp className="w-3.5 h-3.5" />
              ) : (
                <ChevronDown className="w-3.5 h-3.5" />
              )}
            </button>

            {showTranscriptInput && (
              <div className="mt-2 space-y-1 animate-in fade-in duration-150">
                <textarea
                  value={customTranscript}
                  onChange={(e) => setCustomTranscript(e.target.value)}
                  placeholder="Leave empty to automatically transcribe with faster-whisper..."
                  rows={2}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-zinc-950 border border-zinc-800 text-xs text-zinc-100 placeholder:text-zinc-600 focus:outline-none focus:border-emerald-500/50 transition resize-none"
                />
                <p className="text-[11px] text-zinc-500">
                  By default, Whisper ASR transcribes the audio to align acoustic tokens. Provide text only if you want an exact manual alignment.
                </p>
              </div>
            )}
          </div>

          {/* Action Buttons */}
          <div className="pt-2 flex items-center justify-end gap-3 border-t border-zinc-800/80">
            <button
              type="button"
              onClick={onClose}
              disabled={isSubmitting}
              className="px-4 py-2 rounded-xl text-xs font-medium text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800 transition"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="flex items-center gap-2 px-5 py-2 rounded-xl text-xs font-semibold bg-emerald-500 hover:bg-emerald-400 text-zinc-950 transition shadow-lg shadow-emerald-500/20 disabled:opacity-50 active:scale-95"
            >
              {isSubmitting ? (
                <>
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  <span>Normalizing & Aligning with Whisper...</span>
                </>
              ) : (
                <>
                  <Sparkles className="w-3.5 h-3.5" />
                  <span>Create Voice Profile</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
