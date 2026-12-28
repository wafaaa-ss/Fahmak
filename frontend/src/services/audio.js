const rate = 16000;

export function encodeWav(samples) {
  const data = new DataView(new ArrayBuffer(44 + samples.length * 2));
  const tag = (start, text) => [...text].forEach((c, i) => data.setUint8(start + i, c.charCodeAt(0)));
  tag(0, "RIFF");
  data.setUint32(4, data.byteLength - 8, true);
  tag(8, "WAVEfmt ");
  data.setUint32(16, 16, true);
  data.setUint16(20, 1, true);
  data.setUint16(22, 1, true);
  data.setUint32(24, rate, true);
  data.setUint32(28, rate * 2, true);
  data.setUint16(32, 2, true);
  data.setUint16(34, 16, true);
  tag(36, "data");
  data.setUint32(40, samples.length * 2, true);
  samples.forEach((sample, i) => {
    const x = Math.min(1, Math.max(-1, sample));
    data.setInt16(44 + i * 2, Math.round(x * (x < 0 ? 32768 : 32767)), true);
  });
  return new Blob([data.buffer], { type: "audio/wav" });
}

export async function toWav(blob, recorded) {
  if (!blob.size || blob.size > 10000000) throw new Error("اختر ملفًا صوتيًا غير فارغ حتى 10 ميغابايت.");
  let audio;
  try {
    const decoder = new OfflineAudioContext(1, 1, rate);
    audio = await decoder.decodeAudioData(await blob.arrayBuffer());
  } catch {
    throw new Error("تعذّر قراءة الصوت. استخدم ملف WAV أو أعد التسجيل.");
  }
  if (!recorded && audio.duration > 30) throw new Error("مدة التسجيل المسموحة 30 ثانية كحد أقصى.");
  const length = Math.min(audio.length, 30 * rate);
  const mono = new Float32Array(length);
  for (let ch = 0; ch < audio.numberOfChannels; ch++) {
    const input = audio.getChannelData(ch);
    for (let i = 0; i < length; i++) mono[i] += input[i] / audio.numberOfChannels;
  }
  return encodeWav(mono);
}
