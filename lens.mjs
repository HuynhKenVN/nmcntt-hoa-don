// Gọi Google Lens (chrome-lens-ocr) cho MỘT ảnh, in JSON ra stdout (UTF-8):
//   { "language": "vi", "segments": [ { "text", "cx", "cy", "w", "h" } ] }   (toạ độ theo tỉ lệ 0..1 của ảnh)
// Lưu ý: ảnh được gửi lên máy chủ Google, cần có internet.
// Dùng: node lens.mjs duong/dan/anh.jpg
import Lens from 'chrome-lens-ocr';

const path = process.argv[2];
if (!path) {
  process.stderr.write('Thieu duong dan anh\n');
  process.exit(2);
}
try {
  const res = await new Lens().scanByFile(path);
  const segments = (res.segments || []).map(s => ({
    text: s.text,
    cx: s.boundingBox?.centerPerX ?? 0,
    cy: s.boundingBox?.centerPerY ?? 0,
    w: s.boundingBox?.perWidth ?? 0,
    h: s.boundingBox?.perHeight ?? 0,
  }));
  process.stdout.write(JSON.stringify({ language: res.language ?? '', segments }));
} catch (e) {
  const cause = e?.cause?.code || e?.cause?.message || '';
  process.stderr.write(`${e?.name || 'Error'}: ${e?.message || e} ${cause}\n`);
  process.exit(1);
}
