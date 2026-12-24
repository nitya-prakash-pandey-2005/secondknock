/**
 * Runs on the audio thread and hands the sound to the page. It gets the microphone twice: with
 * the noise removed (input 0) and as it is (input 1).
 */

// TypeScript does not know the world of a worklet.
declare class AudioWorkletProcessor {
  readonly port: MessagePort;
}
declare function registerProcessor(name: string, type: new () => AudioWorkletProcessor): void;

const SIZE = 1_024;
/** From here on, the microphone cannot follow the sound any more. */
const TOO_LOUD = 0.985;

const isSilent = (block: Float32Array | undefined) => !block || block.every((x) => x === 0);

class Capture extends AudioWorkletProcessor {
  private samples = new Float32Array(SIZE);
  private length = 0;
  private clipped = 0;

  process([clean, raw]: Float32Array[][]) {
    const [cleaned, asItIs] = [clean?.[0], raw?.[0]];
    // The noise remover gives exact silence until it is ready, and for ever if it cannot start.
    const block = isSilent(cleaned) ? asItIs : cleaned;
    if (!block) return true;
    this.samples.set(block, this.length);
    this.length += block.length;
    for (const x of asItIs ?? []) if (Math.abs(x) >= TOO_LOUD) this.clipped += 1;
    if (this.length === SIZE) {
      this.port.postMessage({ samples: this.samples, clipped: this.clipped / SIZE });
      this.samples = new Float32Array(SIZE);
      this.length = this.clipped = 0;
    }
    return true;
  }
}

registerProcessor("capture", Capture);
