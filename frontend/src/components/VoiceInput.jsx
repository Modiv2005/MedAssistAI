"use client";
import { useState } from 'react';

export default function VoiceInput({ onTranscript }) {
  const [isRecording, setIsRecording] = useState(false);

  const handleVoice = () => {
    if (!('webkitSpeechRecognition' in window || 'SpeechRecognition' in window)) {
      alert('Voice input is not supported in this browser. Try Chrome.');
      return;
    }

    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    const recognition = new SpeechRecognition();
    recognition.lang = 'en-US';
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    recognition.onstart = () => setIsRecording(true);
    recognition.onend = () => setIsRecording(false);
    recognition.onerror = () => setIsRecording(false);

    recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      if (onTranscript) onTranscript(transcript);
    };

    if (isRecording) {
      recognition.stop();
    } else {
      recognition.start();
    }
  };

  return (
    <button
      type="button"
      className={`voice-btn ${isRecording ? 'recording' : ''}`}
      onClick={handleVoice}
      title={isRecording ? 'Stop recording' : 'Voice input'}
    >
      {isRecording ? '⏹' : '🎤'}
    </button>
  );
}
