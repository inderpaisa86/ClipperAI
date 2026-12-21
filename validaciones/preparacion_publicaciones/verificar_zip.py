"""Verifica el ZIP de Warzone2 descargado desde la interfaz. Solo lee: no modifica el ZIP ni las exportaciones.

Uso: python verificar_zip.py <zip> <directorio_datos_aislado>
Comprueba entradas por clip, textos por plataforma, metadatos JSON, README, SRT, SHA-256 frente al registro de la
base aislada y frente al archivo exportado en disco, e integridad de cada MP4 con ffprobe.
"""

import hashlib
import json
import re
import sqlite3
import subprocess
import sys
import zipfile
from pathlib import Path

ZIP = Path(sys.argv[1])
DATOS = Path(sys.argv[2])
PLATAFORMAS = ("tiktok", "youtube_shorts", "instagram_reels")
resultados: list[tuple[str, bool, str]] = []


def comprobar(nombre: str, ok: bool, detalle: str = "") -> None:
    resultados.append((nombre, ok, detalle))
    print(("OK    " if ok else "FALLA ") + nombre + (f"  [{detalle}]" if detalle else ""))


def sha256(datos_iter) -> str:
    h = hashlib.sha256()
    for bloque in datos_iter:
        h.update(bloque)
    return h.hexdigest()


base = sqlite3.connect(f"file:{DATOS / 'clipperai.db'}?mode=ro", uri=True)
base.row_factory = sqlite3.Row
print(f"ZIP: {ZIP.name} ({ZIP.stat().st_size / 1e6:.1f} MB), SHA-256 {sha256(iter(lambda f=ZIP.open('rb'): f.read(1 << 20), b''))}")

with zipfile.ZipFile(ZIP) as zf:
    nombres = zf.namelist()
    comprobar("testzip: sin entradas corruptas", zf.testzip() is None)
    comprobar("Sin nombres duplicados", len(nombres) == len(set(nombres)), f"{len(nombres)} entradas")
    comprobar("Sin rutas absolutas ni '..'", not any(n.startswith(("/", "\\")) or ".." in n or ":" in n for n in nombres))
    bases = sorted({m.group(1) for n in nombres if (m := re.match(r"metadatos/(clip_\d+)\.json$", n))})
    comprobar("Seis clips con metadatos", len(bases) == 6, ", ".join(bases))
    comprobar("README.txt presente", "README.txt" in nombres)
    comprobar("indice_general.txt presente", "indice_general.txt" in nombres)
    leeme = zf.read("README.txt").decode("utf-8")
    comprobar("README describe las carpetas", all(c in leeme for c in ("clips/", "publicacion/", "subtitulos/", "metadatos/")))
    texto_indice = zf.read("indice_general.txt").decode("utf-8")

    with_srt = 0
    for clip in bases:
        meta = json.loads(zf.read(f"metadatos/{clip}.json").decode("utf-8"))
        cid = meta["candidato_id"]
        lim = meta["limites"]
        vigente = base.execute(
            "SELECT inicio_ms, fin_ms FROM ajustes_clip WHERE candidato_id = ? ORDER BY numero DESC LIMIT 1", (cid,)
        ).fetchone() or base.execute("SELECT inicio_ms, fin_ms FROM candidatos WHERE id = ?", (cid,)).fetchone()
        comprobar(
            f"{clip} (cand. {cid}): límites del JSON = límites vigentes",
            (lim["inicio_ms"], lim["fin_ms"]) == (vigente["inicio_ms"], vigente["fin_ms"]) and lim["duracion_ms"] == lim["fin_ms"] - lim["inicio_ms"],
            f"{lim['inicio_ms']}-{lim['fin_ms']}",
        )
        for plataforma in PLATAFORMAS:
            nombre = f"publicacion/{clip}_{plataforma}.txt"
            ok = nombre in nombres and meta["contenido"]["archivos"].get(plataforma) == nombre
            contenido = zf.read(nombre).decode("utf-8") if nombre in nombres else ""
            comprobar(f"{clip}: {plataforma} presente y enlazado en el JSON", ok and "Hashtags:" in contenido)
        for archivo in meta["archivos"]:
            datos_zip = zf.read(archivo["nombre"])
            h_zip = hashlib.sha256(datos_zip).hexdigest()
            fila = base.execute(
                "SELECT archivo_sha256, archivo_bytes, archivo_relativo FROM exportaciones WHERE candidato_id = ? AND formato = ? "
                "AND inicio_ms = ? AND fin_ms = ? AND estado = 'completado' ORDER BY id DESC LIMIT 1",
                (cid, archivo["formato"], lim["inicio_ms"], lim["fin_ms"]),
            ).fetchone()
            en_disco = DATOS / fila["archivo_relativo"]
            h_disco = sha256(iter(lambda f=en_disco.open("rb"): f.read(1 << 20), b""))
            comprobar(
                f"{clip}: {archivo['nombre']} SHA-256 = JSON = base = archivo exportado",
                h_zip == archivo["sha256"] == fila["archivo_sha256"] == h_disco and len(datos_zip) == archivo["bytes"] == fila["archivo_bytes"],
                h_zip[:16],
            )
            tmp = Path(sys.argv[3]) / f"{clip}_{archivo['formato']}.mp4"
            tmp.write_bytes(datos_zip)
            sonda = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height", "-show_entries", "format=duration", "-of", "json", str(tmp)],
                capture_output=True, text=True,
            )
            tmp.unlink()
            info = json.loads(sonda.stdout or "{}")
            video = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
            duracion = float(info.get("format", {}).get("duration", 0))
            vertical = bool(video) and video[0]["height"] > video[0]["width"]
            comprobar(
                f"{clip}: {archivo['nombre']} se lee con ffprobe",
                sonda.returncode == 0 and bool(video) and abs(duracion * 1000 - lim["duracion_ms"]) < 1500 and vertical == (archivo["formato"] == "vertical_9_16"),
                f"{video[0]['width']}x{video[0]['height']} {duracion:.2f}s" if video else sonda.stderr[:80],
            )
        srt_nombre = f"subtitulos/{clip}.srt"
        if meta["subtitulos"]["disponible"]:
            with_srt += 1
            srt = zf.read(srt_nombre).decode("utf-8")
            comprobar(f"{clip}: SRT presente y con formato válido", srt_nombre in nombres and srt.startswith("1\n") and "-->" in srt, srt.splitlines()[1])
        else:
            comprobar(f"{clip}: sin SRT cuando no hay transcripción utilizable", srt_nombre not in nombres)
    comprobar("Índice coherente con el número de SRT", f"Subtítulos: {with_srt} de 6 clips." in texto_indice if with_srt else "no hay subtítulos" in texto_indice)

fallas = [r for r in resultados if not r[1]]
print(f"\nRESULTADO: {len(resultados) - len(fallas)}/{len(resultados)} comprobaciones OK")
sys.exit(1 if fallas else 0)
