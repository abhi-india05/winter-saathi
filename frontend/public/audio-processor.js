class PCM16kProcessor extends AudioWorkletProcessor {
  constructor(options) {
    super();
    this.targetSampleRate = (options.processorOptions && options.processorOptions.targetSampleRate) || 16000;
    this.inputSampleRate = sampleRate;
  }

  process(inputs) {
    const input = inputs[0];
    if (!input || !input[0] || input[0].length === 0) {
      return true;
    }
    const channelData = input[0];
    const ratio = this.inputSampleRate / this.targetSampleRate;
    const newLength = Math.max(1, Math.floor(channelData.length / ratio));
    const pcm16 = new Int16Array(newLength);

    for (let i = 0; i < newLength; i++) {
      const idx = Math.min(channelData.length - 1, Math.floor(i * ratio));
      const s = Math.max(-1, Math.min(1, channelData[idx]));
      pcm16[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
    }
    this.port.postMessage(pcm16.buffer, [pcm16.buffer]);
    return true;
  }
}

registerProcessor('pcm-16k-processor', PCM16kProcessor);
