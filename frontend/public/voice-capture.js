/* global AudioWorkletProcessor, registerProcessor */
class VoiceCapture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.buffer = new Float32Array(1600);
    this.used = 0;
    this.port.onmessage = () => {
      this.port.postMessage(this.buffer.slice(0, this.used));
      this.port.postMessage(null);
      this.done = true;
    };
  }

  process(inputs) {
    if (this.done) return false;
    const input = inputs[0]?.[0];
    if (input) for (const sample of input) {
      this.buffer[this.used++] = sample;
      if (this.used === this.buffer.length) {
        this.port.postMessage(this.buffer);
        this.used = 0;
      }
    }
    return true;
  }
}
registerProcessor("voice-capture", VoiceCapture);
