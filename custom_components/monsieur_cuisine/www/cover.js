// Keep the original composition for details and preview the landscape crop before upload.
export async function prepareCover(file, position) {
  if (!file || file.size > 16 * 1024 * 1024) throw new Error("invalid_cover");
  const bitmap = await createImageBitmap(file);
  try {
    const w = bitmap.width, h = bitmap.height;
    if (w < 1560 || h < 945) throw new Error("invalid_cover");
    const render = (width, height, sx, sy, sw, sh) => {
      const canvas = document.createElement("canvas");
      canvas.width = width;
      canvas.height = height;
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "white";
      ctx.fillRect(0, 0, width, height);
      ctx.drawImage(bitmap, sx, sy, sw, sh, 0, 0, width, height);
      const data = canvas.toDataURL("image/jpeg", 0.82).split(",")[1];
      if (data.length > 2200000) throw new Error("invalid_cover");
      return data;
    };
    const ratio = 1560 / 945;
    const sw = Math.min(w, h * ratio), sh = sw / ratio;
    const scale = Math.min(1, Math.max(1560 / w, 945 / h));
    if (Math.round(w * scale) * Math.round(h * scale) > 12000000) throw new Error("invalid_cover");
    return {
      details: render(Math.round(w * scale), Math.round(h * scale), 0, 0, w, h),
      thumbnail: render(780, 473, (w - sw) * position, (h - sh) * position, sw, sh),
    };
  } finally { bitmap.close(); }
}
