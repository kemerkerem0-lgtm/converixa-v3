import os
import uuid
import time
import threading
from pathlib import Path
from flask import Flask, request, jsonify, send_file, Response

BASE_DIR   = Path(__file__).parent
UPLOAD_DIR = BASE_DIR / "temp_uploads"
OUTPUT_DIR = BASE_DIR / "temp_outputs"
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024

def _cleanup_loop():
    while True:
        now = time.time()
        for folder in (UPLOAD_DIR, OUTPUT_DIR):
            for f in folder.iterdir():
                try:
                    if now - f.stat().st_mtime > 600:
                        f.unlink()
                except Exception:
                    pass
        time.sleep(60)

threading.Thread(target=_cleanup_loop, daemon=True).start()

PILLOW_FORMATS = {"png":"PNG","jpg":"JPEG","jpeg":"JPEG","webp":"WEBP","bmp":"BMP"}

def convert_image(src, target_fmt):
    from PIL import Image
    fmt_key = target_fmt.lower().lstrip(".")
    if fmt_key not in PILLOW_FORMATS:
        raise ValueError(f"Desteklenmeyen format: {target_fmt}")
    pil_fmt  = PILLOW_FORMATS[fmt_key]
    out_path = OUTPUT_DIR / (src.stem + f"_converted.{fmt_key}")
    with Image.open(src) as img:
        if pil_fmt == "JPEG" and img.mode in ("RGBA","P","LA"):
            img = img.convert("RGB")
        img.save(out_path, pil_fmt)
    return out_path

def convert_video_to_audio(src, target_fmt):
    fmt_key  = target_fmt.lower().lstrip(".")
    out_path = OUTPUT_DIR / (src.stem + f"_audio.{fmt_key}")
    from moviepy.editor import VideoFileClip
    with VideoFileClip(str(src)) as clip:
        clip.audio.write_audiofile(str(out_path), logger=None)
    return out_path

@app.route("/api/convert", methods=["POST"])
def api_convert():
    if "file" not in request.files:
        return jsonify({"error": "Dosya yüklenmedi."}), 400
    file       = request.files["file"]
    target_fmt = (request.form.get("target_format") or "").lower().lstrip(".")
    if not target_fmt:
        return jsonify({"error": "Hedef format belirtilmedi."}), 400
    original_ext = Path(file.filename).suffix.lower().lstrip(".")
    uid  = uuid.uuid4().hex
    src  = UPLOAD_DIR / f"{uid}_{file.filename}"
    file.save(src)
    try:
        IMAGE_EXTS = {"png","jpg","jpeg","webp","bmp"}
        VIDEO_EXTS = {"mp4","mov","avi","mkv"}
        if original_ext in IMAGE_EXTS and target_fmt in IMAGE_EXTS:
            out = convert_image(src, target_fmt)
        elif original_ext in VIDEO_EXTS and target_fmt in {"mp3","wav","ogg"}:
            out = convert_video_to_audio(src, target_fmt)
        else:
            return jsonify({"error": f".{original_ext} → .{target_fmt} dönüşümü desteklenmiyor."}), 400
        return jsonify({"download_id": out.name, "filename": out.name})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        try: src.unlink()
        except: pass

@app.route("/api/download/<filename>")
def api_download(filename):
    path = OUTPUT_DIR / filename
    if not path.exists():
        return jsonify({"error": "Dosya bulunamadı veya süresi doldu."}), 404
    return send_file(path, as_attachment=True)

HTML = r"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>Converixa — Dosya Dönüştürücü</title>
<link rel="preconnect" href="https://fonts.googleapis.com"/>
<link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Geist:wght@300;400;500;600&display=swap" rel="stylesheet"/>
<style>
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

:root {
  --bg: #0e0e10;
  --surface: #17171a;
  --border: #2a2a2f;
  --border2: #38383f;
  --text: #e8e8ec;
  --muted: #71717a;
  --muted2: #52525b;
  --accent: #4f7cff;
  --accent-hover: #3d6df0;
  --success: #34d375;
  --success-bg: #0d2a1a;
  --error: #f87171;
  --error-bg: #2a0f0f;
  --ad-bg: #111114;
  --ad-border: #2a2a2f;
  --radius: 10px;
  --font-serif: 'Instrument Serif', Georgia, serif;
  --font-sans: 'Geist', system-ui, sans-serif;
}

html { font-size: 15px; }
body {
  background: var(--bg);
  color: var(--text);
  font-family: var(--font-sans);
  font-weight: 400;
  line-height: 1.6;
  min-height: 100vh;
}

/* ── Ad block base ── */
.ad {
  background: var(--ad-bg);
  border: 1px solid var(--ad-border);
  border-radius: var(--radius);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-direction: column;
  gap: 4px;
  color: var(--muted2);
  font-size: 11px;
  font-weight: 500;
  letter-spacing: .06em;
  text-transform: uppercase;
}
.ad-tag {
  font-size: 10px;
  color: var(--muted2);
  letter-spacing: .12em;
  font-weight: 600;
}

/* ── Top ad banner ── */
.ad-top {
  width: 100%;
  height: 70px;
  border-radius: 0;
  border-left: none;
  border-right: none;
  border-top: none;
  font-size: 12px;
}

/* ── Header ── */
header {
  border-bottom: 1px solid var(--border);
  background: var(--surface);
}
.header-inner {
  max-width: 1200px;
  margin: 0 auto;
  padding: 0 32px;
  height: 58px;
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.logo {
  font-family: var(--font-serif);
  font-size: 22px;
  color: var(--text);
  letter-spacing: -.01em;
}
.logo span { color: var(--accent); }
.header-nav {
  display: flex;
  align-items: center;
  gap: 24px;
  font-size: 13px;
  color: var(--muted);
}
.header-nav a {
  color: var(--muted);
  text-decoration: none;
  transition: color .15s;
}
.header-nav a:hover { color: var(--text); }

/* ── Page layout ── */
.layout {
  max-width: 1200px;
  margin: 0 auto;
  padding: 32px;
  display: grid;
  grid-template-columns: 180px 1fr 180px;
  gap: 28px;
  align-items: start;
}

/* ── Left/Right sidebar ── */
.sidebar {
  display: flex;
  flex-direction: column;
  gap: 16px;
  position: sticky;
  top: 24px;
}
.ad-sidebar {
  width: 100%;
  height: 300px;
}
.ad-sidebar-tall {
  width: 100%;
  height: 250px;
}
.ad-sidebar-sq {
  width: 100%;
  height: 200px;
}

/* ── Center column ── */
.center {
  display: flex;
  flex-direction: column;
  gap: 24px;
  min-width: 0;
}

/* ── Hero ── */
.hero {
  padding: 12px 0 4px;
}
.hero h1 {
  font-family: var(--font-serif);
  font-size: clamp(30px, 4vw, 44px);
  font-weight: 400;
  line-height: 1.15;
  letter-spacing: -.02em;
  color: var(--text);
  margin-bottom: 10px;
}
.hero h1 em {
  font-style: italic;
  color: var(--accent);
}
.hero p {
  color: var(--muted);
  font-size: 14px;
  max-width: 480px;
}

/* ── Main card ── */
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  overflow: hidden;
}
.card-header {
  padding: 20px 24px 0;
  border-bottom: 1px solid var(--border);
  padding-bottom: 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.card-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
  letter-spacing: .01em;
}
.card-body { padding: 24px; }

/* ── Drop zone ── */
.drop-zone {
  border: 1.5px dashed var(--border2);
  border-radius: 8px;
  padding: 40px 20px;
  text-align: center;
  cursor: pointer;
  transition: border-color .15s, background .15s;
  position: relative;
  background: var(--bg);
}
.drop-zone:hover, .drop-zone.over {
  border-color: var(--accent);
  background: #0f1520;
}
.drop-zone input[type=file] {
  position: absolute; inset: 0; opacity: 0; cursor: pointer;
}
.drop-icon { font-size: 32px; margin-bottom: 10px; display: block; }
.drop-zone h3 {
  font-size: 14px; font-weight: 600;
  color: var(--text); margin-bottom: 4px;
}
.drop-zone p { color: var(--muted); font-size: 12px; }

/* ── File info row ── */
.file-info {
  display: none;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 8px;
  margin-top: 16px;
}
.file-info.show { display: flex; }
.file-icon { font-size: 22px; flex-shrink: 0; }
.file-meta { flex: 1; min-width: 0; }
.file-meta .name {
  font-size: 13px; font-weight: 500;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.file-meta .size { font-size: 11px; color: var(--muted); }
.file-remove {
  background: none; border: none;
  color: var(--muted); cursor: pointer;
  font-size: 16px; padding: 4px;
  transition: color .15s; flex-shrink: 0;
}
.file-remove:hover { color: var(--error); }

/* ── Format chips ── */
.format-row {
  display: none;
  align-items: center;
  gap: 10px;
  margin-top: 16px;
  flex-wrap: wrap;
}
.format-row label {
  font-size: 11px; font-weight: 600;
  color: var(--muted); letter-spacing: .07em;
  text-transform: uppercase; white-space: nowrap;
}
.chips { display: flex; flex-wrap: wrap; gap: 6px; }
.chip {
  border: 1px solid var(--border2);
  background: var(--surface);
  color: var(--muted);
  font-family: var(--font-sans);
  font-size: 12px; font-weight: 500;
  padding: 5px 13px; border-radius: 99px;
  cursor: pointer; transition: all .15s;
}
.chip:hover { border-color: var(--accent); color: var(--accent); }
.chip.active {
  background: var(--accent); border-color: var(--accent);
  color: #fff;
}

/* ── Convert button ── */
.btn-convert {
  width: 100%; margin-top: 20px;
  background: var(--accent);
  border: none; border-radius: 8px;
  color: #fff;
  font-family: var(--font-sans);
  font-size: 14px; font-weight: 600;
  padding: 13px;
  cursor: pointer;
  transition: background .15s, transform .1s;
}
.btn-convert:not(:disabled):hover {
  background: var(--accent-hover);
}
.btn-convert:not(:disabled):active { transform: scale(.99); }
.btn-convert:disabled { opacity: .4; cursor: not-allowed; }

/* ── Progress ── */
.progress-wrap { display: none; margin-top: 20px; }
.progress-wrap.show { display: block; }
.progress-track {
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 99px; height: 6px;
  overflow: hidden; margin-bottom: 8px;
}
.progress-fill {
  height: 100%; width: 0%;
  background: var(--accent);
  border-radius: 99px;
  transition: width .35s ease;
}
.progress-label { font-size: 12px; color: var(--muted); text-align: center; }

/* ── Ad in-card (between progress and result) ── */
.ad-inline {
  display: none;
  height: 80px;
  margin-top: 16px;
  border-radius: 8px;
}
.ad-inline.show { display: flex; }

/* ── Result ── */
.result {
  display: none;
  margin-top: 16px;
  padding: 14px 16px;
  background: var(--success-bg);
  border: 1px solid #1a4d32;
  border-radius: 8px;
  align-items: center;
  gap: 14px;
}
.result.show { display: flex; }
.result-info { flex: 1; min-width: 0; }
.result-info .rname {
  font-size: 13px; font-weight: 500;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.result-info .rnote { font-size: 11px; color: var(--muted); }
.btn-dl {
  background: var(--success);
  border: none; border-radius: 7px;
  color: #fff;
  font-family: var(--font-sans);
  font-size: 12px; font-weight: 600;
  padding: 9px 18px;
  cursor: pointer;
  transition: opacity .15s;
  white-space: nowrap;
}
.btn-dl:hover { opacity: .88; }

/* ── Error ── */
.error {
  display: none;
  margin-top: 16px;
  padding: 12px 16px;
  background: var(--error-bg);
  border: 1px solid #4a1f1f;
  border-radius: 8px;
  gap: 10px; align-items: flex-start;
  font-size: 13px; color: var(--error);
}
.error.show { display: flex; }

/* ── Info cards row ── */
.info-row {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
}
.info-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 16px 18px;
}
.info-card .ic-label {
  font-size: 11px; font-weight: 600;
  color: var(--muted); text-transform: uppercase;
  letter-spacing: .07em; margin-bottom: 6px;
}
.info-card .ic-val {
  font-family: var(--font-serif);
  font-size: 20px; color: var(--text);
}

/* ── Mid-page horizontal ad ── */
.ad-horizontal {
  height: 90px;
  border-radius: var(--radius);
}

/* ── How-it-works ── */
.how {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 24px;
}
.how h2 {
  font-family: var(--font-serif);
  font-size: 20px; font-weight: 400;
  margin-bottom: 18px;
  letter-spacing: -.01em;
}
.steps {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 20px;
}
.step { display: flex; gap: 12px; align-items: flex-start; }
.step-num {
  width: 26px; height: 26px;
  border-radius: 50%;
  background: var(--accent);
  color: #fff;
  font-size: 12px; font-weight: 700;
  display: flex; align-items: center; justify-content: center;
  flex-shrink: 0; margin-top: 1px;
}
.step-text h4 { font-size: 13px; font-weight: 600; margin-bottom: 2px; }
.step-text p  { font-size: 12px; color: var(--muted); line-height: 1.5; }

/* ── Bottom ad banner ── */
.ad-bottom {
  height: 90px;
  border-radius: var(--radius);
}

/* ── Footer ── */
footer {
  border-top: 1px solid var(--border);
  background: var(--surface);
  padding: 20px 32px;
}
.footer-inner {
  max-width: 1200px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  color: var(--muted);
}

/* ── Responsive ── */
@media (max-width: 900px) {
  .layout { grid-template-columns: 1fr; }
  .sidebar { display: none; }
  .info-row { grid-template-columns: repeat(3, 1fr); }
  .steps { grid-template-columns: 1fr; }
}
@media (max-width: 560px) {
  .layout { padding: 16px; gap: 16px; }
  .info-row { grid-template-columns: 1fr 1fr; }
  .header-nav { display: none; }
}

/* ── Scrollbar ── */
::-webkit-scrollbar { width: 5px; }
::-webkit-scrollbar-track { background: var(--bg); }
::-webkit-scrollbar-thumb { background: var(--border2); border-radius: 99px; }
</style>
</head>
<body>

<!-- ── Top banner ad ── -->
<div class="ad ad-top">
  <div class="ad-tag">Advertisement</div>
  <div style="font-size:12px;color:var(--muted)">728 × 90 — Leaderboard Banner</div>
</div>

<!-- ── Header ── -->
<header>
  <div class="header-inner">
    <div class="logo">Con<span>verixa</span></div>
    <nav class="header-nav">
      <a href="#">Desteklenen Formatlar</a>
      <a href="#">Nasıl Çalışır?</a>
      <a href="#">Gizlilik</a>
    </nav>
  </div>
</header>

<!-- ── Page layout ── -->
<div class="layout">

  <!-- Left sidebar -->
  <aside class="sidebar">
    <div class="ad ad-sidebar">
      <div class="ad-tag">Advertisement</div>
      <div style="font-size:11px;color:var(--muted);margin-top:2px">160 × 300</div>
    </div>
    <div class="ad ad-sidebar-sq">
      <div class="ad-tag">Advertisement</div>
      <div style="font-size:11px;color:var(--muted);margin-top:2px">160 × 200</div>
    </div>
  </aside>

  <!-- Center content -->
  <main class="center">

    <!-- Hero -->
    <div class="hero">
      <h1>Dosyalarını<br/><em>anında dönüştür</em></h1>
      <p>PNG, JPG, WEBP, BMP ve MP4→MP3 dönüşümü. Ücretsiz, hızlı, güvenli.</p>
    </div>

    <!-- Stats -->
    <div class="info-row">
      <div class="info-card">
        <div class="ic-label">Desteklenen Format</div>
        <div class="ic-val">6+</div>
      </div>
      <div class="info-card">
        <div class="ic-label">Maks. Dosya Boyutu</div>
        <div class="ic-val">500 MB</div>
      </div>
      <div class="info-card">
        <div class="ic-label">Otomatik Silme</div>
        <div class="ic-val">10 dk</div>
      </div>
    </div>

    <!-- Converter card -->
    <div class="card">
      <div class="card-header">
        <span class="card-title">Dosya Dönüştür</span>
        <span style="font-size:11px;color:var(--muted)">Maks. 500 MB</span>
      </div>
      <div class="card-body">

        <!-- Drop zone -->
        <div class="drop-zone" id="dropZone">
          <input type="file" id="fileInput" accept="image/*,video/mp4,video/quicktime,video/avi"/>
          <span class="drop-icon">📁</span>
          <h3>Dosyayı buraya bırak veya tıkla</h3>
          <p>PNG · JPG · WEBP · BMP · MP4 · MOV · AVI desteklenir</p>
        </div>

        <!-- File info -->
        <div class="file-info" id="fileInfo">
          <span class="file-icon" id="fileIcon">🖼️</span>
          <div class="file-meta">
            <div class="name" id="fileName">—</div>
            <div class="size" id="fileSize">—</div>
          </div>
          <button class="file-remove" onclick="clearFile()" title="Kaldır">✕</button>
        </div>

        <!-- Format selector -->
        <div class="format-row" id="formatRow">
          <label>Hedef Format</label>
          <div class="chips" id="chips"></div>
        </div>

        <!-- Convert button -->
        <button class="btn-convert" id="btnConvert" disabled onclick="startConvert()">
          Dönüştür
        </button>

        <!-- Progress -->
        <div class="progress-wrap" id="progressWrap">
          <div class="progress-track">
            <div class="progress-fill" id="progressFill"></div>
          </div>
          <div class="progress-label" id="progressLabel">Dönüştürülüyor…</div>
        </div>

        <!-- Inline ad (shown during/after conversion) -->
        <div class="ad ad-inline" id="adInline">
          <div class="ad-tag">Advertisement</div>
          <div style="font-size:11px;color:var(--muted);margin-top:2px">468 × 60 — İşlem Sırasında Banner</div>
        </div>

        <!-- Error -->
        <div class="error" id="errorBox">
          <span>⚠️</span>
          <span id="errorMsg"></span>
        </div>

        <!-- Result -->
        <div class="result" id="resultBox">
          <div class="result-info">
            <div class="rname" id="resultName">—</div>
            <div class="rnote">Dosya 10 dakika sonra otomatik silinecek</div>
          </div>
          <button class="btn-dl" id="btnDl">İndir</button>
        </div>

      </div>
    </div>

    <!-- Mid-page horizontal ad -->
    <div class="ad ad-horizontal">
      <div class="ad-tag">Advertisement</div>
      <div style="font-size:11px;color:var(--muted);margin-top:2px">728 × 90 — Orta Sayfa Banner</div>
    </div>

    <!-- How it works -->
    <div class="how">
      <h2>Nasıl çalışır?</h2>
      <div class="steps">
        <div class="step">
          <div class="step-num">1</div>
          <div class="step-text">
            <h4>Dosyayı Yükle</h4>
            <p>Sürükle-bırak veya tıklayarak dosyanı seç. 500 MB'a kadar destek var.</p>
          </div>
        </div>
        <div class="step">
          <div class="step-num">2</div>
          <div class="step-text">
            <h4>Format Seç</h4>
            <p>Hedef formatı butonlara tıklayarak belirle.</p>
          </div>
        </div>
        <div class="step">
          <div class="step-num">3</div>
          <div class="step-text">
            <h4>İndir</h4>
            <p>Dönüştürme tamamlanınca dosyanı hemen indir.</p>
          </div>
        </div>
      </div>
    </div>

    <!-- Bottom ad -->
    <div class="ad ad-bottom">
      <div class="ad-tag">Advertisement</div>
      <div style="font-size:11px;color:var(--muted);margin-top:2px">728 × 90 — Alt Sayfa Banner</div>
    </div>

  </main>

  <!-- Right sidebar -->
  <aside class="sidebar">
    <div class="ad ad-sidebar">
      <div class="ad-tag">Advertisement</div>
      <div style="font-size:11px;color:var(--muted);margin-top:2px">160 × 300</div>
    </div>
    <div class="ad ad-sidebar-tall">
      <div class="ad-tag">Advertisement</div>
      <div style="font-size:11px;color:var(--muted);margin-top:2px">160 × 250</div>
    </div>
  </aside>

</div>

<!-- ── Footer ── -->
<footer>
  <div class="footer-inner">
    <span>© 2025 <strong>Converixa</strong></span>
    <span>Dosyalarınız 10 dakika sonra otomatik silinir · Gizlilik Politikası</span>
  </div>
</footer>

<script>
const FORMAT_MAP = {
  png:['jpg','webp','bmp'], jpg:['png','webp','bmp'],
  jpeg:['png','webp','bmp'], webp:['png','jpg','bmp'],
  bmp:['png','jpg','webp'], mp4:['mp3'], mov:['mp3'], avi:['mp3'],
};
const VIDEO_EXTS = new Set(['mp4','mov','avi','mkv']);

let currentFile  = null;
let targetFormat = null;

const dropZone = document.getElementById('dropZone');
const fileInput = document.getElementById('fileInput');

dropZone.addEventListener('dragover', e => { e.preventDefault(); dropZone.classList.add('over'); });
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('over'));
dropZone.addEventListener('drop', e => { e.preventDefault(); dropZone.classList.remove('over'); if(e.dataTransfer.files[0]) setFile(e.dataTransfer.files[0]); });
fileInput.addEventListener('change', () => { if(fileInput.files[0]) setFile(fileInput.files[0]); });

function ext(n){ return n.split('.').pop().toLowerCase(); }

function setFile(f){
  currentFile = f;
  const e = ext(f.name);
  document.getElementById('fileIcon').textContent = VIDEO_EXTS.has(e) ? '🎬' : '🖼️';
  document.getElementById('fileName').textContent = f.name;
  document.getElementById('fileSize').textContent = fmtBytes(f.size);
  document.getElementById('fileInfo').classList.add('show');
  targetFormat = null;
  const chips = document.getElementById('chips');
  chips.innerHTML = '';
  const fmts = FORMAT_MAP[e] || [];
  if(!fmts.length){ showError('Bu dosya formatı desteklenmiyor.'); document.getElementById('formatRow').style.display='none'; return; }
  fmts.forEach(fmt => {
    const b = document.createElement('button');
    b.className='chip'; b.textContent='.'+fmt.toUpperCase();
    b.onclick=()=>{ targetFormat=fmt; document.querySelectorAll('.chip').forEach(c=>c.classList.remove('active')); b.classList.add('active'); updateBtn(); };
    chips.appendChild(b);
  });
  document.getElementById('formatRow').style.display='flex';
  hideAll(); updateBtn();
}

function clearFile(){
  currentFile=null; targetFormat=null; fileInput.value='';
  document.getElementById('fileInfo').classList.remove('show');
  document.getElementById('formatRow').style.display='none';
  hideAll(); updateBtn();
}

function updateBtn(){ document.getElementById('btnConvert').disabled = !(currentFile && targetFormat); }

function hideAll(){
  ['errorBox','resultBox','progressWrap'].forEach(id=>{ const el=document.getElementById(id); el.classList.remove('show'); el.style.display=''; });
  document.getElementById('adInline').classList.remove('show');
}

function showError(msg){
  hideAll();
  document.getElementById('errorMsg').textContent = msg;
  document.getElementById('errorBox').classList.add('show');
}

async function startConvert(){
  if(!currentFile||!targetFormat) return;
  hideAll();
  document.getElementById('btnConvert').disabled = true;

  const pw = document.getElementById('progressWrap');
  const pf = document.getElementById('progressFill');
  const pl = document.getElementById('progressLabel');
  const adI = document.getElementById('adInline');
  pw.classList.add('show');
  adI.classList.add('show');

  let pct = 0;
  const tick = setInterval(()=>{
    pct = Math.min(pct + Math.random()*9+2, 88);
    pf.style.width = pct+'%';
    pl.textContent = pct < 35 ? 'Dosya yükleniyor…' : pct < 75 ? 'Dönüştürülüyor…' : 'Tamamlanıyor…';
  }, 380);

  try{
    const fd = new FormData();
    fd.append('file', currentFile);
    fd.append('target_format', targetFormat);
    const res  = await fetch('/api/convert', {method:'POST', body:fd});
    const data = await res.json();
    clearInterval(tick);
    if(!res.ok || data.error){
      pf.style.width='100%';
      setTimeout(()=>{ pw.classList.remove('show'); adI.classList.remove('show'); showError(data.error||'Bilinmeyen bir hata oluştu.'); document.getElementById('btnConvert').disabled=false; }, 300);
      return;
    }
    pf.style.width='100%'; pl.textContent='Tamamlandı ✓';
    setTimeout(()=>{
      pw.classList.remove('show');
      document.getElementById('resultName').textContent = data.filename;
      document.getElementById('btnDl').onclick = ()=> window.location.href='/api/download/'+encodeURIComponent(data.download_id);
      document.getElementById('resultBox').classList.add('show');
      document.getElementById('btnConvert').disabled = false;
    }, 500);
  } catch(err){
    clearInterval(tick);
    pw.classList.remove('show'); adI.classList.remove('show');
    showError('Sunucuya bağlanılamadı: '+err.message);
    document.getElementById('btnConvert').disabled = false;
  }
}

function fmtBytes(b){
  if(b<1024) return b+' B';
  if(b<1048576) return (b/1024).toFixed(1)+' KB';
  return (b/1048576).toFixed(1)+' MB';
}
</script>
</body>
</html>"""

@app.route("/")
def index():
    return Response(HTML, content_type="text/html; charset=utf-8")

if __name__ == "__main__":
    print("╔═══════════════════════════════════╗")
    print("║  Converixa v2  →  localhost:5000  ║")
    print("╚═══════════════════════════════════╝")
    app.run(debug=True, port=5000)
