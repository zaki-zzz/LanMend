"use strict";
// Byte-for-byte counterpart to make_sample.py used by both trial pages.
function trialPayload(){
  const payload = new Uint8Array(1048576 - 256);
  for (let i=0; i<payload.length; ++i) payload[i] = i & 255;
  return payload;
}
function saveTrialSample(edited){
  const payload = trialPayload();
    const body = new Blob([payload]), chunks = [];
    for (let i = 0; i < 256; ++i) {
      const header = new Uint8Array(256);
      header[0] = edited && i === 0 ? 1 : i;
      chunks.push(header, body);
    }
    const file = new Blob(chunks, {type:"application/octet-stream"});
    const anchor = document.createElement("a");
    const href = URL.createObjectURL(file);
    anchor.href = href;
    anchor.download = edited ? "edited-256MiB.bin" : "sample-256MiB.bin";
    document.body.append(anchor);
    anchor.click();
    anchor.remove();
    setTimeout(() => URL.revokeObjectURL(href), 60000);
}
