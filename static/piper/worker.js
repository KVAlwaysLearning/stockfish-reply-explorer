// Makes the coach's speech with Piper in the background, so the board never freezes while a sentence is
// being made. Messages in:  {id, text, voice}  -> out: {id, wav} (ArrayBuffer) or {id, error}
//                           {id, cmd: 'download', voice} -> out: {id, done: true} or {id, error}
// Progress while a voice downloads: {progress: {voice, loaded, total}}
import * as piper from '/static/piper/piper-tts-web.js';

let current = null;          // voice whose model is loaded in memory
let chain = Promise.resolve();

function session(voice) {
  if (current !== voice) {   // the library keeps one session; a new voice needs a fresh one
    piper.TtsSession._instance = null;
    current = voice;
  }
  return piper.TtsSession.create({
    voiceId: voice,
    progress: p => { if (p && String(p.url || '').endsWith('.onnx')) postMessage({progress: {voice, loaded: p.loaded, total: p.total}}); },
  });
}

self.onmessage = e => {
  const {id, text, voice, cmd} = e.data || {};
  chain = chain.then(async () => {
    try {
      if (cmd === 'download') {
        await session(voice);
        postMessage({id, done: true});
        return;
      }
      const s = await session(voice);
      const blob = await s.predict(text);
      const wav = await blob.arrayBuffer();
      postMessage({id, wav}, [wav]);
    } catch (err) {
      if (current === voice) { piper.TtsSession._instance = null; current = null; }
      postMessage({id, error: String((err && err.message) || err)});
    }
  });
};
