import { loadRnnoise, RnnoiseWorkletNode } from "@sapphi-red/web-noise-suppressor";
import plainNoiseRemover from "@sapphi-red/web-noise-suppressor/rnnoise.wasm?url";
import fastNoiseRemover from "@sapphi-red/web-noise-suppressor/rnnoise_simd.wasm?url";
import noiseWorklet from "@sapphi-red/web-noise-suppressor/rnnoiseWorklet.js?url";
import captureWorklet from "./capture.worklet.ts?worker&url";
import { highPass, resampler } from "./signal";

/** RNNoise was trained on this many samples a second and works with no other number. */
const NOISE_REMOVER_RATE = 48_000;

export interface Microphone {
  close: () => void;
}

export interface MicrophoneEvents {
  /** Sound at 16 kHz, and the part of it that was too loud for the microphone. */
  onSound: (samples: Float32Array, clipped: number) => void;
  /** It was unplugged, or the permission was taken back. */
  onLost: () => void;
}

/**
 * Asks for the microphone and cleans its sound on this device: the browser's own echo and noise
 * removal first, then RNNoise, a high-pass filter and 16 kHz. Fails if there is no microphone or
 * no permission. A noise remover that does not start is no failure: the sound comes without it.
 */
export async function openMicrophone({ onSound, onLost }: MicrophoneEvents): Promise<Microphone> {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
  });
  let context: AudioContext | null = null;
  const close = () => {
    for (const track of stream.getTracks()) {
      track.onended = null;
      track.stop();
    }
    if (context && context.state !== "closed") void context.close();
  };
  try {
    let source: MediaStreamAudioSourceNode;
    [context, source] = listenTo(stream);
    await context.audioWorklet.addModule(captureWorklet);
    const capture = new AudioWorkletNode(context, "capture", {
      numberOfInputs: 2,
      channelCount: 1,
      channelCountMode: "explicit",
    });
    const clean = [highPass(context.sampleRate), resampler(context.sampleRate)] as const;
    capture.port.onmessage = ({ data }: MessageEvent<{ samples: Float32Array; clipped: number }>) =>
      onSound(clean[1](clean[0](data.samples)), data.clipped);
    source.connect(capture, 0, 1);
    // Its output is silent. Some browsers leave out a node that leads nowhere.
    capture.connect(context.destination);
    void removeNoise(context, source, capture);
    for (const track of stream.getAudioTracks()) track.onended = onLost;
    await context.resume();
    return { close };
  } catch (error) {
    close();
    throw error;
  }
}

function listenTo(stream: MediaStream): [AudioContext, MediaStreamAudioSourceNode] {
  const wanted = new AudioContext({ sampleRate: NOISE_REMOVER_RATE });
  try {
    return [wanted, wanted.createMediaStreamSource(stream)];
  } catch {
    // Some versions of Firefox only take the rate of the microphone.
    void wanted.close();
    const own = new AudioContext();
    return [own, own.createMediaStreamSource(stream)];
  }
}

async function removeNoise(context: AudioContext, source: AudioNode, capture: AudioNode) {
  if (context.sampleRate !== NOISE_REMOVER_RATE) return;
  try {
    const [wasmBinary] = await Promise.all([
      loadRnnoise({ url: plainNoiseRemover, simdUrl: fastNoiseRemover }),
      context.audioWorklet.addModule(noiseWorklet),
    ]);
    const remover = new RnnoiseWorkletNode(context, { maxChannels: 1, wasmBinary });
    // It cleans one channel. Some microphones give two, whatever we ask for, and then the other one
    // would be empty and the voice half as loud. So the two are mixed before it.
    remover.channelCount = 1;
    remover.channelCountMode = "explicit";
    source.connect(remover).connect(capture, 0, 0);
  } catch {
    // The capture node goes on with the sound as it is.
  }
}
