"""SCRAPSCRAP Türkçe yamasını kurar, denetler ve kaldırır."""
import argparse
import csv
import hashlib
import io
import json
import msvcrt
import os
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
import re
import subprocess
import sys
from tempfile import NamedTemporaryFile

TABLE = Path(__file__).resolve().with_name("strings_tr.json")
PATH_ID = 134
SOURCE_SHA = "981898e2e16e2d0dad76d56f2355d1b92718c1757caceea46c882104bc06530f"
HEADER = "key context en fr es de it ko ru pt-BR zh-Hans ja".split()
FIELD = r'"(?:[^"]|"")*"|[^",\r\n]*'
FR_FIELD = re.compile(rf'^((?:(?:{FIELD}),){{3}})(?:{FIELD})(?=,)', re.DOTALL)
PLACEHOLDERS = re.compile(r"\{[^{}\r\n]+\}")
LINE_BREAKS = re.compile(r"\r\n|\r|\n|\\r\\n|\\[rn]")
BORDER_SPACE = re.compile(r"^([ \t]*)|([ \t]*)\Z")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_table(raw):
    if b"\r" in raw or not raw.endswith(b"\n"):
        raise ValueError("CSV, LF satır sonlarıyla biten UTF-8 biçiminde olmalı.")
    lines = [line + "\n" for line in raw.decode("utf-8").split("\n")[:-1]]
    reader = csv.reader(lines, strict=True)
    rows, records = [], []
    start = 0
    for row in reader:
        rows.append(row)
        records.append("".join(lines[start:reader.line_num]))
        start = reader.line_num
    if not rows or any(len(row) != len(rows[0]) for row in rows):
        raise ValueError("CSV satırlarının sütun sayısı tutarsız.")
    return rows, records


def quote_cell(value):
    output = io.StringIO(newline="")
    csv.writer(output, lineterminator="\n").writerow([value])
    return output.getvalue()[:-1]


def add_turkish(source, translations):
    rows, records = read_table(source)
    if len(translations) != len(rows) - 1:
        raise ValueError("Çeviri sayısı kaynak satır sayısıyla eşleşmiyor.")
    return "".join(
        record[:-1] + "," + quote_cell(value) + "\n"
        for record, value in zip(records, ["tr", *translations], strict=True)
    ).encode("utf-8")


def validate_table(source, translated):
    if sha(source) != SOURCE_SHA:
        raise ValueError("Oyundaki özgün çeviri tablosu bu yamanın sürümüyle eşleşmiyor.")
    base, _ = read_table(source)
    target, _ = read_table(translated)
    if base[0] != HEADER or target[0] != HEADER + ["tr"]:
        raise ValueError("CSV başlıkları beklenen dil sütunlarıyla eşleşmiyor.")
    if [row[:-1] for row in target] != base:
        raise ValueError("Yama tablosundaki kaynak satırlar ve dil sütunları özgün tabloyla eşleşmiyor.")
    if {row[0]: row[-1] for row in target[1:]}.get("language.name") != "Türkçe":
        raise ValueError("Dil etiketi Türkçe olmalı.")
    for row in target[1:]:
        key, english, turkish = row[0], row[2], row[-1]
        if (
            not turkish.strip()
            or Counter(PLACEHOLDERS.findall(english)) != Counter(PLACEHOLDERS.findall(turkish))
            or LINE_BREAKS.findall(english) != LINE_BREAKS.findall(turkish)
            or [not part for part in LINE_BREAKS.split(english)]
            != [not part for part in LINE_BREAKS.split(turkish)]
            or BORDER_SPACE.findall(english) != BORDER_SPACE.findall(turkish)
        ):
            raise ValueError(f"{key} alanında çeviri, yer tutucu, satır sonu veya kenar boşluğu hatası.")
    return target


def make_payload(source, translated, mode):
    target = validate_table(source, translated)
    if mode == "append":
        return translated
    if mode != "replace-fr":
        raise ValueError(f"Bilinmeyen kurulum yöntemi: {mode}")

    base, records = read_table(source)
    payload = [records[0]]
    for record, row, translation in zip(records[1:], base[1:], target[1:], strict=True):
        field = FR_FIELD.match(record)
        if field is None:
            raise ValueError(f"Fransızca alanı bulunamadı: {row[0]}")
        payload.append(field[1] + quote_cell(translation[-1]) + record[field.end():])
        row[3] = translation[-1]
    raw = "".join(payload).encode("utf-8")
    if read_table(raw)[0] != base:
        raise ValueError("Fransızca yuvasının dışındaki bir alan değişti.")
    return raw


def get_text_asset(asset_bytes):
    import UnityPy

    env = UnityPy.load(asset_bytes)
    if len(env.files) != 1:
        raise ValueError("resources.assets beklenen tek Unity dosyasını içermiyor.")
    obj = next((obj for obj in env.objects if obj.path_id == PATH_ID), None)
    if obj is None or obj.type.name != "TextAsset" or obj.read().m_Name != "strings":
        raise ValueError("134 numaralı strings TextAsset bulunamadı.")
    return obj


def read_strings(obj):
    return obj.read().m_Script.encode("utf-8", "surrogateescape")


def build_patch(original, translation, mode):
    obj = get_text_asset(original)
    source = read_strings(obj)
    if sha(source) != SOURCE_SHA:
        raise ValueError("Oyundaki özgün çeviri tablosu bu yamanın sürümüyle eşleşmiyor.")
    rows, _ = read_table(source)
    entries = json.loads(translation)
    if not isinstance(entries, dict) or set(entries) != {row[0] for row in rows[1:]}:
        raise ValueError("Türkçe çeviri anahtarları özgün tabloyla eşleşmiyor.")
    if any(not isinstance(value, str) for value in entries.values()):
        raise ValueError("Türkçe çeviri dosyasındaki her değer metin olmalı.")
    translated = add_turkish(source, [entries[row[0]] for row in rows[1:]])
    payload = make_payload(source, translated, mode)
    asset = obj.assets_file
    other_objects = {
        path_id: (item.type, sha(item.get_raw_data()))
        for path_id, item in asset.objects.items() if path_id != PATH_ID
    }
    text_asset = obj.read()
    text_asset.m_Script = payload.decode("utf-8")
    text_asset.save()
    patched = asset.save()
    verified = get_text_asset(patched)
    if read_strings(verified) != payload:
        raise ValueError("Unity dosyasına yazılan metin yeniden okumada eşleşmedi.")
    if other_objects != {
        path_id: (item.type, sha(item.get_raw_data()))
        for path_id, item in verified.assets_file.objects.items() if path_id != PATH_ID
    }:
        raise ValueError("Unity dosyasındaki diğer nesnelerde değişiklik saptandı.")
    return patched


def atomic_write(path, data, expected=None):
    with NamedTemporaryFile(dir=path.parent, prefix=".scrapscrap-tr-", delete=False) as pending:
        temporary = Path(pending.name)
        try:
            pending.write(data)
            pending.flush()
            os.fsync(pending.fileno())
            pending.close()
            if temporary.read_bytes() != data:
                raise OSError("Geçici dosya yazma doğrulaması başarısız.")
            if expected is not None and sha(path.read_bytes()) != expected:
                raise ValueError("Oyun dosyası işlem sırasında değişti. İşlem durduruldu.")
            os.replace(temporary, path)
        finally:
            pending.close()
            temporary.unlink(missing_ok=True)


def patch_dir(asset):
    return asset.parent / ".scrapscrap-tr"


@contextmanager
def patch_lock(asset):
    if not asset.is_file():
        raise FileNotFoundError(asset)
    directory = patch_dir(asset)
    directory.mkdir(exist_ok=True)
    with (directory / "patch.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as error:
            raise ValueError("Başka bir yama işlemi çalışıyor.") from error
        yield directory


def ensure_game_closed():
    check = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq scrapscrap.exe", "/FO", "CSV", "/NH"],
        capture_output=True,
        check=True,
    )
    if b'"scrapscrap.exe"' in check.stdout.lower():
        raise ValueError("İşlemden önce SCRAPSCRAP'i kapat.")


def read_state(directory):
    path = directory / "state.json"
    if not path.exists():
        return None, None
    state = json.loads(path.read_text(encoding="utf-8"))
    backup = (directory / "resources.assets.original").read_bytes()
    if sha(backup) != state["original"]:
        raise ValueError("Orijinal yedek SHA-256 doğrulamasından geçmedi.")
    return state, backup


def install(asset, translated, mode):
    with patch_lock(asset) as directory:
        original = asset.read_bytes()
        digest = sha(original)
        state, _ = read_state(directory)
        if state and digest == state["patched"]:
            if state["mode"] == mode and state["translation"] == sha(translated):
                return "Bu yama zaten kurulu."
            raise ValueError("Sürüm veya yöntem değiştirmeden önce yamayı kaldır.")
        if state and state["original"] != digest:
            raise ValueError("Oyun dosyası yedek kaydıyla eşleşmiyor. Güncelleme bölümünü oku.")
        patched = build_patch(original, translated, mode)
        backup_path = directory / "resources.assets.original"
        if backup_path.exists():
            if backup_path.read_bytes() != original:
                raise ValueError("Mevcut yedek bu oyun dosyasıyla eşleşmiyor.")
        else:
            atomic_write(backup_path, original)
        new_state = {
            "mode": mode,
            "original": digest,
            "patched": sha(patched),
            "translation": sha(translated),
        }
        atomic_write(directory / "state.json", json.dumps(new_state).encode("utf-8"))
        atomic_write(asset, patched, expected=digest)
        return f"Yama kuruldu ({mode}). Orijinal yedek: {backup_path}"


def uninstall(asset):
    with patch_lock(asset) as directory:
        state, backup = read_state(directory)
        current = sha(asset.read_bytes())
        if state is None or current == state["original"]:
            return "Araç tarafından kurulmuş etkin bir yama bulunamadı."
        if current != state["patched"]:
            raise ValueError("Oyun dosyası kurulan yamayla eşleşmiyor. Geri yükleme durduruldu.")
        atomic_write(asset, backup, expected=current)
        return "Orijinal resources.assets dosyası SHA-256 eşleşmesiyle geri yüklendi."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["check", "install", "uninstall"])
    parser.add_argument("--game-dir", type=Path, required=True, help="SCRAPSCRAP ana klasörü")
    parser.add_argument("--mode", choices=["append", "replace-fr"], default="append")
    args = parser.parse_args()
    asset = (args.game_dir / "scrapscrap_Data" / "resources.assets").resolve()

    try:
        if args.command == "check":
            original = asset.read_bytes()
            translated = TABLE.read_bytes()
            build_patch(original, translated, args.mode)
            print(f"CSV ve Unity yazma/okuma doğrulandı ({args.mode}). Diskteki oyun dosyası değişmedi.")
        else:
            ensure_game_closed()
            if args.command == "install":
                print(install(asset, TABLE.read_bytes(), args.mode))
            else:
                print(uninstall(asset))
    except ImportError:
        parser.exit(1, "Hata: UnityPy gerekli. py -3 -m pip install UnityPy==1.25.4\n")
    except (OSError, ValueError, KeyError, csv.Error, subprocess.SubprocessError) as error:
        parser.exit(1, f"Hata: {error}\n")


if __name__ == "__main__":
    # Turkish diagnostics remain readable in redirected output as well as Windows Terminal.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
