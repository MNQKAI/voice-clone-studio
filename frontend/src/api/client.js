/**
 * API client for Voice Clone Studio backend.
 */

const BASE_URL = '';

/**
 * Helper to handle fetch responses and error extraction.
 */
async function handleResponse(response) {
  if (!response.ok) {
    let errorDetail = `HTTP Error ${response.status}: ${response.statusText}`;
    try {
      const errJson = await response.json();
      if (errJson && errJson.detail) {
        errorDetail = typeof errJson.detail === 'string' ? errJson.detail : JSON.stringify(errJson.detail);
      }
    } catch (_) {
      // response wasn't JSON
    }
    throw new Error(errorDetail);
  }
  return response.json();
}

/**
 * Fetch system and hardware health status.
 */
export async function fetchHealth() {
  const response = await fetch(`${BASE_URL}/api/health`);
  return handleResponse(response);
}

/**
 * Fetch all saved cloned voice profiles.
 */
export async function fetchVoices() {
  const response = await fetch(`${BASE_URL}/api/voices`);
  return handleResponse(response);
}

/**
 * Clone a voice profile from multipart/form-data.
 * @param {FormData} formData - Contains 'file', 'name', and optional 'transcript'.
 */
export async function cloneVoice(formData) {
  const response = await fetch(`${BASE_URL}/api/voices/clone`, {
    method: 'POST',
    body: formData,
  });
  return handleResponse(response);
}

/**
 * Rename a voice profile by ID.
 * @param {string} voiceId
 * @param {string} newName
 */
export async function renameVoice(voiceId, newName) {
  const response = await fetch(`${BASE_URL}/api/voices/${voiceId}`, {
    method: 'PATCH',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ name: newName.trim() }),
  });
  return handleResponse(response);
}

/**
 * Delete a voice profile by ID.
 * @param {string} voiceId
 */
export async function deleteVoice(voiceId) {
  const response = await fetch(`${BASE_URL}/api/voices/${voiceId}`, {
    method: 'DELETE',
  });
  return handleResponse(response);
}

/**
 * Generate speech from text using a specified voice.
 * @param {Object} payload - { voice_id, text, speed }
 */
export async function generateSpeech({ voice_id, text, speed = 1.0 }) {
  const response = await fetch(`${BASE_URL}/api/tts/generate`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ voice_id, text, speed: parseFloat(speed) }),
  });
  return handleResponse(response);
}

/**
 * Fetch history of past TTS generations.
 */
export async function fetchHistory() {
  const response = await fetch(`${BASE_URL}/api/tts/history`);
  return handleResponse(response);
}
