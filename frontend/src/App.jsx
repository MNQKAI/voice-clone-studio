import React, { useState, useEffect } from 'react';
import Header from './components/Header';
import VoiceLibrarySidebar from './components/VoiceLibrarySidebar';
import TTSWorkbench from './components/TTSWorkbench';
import GenerationHistory from './components/GenerationHistory';
import VoiceCloneModal from './components/VoiceCloneModal';
import { fetchHealth, fetchVoices, fetchHistory } from './api/client';

export default function App() {
  const [health, setHealth] = useState(null);
  const [voices, setVoices] = useState([]);
  const [selectedVoice, setSelectedVoice] = useState(null);
  const [history, setHistory] = useState([]);
  const [isCloneModalOpen, setIsCloneModalOpen] = useState(false);
  const [isLoading, setIsLoading] = useState(true);

  // Initial Data Fetch
  useEffect(() => {
    async function loadInitialData() {
      try {
        const [healthData, voicesData, historyData] = await Promise.all([
          fetchHealth().catch(() => null),
          fetchVoices().catch(() => []),
          fetchHistory().catch(() => []),
        ]);

        if (healthData) setHealth(healthData);
        if (voicesData) {
          setVoices(voicesData);
          if (voicesData.length > 0) {
            setSelectedVoice(voicesData[0]);
          }
        }
        if (historyData) setHistory(historyData);
      } finally {
        setIsLoading(false);
      }
    }

    loadInitialData();
  }, []);

  // Handlers
  const handleVoiceCreated = (newVoice) => {
    setVoices((prev) => [newVoice, ...prev]);
    setSelectedVoice(newVoice);
  };

  const handleVoiceDeleted = (deletedVoiceId) => {
    setVoices((prev) => {
      const updated = prev.filter((v) => v.id !== deletedVoiceId);
      if (selectedVoice?.id === deletedVoiceId) {
        setSelectedVoice(updated.length > 0 ? updated[0] : null);
      }
      return updated;
    });
  };

  const handleVoiceRenamed = (renamedVoice) => {
    setVoices((prev) =>
      prev.map((v) => (v.id === renamedVoice.id ? renamedVoice : v))
    );
    if (selectedVoice?.id === renamedVoice.id) {
      setSelectedVoice(renamedVoice);
    }
    // Also update past generation history cards with the newly renamed voice
    setHistory((prev) =>
      prev.map((h) =>
        h.voice_id === renamedVoice.id ? { ...h, voice_name: renamedVoice.name } : h
      )
    );
  };

  const handleSpeechGenerated = (newJob) => {
    setHistory((prev) => [newJob, ...prev]);
  };

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100 flex flex-col">
      {/* Studio Header */}
      <Header
        health={health}
        onOpenCloneModal={() => setIsCloneModalOpen(true)}
      />

      {/* Main Studio Viewport */}
      <main className="flex-1 max-w-7xl w-full mx-auto p-4 sm:p-6 lg:p-8 space-y-6">
        <div className="flex flex-col lg:flex-row gap-6">
          {/* Left Panel: Cloned Voice Library */}
          <VoiceLibrarySidebar
            voices={voices}
            selectedVoiceId={selectedVoice?.id}
            onSelectVoice={(voice) => setSelectedVoice(voice)}
            onVoiceDeleted={handleVoiceDeleted}
            onVoiceRenamed={handleVoiceRenamed}
            onOpenCloneModal={() => setIsCloneModalOpen(true)}
          />

          {/* Right Panel: Speech Synthesis Workbench */}
          <TTSWorkbench
            selectedVoice={selectedVoice}
            onSpeechGenerated={handleSpeechGenerated}
            onOpenCloneModal={() => setIsCloneModalOpen(true)}
            onVoiceRenamed={handleVoiceRenamed}
          />
        </div>

        {/* Bottom Section: Past Generations */}
        <GenerationHistory history={history} />
      </main>

      {/* Voice Clone Modal */}
      <VoiceCloneModal
        isOpen={isCloneModalOpen}
        onClose={() => setIsCloneModalOpen(false)}
        onVoiceCreated={handleVoiceCreated}
      />
    </div>
  );
}
